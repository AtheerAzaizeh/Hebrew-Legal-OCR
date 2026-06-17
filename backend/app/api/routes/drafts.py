"""Draft routes: generate a legal document draft, list, fetch (Phase 5)."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.core.deps import get_current_user
from app.models.schemas import DraftCreate, DraftOut
from app.models.tables import Draft, User
from app.services.drafting_service import create_draft

router = APIRouter(prefix="/drafts", tags=["drafts"])


@router.post("", response_model=DraftOut, status_code=status.HTTP_201_CREATED)
async def generate_draft(
    payload: DraftCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Draft:
    return await create_draft(
        db,
        current_user,
        doc_type=payload.doc_type,
        title=payload.title,
        parties=payload.parties,
        facts=payload.facts,
        instructions=payload.instructions,
    )


@router.get("", response_model=list[DraftOut])
async def list_drafts(
    db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)
) -> list[Draft]:
    rows = (
        await db.execute(
            select(Draft)
            .where(Draft.user_id == current_user.id)
            .order_by(Draft.created_at.desc())
        )
    ).scalars().all()
    return list(rows)


@router.get("/{draft_id}", response_model=DraftOut)
async def get_draft(
    draft_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Draft:
    draft = await db.get(Draft, draft_id)
    if draft is None or draft.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Draft not found")
    return draft
