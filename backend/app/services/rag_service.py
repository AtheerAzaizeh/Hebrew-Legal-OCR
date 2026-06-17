"""Retrieval-Augmented Generation: hybrid search over multiple chunk stores.

Hybrid = semantic (pgvector cosine on Postgres; in-Python cosine on SQLite) +
lexical (ILIKE token match), fused with Reciprocal Rank Fusion. Retrieves from
the user's own documents and/or the Israeli legal knowledge base (scope), then
merges by RRF score. Returns ranked chunks with citation metadata.
"""
from __future__ import annotations

import math
import re
import uuid
from dataclasses import dataclass

from sqlalchemy import func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.tables import Document, DocumentChunk, LegalCorpus, LegalCorpusChunk
from app.services.embeddings.factory import get_embedder

_TOKEN_RE = re.compile(r"\w+", re.UNICODE)
_RRF_K = 60


@dataclass
class RetrievedChunk:
    chunk_id: uuid.UUID
    source_type: str  # "document" | "law"
    ref_id: uuid.UUID  # document_id or corpus_id
    chunk_index: int
    text: str
    score: float
    filename: str | None = None  # for documents
    title: str | None = None  # for law
    url: str | None = None  # for law


def _tokenize(text_: str) -> list[str]:
    return [t for t in _TOKEN_RE.findall(text_.lower()) if len(t) > 1]


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


async def _hybrid_hits(db: AsyncSession, model, where, qvec, tokens, pool):
    """Return (vec_rows, lex_rows): ranked chunk objects of `model`."""
    # --- semantic ---
    if db.bind.dialect.name == "postgresql":
        # JSON/Vector variant hides the pgvector comparator; order via the <=>
        # operator with a float-only vector literal (no injection surface).
        lit = "[" + ",".join(f"{x:.8f}" for x in qvec) + "]"
        stmt = select(model)
        if where is not None:
            stmt = stmt.where(where)
        stmt = stmt.order_by(text(f"embedding <=> '{lit}'::vector")).limit(pool)
        vec_rows = (await db.execute(stmt)).scalars().all()
    else:
        stmt = select(model)
        if where is not None:
            stmt = stmt.where(where)
        all_chunks = (await db.execute(stmt)).scalars().all()
        scored = [
            (c, _cosine(qvec, list(c.embedding)))
            for c in all_chunks
            if c.embedding is not None
        ]
        scored.sort(key=lambda x: x[1], reverse=True)
        vec_rows = [c for c, _ in scored[:pool]]

    # --- lexical ---
    lex_rows = []
    if tokens:
        conds = [func.lower(model.text).like(f"%{t}%") for t in tokens]
        stmt = select(model).where(or_(*conds))
        if where is not None:
            stmt = stmt.where(where)
        candidates = (await db.execute(stmt.limit(pool * 2))).scalars().all()
        lex_rows = sorted(
            candidates,
            key=lambda c: sum(1 for t in tokens if t in c.text.lower()),
            reverse=True,
        )[:pool]

    return vec_rows, lex_rows


def _rrf(vec_rows, lex_rows):
    fused: dict[uuid.UUID, float] = {}
    for rank, c in enumerate(vec_rows):
        fused[c.id] = fused.get(c.id, 0.0) + 1.0 / (_RRF_K + rank + 1)
    for rank, c in enumerate(lex_rows):
        fused[c.id] = fused.get(c.id, 0.0) + 1.0 / (_RRF_K + rank + 1)
    by_id = {c.id: c for c in (*vec_rows, *lex_rows)}
    return fused, by_id


async def _owned_ready_docs(
    db: AsyncSession, user_id: uuid.UUID, document_ids: list[uuid.UUID] | None
) -> dict[uuid.UUID, str]:
    stmt = select(Document.id, Document.filename).where(
        Document.user_id == user_id, Document.status == "ready"
    )
    if document_ids:
        stmt = stmt.where(Document.id.in_(document_ids))
    return {r[0]: r[1] for r in (await db.execute(stmt)).all()}


async def retrieve(
    db: AsyncSession,
    user_id: uuid.UUID,
    query: str,
    scope: str = "both",
    top_k: int | None = None,
    document_ids: list[uuid.UUID] | None = None,
) -> list[RetrievedChunk]:
    top_k = top_k or settings.rag_top_k
    pool = max(top_k * 4, 20)
    qvec = get_embedder().embed_query(query)
    tokens = _tokenize(query)
    results: list[RetrievedChunk] = []

    # --- user documents ---
    if scope in ("documents", "both"):
        names = await _owned_ready_docs(db, user_id, document_ids)
        if names:
            vec, lex = await _hybrid_hits(
                db, DocumentChunk, DocumentChunk.document_id.in_(list(names)), qvec, tokens, pool
            )
            fused, by_id = _rrf(vec, lex)
            for cid, score in fused.items():
                c = by_id[cid]
                results.append(
                    RetrievedChunk(
                        chunk_id=cid,
                        source_type="document",
                        ref_id=c.document_id,
                        chunk_index=c.chunk_index,
                        text=c.text,
                        score=score,
                        filename=names.get(c.document_id, "מסמך"),
                    )
                )

    # --- legal knowledge base ---
    if scope in ("law", "both"):
        vec, lex = await _hybrid_hits(db, LegalCorpusChunk, None, qvec, tokens, pool)
        fused, by_id = _rrf(vec, lex)
        if fused:
            corpus_ids = {by_id[cid].corpus_id for cid in fused}
            meta = {
                r[0]: (r[1], r[2])
                for r in (
                    await db.execute(
                        select(LegalCorpus.id, LegalCorpus.title, LegalCorpus.url).where(
                            LegalCorpus.id.in_(corpus_ids)
                        )
                    )
                ).all()
            }
            for cid, score in fused.items():
                c = by_id[cid]
                title, url = meta.get(c.corpus_id, ("מקור משפטי", None))
                results.append(
                    RetrievedChunk(
                        chunk_id=cid,
                        source_type="law",
                        ref_id=c.corpus_id,
                        chunk_index=c.chunk_index,
                        text=c.text,
                        score=score,
                        title=title,
                        url=url,
                    )
                )

    results.sort(key=lambda r: r.score, reverse=True)
    return results[:top_k]


def _label(c: RetrievedChunk) -> str:
    return c.filename if c.source_type == "document" else (c.title or "מקור משפטי")


def build_context(chunks: list[RetrievedChunk], max_chars: int = 800) -> str:
    """Numbered sources block for the prompt (notebook cell 39 style)."""
    return "\n\n".join(
        f"[מקור {i + 1}: {_label(c)}]\n{c.text[:max_chars]}"
        for i, c in enumerate(chunks)
    )


def sources_payload(chunks: list[RetrievedChunk]) -> list[dict]:
    payload = []
    for i, c in enumerate(chunks):
        entry = {
            "n": i + 1,
            "type": c.source_type,
            "chunk_index": c.chunk_index,
            "snippet": c.text[:240],
        }
        if c.source_type == "document":
            entry["document_id"] = str(c.ref_id)
            entry["filename"] = c.filename
        else:
            entry["corpus_id"] = str(c.ref_id)
            entry["title"] = c.title
            entry["url"] = c.url
        payload.append(entry)
    return payload
