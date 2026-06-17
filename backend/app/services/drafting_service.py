"""Legal document drafting (Phase 5, notebook cell 39 LegalDrafter).

Drafts a structured Hebrew legal document, grounded in relevant knowledge-base
law via RAG when available. Persists the result as a Draft.
"""
from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tables import Draft, User
from app.services import rag_service
from app.services.llm.base import ChatMessage
from app.services.llm.factory import get_llm_provider
from app.services.prompts import build_draft_user_prompt, drafter_system_prompt


async def create_draft(
    db: AsyncSession,
    user: User,
    doc_type: str,
    title: str | None = None,
    parties: str | None = None,
    facts: str | None = None,
    instructions: str | None = None,
) -> Draft:
    # Ground the draft in relevant statutes/precedents from the knowledge base.
    query = " ".join(filter(None, [doc_type, facts]))
    retrieved = await rag_service.retrieve(db, user.id, query, scope="law")
    context = rag_service.build_context(retrieved) if retrieved else ""

    messages: list[ChatMessage] = [
        {"role": "system", "content": drafter_system_prompt(doc_type)},
        {
            "role": "user",
            "content": build_draft_user_prompt(
                doc_type, parties, facts, instructions, context
            ),
        },
    ]
    content = await get_llm_provider().chat(messages)

    draft = Draft(
        user_id=user.id,
        doc_type=doc_type,
        title=(title or doc_type)[:255],
        content=content,
    )
    db.add(draft)
    await db.commit()
    await db.refresh(draft)
    return draft
