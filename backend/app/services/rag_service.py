"""Retrieval-Augmented Generation: hybrid search over the user's document chunks.

Hybrid = semantic (pgvector cosine on Postgres; in-Python cosine on SQLite) +
lexical (ILIKE token match), fused with Reciprocal Rank Fusion. Returns ranked
chunks with citation metadata so the chat layer can ground and cite answers.
"""
from __future__ import annotations

import math
import re
import uuid
from dataclasses import dataclass

from sqlalchemy import func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.tables import Document, DocumentChunk
from app.services.embeddings.factory import get_embedder

_TOKEN_RE = re.compile(r"\w+", re.UNICODE)
_RRF_K = 60


@dataclass
class RetrievedChunk:
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    filename: str
    chunk_index: int
    text: str
    score: float


def _tokenize(text: str) -> list[str]:
    return [t for t in _TOKEN_RE.findall(text.lower()) if len(t) > 1]


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


async def _owned_ready_doc_ids(
    db: AsyncSession, user_id: uuid.UUID, document_ids: list[uuid.UUID] | None
) -> tuple[list[uuid.UUID], dict[uuid.UUID, str]]:
    stmt = select(Document.id, Document.filename).where(
        Document.user_id == user_id, Document.status == "ready"
    )
    if document_ids:
        stmt = stmt.where(Document.id.in_(document_ids))
    rows = (await db.execute(stmt)).all()
    names = {r[0]: r[1] for r in rows}
    return list(names.keys()), names


async def retrieve(
    db: AsyncSession,
    user_id: uuid.UUID,
    query: str,
    top_k: int | None = None,
    document_ids: list[uuid.UUID] | None = None,
) -> list[RetrievedChunk]:
    top_k = top_k or settings.rag_top_k
    pool = max(top_k * 4, 20)

    doc_ids, names = await _owned_ready_doc_ids(db, user_id, document_ids)
    if not doc_ids:
        return []

    qvec = get_embedder().embed_query(query)

    # --- semantic ranking ---
    if db.bind.dialect.name == "postgresql":
        # The embedding column is a JSON/Vector variant, so the pgvector comparator
        # isn't exposed on the ORM attribute; order via the cosine-distance operator
        # with a vector literal built from floats only (no injection surface).
        qvec_literal = "[" + ",".join(f"{x:.8f}" for x in qvec) + "]"
        vec_rows = (
            await db.execute(
                select(DocumentChunk)
                .where(DocumentChunk.document_id.in_(doc_ids))
                .order_by(text(f"embedding <=> '{qvec_literal}'::vector"))
                .limit(pool)
            )
        ).scalars().all()
    else:
        all_chunks = (
            await db.execute(
                select(DocumentChunk).where(DocumentChunk.document_id.in_(doc_ids))
            )
        ).scalars().all()
        scored = [
            (c, _cosine(qvec, list(c.embedding)))
            for c in all_chunks
            if c.embedding is not None
        ]
        scored.sort(key=lambda x: x[1], reverse=True)
        vec_rows = [c for c, _ in scored[:pool]]

    # --- lexical ranking ---
    tokens = _tokenize(query)
    lex_rows: list[DocumentChunk] = []
    if tokens:
        conds = [func.lower(DocumentChunk.text).like(f"%{t}%") for t in tokens]
        candidates = (
            await db.execute(
                select(DocumentChunk)
                .where(DocumentChunk.document_id.in_(doc_ids), or_(*conds))
                .limit(pool * 2)
            )
        ).scalars().all()
        lex_rows = sorted(
            candidates,
            key=lambda c: sum(1 for t in tokens if t in c.text.lower()),
            reverse=True,
        )[:pool]

    # --- reciprocal rank fusion ---
    fused: dict[uuid.UUID, float] = {}
    for rank, c in enumerate(vec_rows):
        fused[c.id] = fused.get(c.id, 0.0) + 1.0 / (_RRF_K + rank + 1)
    for rank, c in enumerate(lex_rows):
        fused[c.id] = fused.get(c.id, 0.0) + 1.0 / (_RRF_K + rank + 1)

    by_id = {c.id: c for c in (*vec_rows, *lex_rows)}
    ranked = sorted(fused.items(), key=lambda x: x[1], reverse=True)[:top_k]

    return [
        RetrievedChunk(
            chunk_id=cid,
            document_id=by_id[cid].document_id,
            filename=names.get(by_id[cid].document_id, "מסמך"),
            chunk_index=by_id[cid].chunk_index,
            text=by_id[cid].text,
            score=score,
        )
        for cid, score in ranked
    ]


def build_context(chunks: list[RetrievedChunk], max_chars: int = 800) -> str:
    """Numbered sources block for the prompt (notebook cell 39 style)."""
    return "\n\n".join(
        f"[מקור {i + 1}: {c.filename}]\n{c.text[:max_chars]}"
        for i, c in enumerate(chunks)
    )


def sources_payload(chunks: list[RetrievedChunk]) -> list[dict]:
    return [
        {
            "n": i + 1,
            "document_id": str(c.document_id),
            "filename": c.filename,
            "chunk_index": c.chunk_index,
            "snippet": c.text[:240],
        }
        for i, c in enumerate(chunks)
    ]
