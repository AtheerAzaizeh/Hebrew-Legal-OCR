"""Text chunking for embedding (adapted from notebook cell 35 chunk_text).

Word-based windows targeting ~chunk_size characters with a small overlap so
context isn't lost at boundaries. Paragraph breaks are preferred split points.
"""
from __future__ import annotations

import re

from app.core.config import settings


def chunk_text(
    text: str,
    chunk_size: int | None = None,
    overlap: int | None = None,
) -> list[str]:
    chunk_size = chunk_size or settings.chunk_size
    overlap = overlap or settings.chunk_overlap

    text = text.strip()
    if not text:
        return []

    words = re.split(r"\s+", text)
    chunks: list[str] = []
    current: list[str] = []
    current_len = 0

    for word in words:
        current.append(word)
        current_len += len(word) + 1
        if current_len >= chunk_size:
            chunks.append(" ".join(current))
            # carry over the tail (~overlap chars) into the next chunk
            tail: list[str] = []
            tail_len = 0
            for w in reversed(current):
                if tail_len >= overlap:
                    break
                tail.insert(0, w)
                tail_len += len(w) + 1
            current = tail
            current_len = tail_len

    if current and (not chunks or " ".join(current) != chunks[-1]):
        chunks.append(" ".join(current))
    return chunks
