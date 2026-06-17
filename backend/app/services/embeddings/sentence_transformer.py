"""Real embedder backed by sentence-transformers (multilingual-e5).

Requires the optional ML extras: pip install -e ".[ml]". Uses the e5 prefix
convention from the notebook (cell 14): "query: ..." / "passage: ...".
"""
from __future__ import annotations

from app.core.config import settings


class SentenceTransformerEmbedder:
    name = "e5"

    def __init__(self) -> None:
        from sentence_transformers import SentenceTransformer

        self._model = SentenceTransformer(settings.embed_model)
        self.dim = self._model.get_sentence_embedding_dimension()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        prefixed = [f"passage: {t}" for t in texts]
        vecs = self._model.encode(prefixed, normalize_embeddings=True)
        return [v.tolist() for v in vecs]

    def embed_query(self, text: str) -> list[float]:
        vec = self._model.encode(f"query: {text}", normalize_embeddings=True)
        return vec.tolist()
