"""Core legal-corpus ingestion (no network).

Takes already-fetched records ({source, doc_type, title, text, url, license})
and writes them to legal_corpus + legal_corpus_chunks (chunk + embed). Idempotent
via a sha1 content hash. Shared by the offline CLI (ingestion/) and the tests so
both exercise the exact same DB path.
"""
from __future__ import annotations

import hashlib

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tables import LegalCorpus, LegalCorpusChunk
from app.services.chunking import chunk_text
from app.services.embeddings.factory import get_embedder


def content_hash(text: str) -> str:
    return hashlib.sha1(text[:500].encode("utf-8")).hexdigest()


async def ingest_records(db: AsyncSession, records: list[dict]) -> int:
    """Insert new corpus records (chunked + embedded). Returns count added."""
    embedder = get_embedder()
    added = 0

    for rec in records:
        text = (rec.get("text") or "").strip()
        if not text:
            continue
        h = content_hash(text)

        exists = (
            await db.execute(
                select(LegalCorpus.id).where(LegalCorpus.content_hash == h)
            )
        ).first()
        if exists:
            continue

        corpus = LegalCorpus(
            source=rec.get("source", "unknown")[:128],
            doc_type=rec.get("doc_type", "corpus")[:64],
            title=str(rec.get("title", "ללא כותרת"))[:512],
            text=text,
            url=(rec.get("url") or None),
            license=(rec.get("license") or None),
            content_hash=h,
        )
        db.add(corpus)
        await db.flush()  # assign corpus.id

        chunks = chunk_text(text)
        if chunks:
            vectors = embedder.embed_documents(chunks)
            for idx, (chunk, vec) in enumerate(zip(chunks, vectors)):
                db.add(
                    LegalCorpusChunk(
                        corpus_id=corpus.id,
                        chunk_index=idx,
                        text=chunk,
                        embedding=vec,
                    )
                )
        added += 1

    await db.commit()
    return added
