"""Embedding provider abstraction.

Mirrors the LLM seam: a dev stub works with no model download, and a real e5
provider plugs in by config. e5 uses the "query:"/"passage:" prefix convention
(notebook cell 14), so the interface distinguishes the two call sites.
"""
from __future__ import annotations

from typing import Protocol


class EmbeddingProvider(Protocol):
    name: str
    dim: int

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...
