"""Application configuration loaded from environment / .env.

All tunables live here (mirrors the notebook's single Config dataclass, now as
pydantic-settings so FastAPI and Alembic share one source of truth).
"""
from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # --- Database ---
    # Async SQLAlchemy URL. For Supabase use the pooler connection string with
    # the asyncpg driver, e.g. postgresql+asyncpg://...:6543/postgres
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/legal"

    # --- Auth / JWT ---
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60 * 24

    # --- Supabase storage (optional) ---
    # When supabase_url is empty the storage service falls back to the local
    # filesystem (./storage) so the app works end-to-end without cloud creds.
    supabase_url: str = ""
    supabase_service_key: str = ""
    supabase_bucket: str = "documents"
    local_storage_dir: str = "./storage"

    # --- LLM provider ---
    # "stub" works with no GPU; switch to "openai_compatible" to talk to vLLM
    # serving DictaLM via an OpenAI-compatible endpoint.
    llm_provider: str = "stub"
    llm_base_url: str = "http://localhost:8001/v1"
    llm_model: str = "dicta-il/dictalm2.0-instruct"
    llm_api_key: str = "not-needed"
    llm_max_tokens: int = 1024
    llm_temperature: float = 0.2

    # --- Embeddings / RAG ---
    # "stub" = deterministic hashed bag-of-words (no model download, used in dev/tests).
    # "e5"   = sentence-transformers multilingual-e5 (install extras: pip install -e ".[ml]").
    embed_provider: str = "stub"
    embed_model: str = "intfloat/multilingual-e5-base"
    embed_dim: int = 768  # e5-base hidden size; keep in sync with the chunk column
    chunk_size: int = 800
    chunk_overlap: int = 120
    rag_top_k: int = 5
    ocr_lang: str = "heb"

    # --- Translation ---
    # "stub" = marked passthrough (dev/tests). "nllb" = facebook NLLB-200 (extras: [ml]).
    translate_provider: str = "stub"
    nllb_model: str = "facebook/nllb-200-distilled-600M"

    # --- CORS ---
    cors_origins: str = "http://localhost:3000"

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
