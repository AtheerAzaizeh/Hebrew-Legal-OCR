"""Document ingestion pipeline (Phase 2).

extract text -> OCR fallback (images / scanned PDFs) -> chunk -> embed ->
store chunks -> set status. Runs as a FastAPI BackgroundTask (own DB session).
Celery/Redis is the scaling step once volume demands it.
"""
from __future__ import annotations

import uuid

from app.core.db import SessionLocal
from app.services import ocr_service
from app.services.chunking import chunk_text
from app.services.embeddings.factory import get_embedder
from app.services.text_extract import extract_text


def _resolve_text(data: bytes, doc_type: str) -> tuple[str, str | None]:
    """Return (status, text). Tries digital extraction then OCR fallback."""
    status, text = extract_text(data, doc_type)
    if status == "ready" and text:
        return "ready", text
    if status == "needs_ocr":
        if doc_type == "image":
            ocr_text = ocr_service.ocr_image(data)
        elif doc_type == "pdf":
            ocr_text = ocr_service.ocr_pdf(data)
        else:
            ocr_text = None
        if ocr_text:
            return "ready", ocr_text
        return "needs_ocr", None
    return status, text


async def process_document(document_id: uuid.UUID, data: bytes, doc_type: str) -> None:
    from app.models.tables import Document, DocumentChunk

    status, text = _resolve_text(data, doc_type)

    async with SessionLocal() as db:
        doc = await db.get(Document, document_id)
        if doc is None:
            return
        doc.extracted_text = text
        if status != "ready" or not text:
            doc.status = status
            await db.commit()
            return

        chunks = chunk_text(text)
        if chunks:
            embedder = get_embedder()
            vectors = embedder.embed_documents(chunks)
            for idx, (chunk, vec) in enumerate(zip(chunks, vectors)):
                db.add(
                    DocumentChunk(
                        document_id=document_id,
                        chunk_index=idx,
                        text=chunk,
                        embedding=vec,
                    )
                )
        doc.status = "ready"
        await db.commit()
