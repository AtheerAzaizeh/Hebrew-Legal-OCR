"""Document summarization & review (Phase 4).

Hierarchical (map-reduce): summarize each chunk, combine, then derive a final
summary, key points, and a risk review. Idempotent — returns the stored summary
if it already exists. Provider-agnostic (works with stub or DictaLM).
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tables import Document, DocumentChunk, DocumentSummary
from app.services.llm.base import ChatMessage
from app.services.llm.factory import get_llm_provider
from app.services.prompts import (
    KEYPOINTS_SYSTEM_PROMPT,
    RISKS_SYSTEM_PROMPT,
    SUMMARY_SYSTEM_PROMPT,
)

_MAX_MAP_CHUNKS = 8


def _msg(system: str, user: str) -> list[ChatMessage]:
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


async def summarize_document(db: AsyncSession, document: Document) -> DocumentSummary:
    existing = (
        await db.execute(
            select(DocumentSummary).where(DocumentSummary.document_id == document.id)
        )
    ).scalar_one_or_none()
    if existing:
        return existing

    chunks = (
        await db.execute(
            select(DocumentChunk)
            .where(DocumentChunk.document_id == document.id)
            .order_by(DocumentChunk.chunk_index)
        )
    ).scalars().all()

    provider = get_llm_provider()

    # Map step: summarize each section when the document spans multiple chunks.
    if len(chunks) > 1:
        section_summaries = []
        for c in chunks[:_MAX_MAP_CHUNKS]:
            s = await provider.chat(_msg(SUMMARY_SYSTEM_PROMPT, f"סכם קטע זה:\n{c.text}"))
            section_summaries.append(s)
        combined = "\n".join(section_summaries)
    else:
        combined = (document.extracted_text or (chunks[0].text if chunks else "")).strip()

    # Reduce step.
    summary = await provider.chat(_msg(SUMMARY_SYSTEM_PROMPT, f"סכם בתמצית:\n{combined}"))
    key_points = await provider.chat(_msg(KEYPOINTS_SYSTEM_PROMPT, combined))
    risks = await provider.chat(_msg(RISKS_SYSTEM_PROMPT, combined))

    record = DocumentSummary(
        document_id=document.id,
        summary=summary,
        key_points=key_points,
        risks=risks,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return record
