"""Select the active embedding provider from configuration."""
from __future__ import annotations

from functools import lru_cache

from app.core.config import settings
from app.services.embeddings.base import EmbeddingProvider
from app.services.embeddings.stub import StubEmbedder


@lru_cache
def get_embedder() -> EmbeddingProvider:
    if settings.embed_provider.lower() == "e5":
        from app.services.embeddings.sentence_transformer import (
            SentenceTransformerEmbedder,
        )

        return SentenceTransformerEmbedder()
    return StubEmbedder(dim=settings.embed_dim)
