"""Translation routes: translate text or a document between he/ar/en (Phase 6)."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.core.deps import get_current_user
from app.models.schemas import TranslateRequest, TranslationOut
from app.models.tables import Document, Translation, User
from app.services.translation.factory import get_translator
from app.services.translation.glossary import apply_glossary

router = APIRouter(prefix="/translate", tags=["translate"])


@router.post("", response_model=TranslationOut, status_code=status.HTTP_201_CREATED)
async def translate(
    payload: TranslateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Translation:
    source_text = payload.text
    document_id = payload.document_id

    if document_id:
        doc = await db.get(Document, document_id)
        if doc is None or doc.user_id != current_user.id:
            raise HTTPException(status_code=404, detail="Document not found")
        if doc.status != "ready" or not doc.extracted_text:
            raise HTTPException(status_code=409, detail="Document has no extracted text yet")
        source_text = doc.extracted_text

    translated = get_translator().translate(
        source_text, payload.source_lang, payload.target_lang
    )
    translated = apply_glossary(translated, payload.target_lang)

    record = Translation(
        user_id=current_user.id,
        document_id=document_id,
        source_lang=payload.source_lang,
        target_lang=payload.target_lang,
        translated_text=translated,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return record


@router.get("", response_model=list[TranslationOut])
async def list_translations(
    db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)
) -> list[Translation]:
    rows = (
        await db.execute(
            select(Translation)
            .where(Translation.user_id == current_user.id)
            .order_by(Translation.created_at.desc())
        )
    ).scalars().all()
    return list(rows)


@router.get("/{translation_id}", response_model=TranslationOut)
async def get_translation(
    translation_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Translation:
    record = await db.get(Translation, translation_id)
    if record is None or record.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Translation not found")
    return record
