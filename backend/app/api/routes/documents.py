"""Document routes: upload (store + extract), list, detail."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.core.deps import get_current_user
from app.models.schemas import DocumentDetail, DocumentOut, SummaryOut
from app.models.tables import Document, User
from app.services.ingestion import process_document
from app.services.storage_service import get_storage
from app.services.summarization_service import summarize_document
from app.services.text_extract import detect_doc_type

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Document:
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty file")

    mime = file.content_type or "application/octet-stream"
    doc_type = detect_doc_type(file.filename or "file", mime)

    storage = get_storage()
    storage_path = storage.upload(str(current_user.id), file.filename or "file", data, mime)

    doc = Document(
        user_id=current_user.id,
        filename=file.filename or "file",
        storage_path=storage_path,
        doc_type=doc_type,
        mime=mime,
        status="extracting",
    )
    db.add(doc)
    await db.commit()
    await db.refresh(doc)

    # Full pipeline: extract/OCR -> chunk -> embed -> store chunks -> set status.
    background_tasks.add_task(process_document, doc.id, data, doc_type)
    return doc


@router.get("", response_model=list[DocumentOut])
async def list_documents(
    db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)
) -> list[Document]:
    rows = (
        await db.execute(
            select(Document)
            .where(Document.user_id == current_user.id)
            .order_by(Document.created_at.desc())
        )
    ).scalars().all()
    return list(rows)


@router.get("/{document_id}", response_model=DocumentDetail)
async def get_document(
    document_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Document:
    doc = await db.get(Document, document_id)
    if doc is None or doc.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc


async def _owned_ready_document(
    document_id: uuid.UUID, db: AsyncSession, user: User
) -> Document:
    doc = await db.get(Document, document_id)
    if doc is None or doc.user_id != user.id:
        raise HTTPException(status_code=404, detail="Document not found")
    if doc.status != "ready" or not doc.extracted_text:
        raise HTTPException(
            status_code=409, detail="Document has no extracted text yet (status != ready)"
        )
    return doc


@router.post("/{document_id}/summarize", response_model=SummaryOut)
async def summarize(
    document_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    doc = await _owned_ready_document(document_id, db, current_user)
    return await summarize_document(db, doc)


@router.get("/{document_id}/summary", response_model=SummaryOut)
async def get_summary(
    document_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    from sqlalchemy import select

    from app.models.tables import DocumentSummary

    doc = await db.get(Document, document_id)
    if doc is None or doc.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Document not found")
    summary = (
        await db.execute(
            select(DocumentSummary).where(DocumentSummary.document_id == document_id)
        )
    ).scalar_one_or_none()
    if summary is None:
        raise HTTPException(status_code=404, detail="No summary yet — call /summarize")
    return summary
