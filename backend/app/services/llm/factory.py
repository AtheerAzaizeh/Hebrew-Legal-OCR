"""Select the active LLM provider from configuration."""
from __future__ import annotations

from functools import lru_cache

from app.core.config import settings
from app.services.llm.base import LLMProvider
from app.services.llm.openai_compatible import OpenAICompatibleProvider
from app.services.llm.stub import StubProvider


@lru_cache
def get_llm_provider() -> LLMProvider:
    provider = settings.llm_provider.lower()
    if provider == "openai_compatible":
        return OpenAICompatibleProvider()
    return StubProvider()
