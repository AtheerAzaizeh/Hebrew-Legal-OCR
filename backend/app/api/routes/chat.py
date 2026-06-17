"""Chat routes: conversations + messages (LLM reply persisted).

No RAG in this phase — the LLM is called with the running conversation plus a
Hebrew legal system prompt. Retrieval/citation grounding arrives in Phase 2.
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.core.deps import get_current_user
from app.models.schemas import (
    ConversationCreate,
    ConversationOut,
    MessageCreate,
    MessageOut,
)
from app.models.tables import Conversation, Message, User
from app.services import rag_service
from app.services.llm.base import ChatMessage
from app.services.llm.factory import get_llm_provider
from app.services.prompts import (
    ANALYST_SYSTEM_PROMPT,
    CHAT_SYSTEM_PROMPT,
    RAG_SYSTEM_PROMPT,
    build_rag_user_prompt,
)

router = APIRouter(prefix="/conversations", tags=["chat"])


async def _get_owned_conversation(
    conversation_id: uuid.UUID, db: AsyncSession, user: User
) -> Conversation:
    conv = await db.get(Conversation, conversation_id)
    if conv is None or conv.user_id != user.id:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conv


@router.post("", response_model=ConversationOut, status_code=status.HTTP_201_CREATED)
async def create_conversation(
    payload: ConversationCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Conversation:
    conv = Conversation(user_id=current_user.id)
    if payload.title:
        conv.title = payload.title
    db.add(conv)
    await db.commit()
    await db.refresh(conv)
    return conv


@router.get("", response_model=list[ConversationOut])
async def list_conversations(
    db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)
) -> list[Conversation]:
    rows = (
        await db.execute(
            select(Conversation)
            .where(Conversation.user_id == current_user.id)
            .order_by(Conversation.created_at.desc())
        )
    ).scalars().all()
    return list(rows)


@router.get("/{conversation_id}/messages", response_model=list[MessageOut])
async def list_messages(
    conversation_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Message]:
    await _get_owned_conversation(conversation_id, db, current_user)
    rows = (
        await db.execute(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at)
        )
    ).scalars().all()
    return list(rows)


@router.post("/{conversation_id}/messages", response_model=MessageOut)
async def post_message(
    conversation_id: uuid.UUID,
    payload: MessageCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Message:
    await _get_owned_conversation(conversation_id, db, current_user)

    # Persist the user's message.
    user_msg = Message(
        conversation_id=conversation_id, role="user", content=payload.content
    )
    db.add(user_msg)
    await db.commit()

    # Hybrid retrieval over the chosen scope (user documents and/or knowledge base).
    retrieved = []
    if payload.use_rag:
        retrieved = await rag_service.retrieve(
            db,
            current_user.id,
            payload.content,
            scope=payload.scope,
            document_ids=payload.document_ids,
        )

    # Prior conversation turns provide dialogue context.
    history = (
        await db.execute(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at)
        )
    ).scalars().all()

    if retrieved:
        context = rag_service.build_context(retrieved)
        system = ANALYST_SYSTEM_PROMPT if payload.mode == "analyze" else RAG_SYSTEM_PROMPT
        messages: list[ChatMessage] = [{"role": "system", "content": system}]
        messages += [{"role": m.role, "content": m.content} for m in history[:-1]]
        messages.append(
            {"role": "user", "content": build_rag_user_prompt(payload.content, context)}
        )
        sources = rag_service.sources_payload(retrieved)
    else:
        messages = [{"role": "system", "content": CHAT_SYSTEM_PROMPT}]
        messages += [{"role": m.role, "content": m.content} for m in history]
        sources = None

    provider = get_llm_provider()
    reply_text = await provider.chat(messages)

    assistant_msg = Message(
        conversation_id=conversation_id,
        role="assistant",
        content=reply_text,
        sources=sources,
    )
    db.add(assistant_msg)
    await db.commit()
    await db.refresh(assistant_msg)
    return assistant_msg
