"""Select the active translation provider from configuration."""
from __future__ import annotations

from functools import lru_cache

from app.core.config import settings
from app.services.translation.base import TranslationProvider
from app.services.translation.stub import StubTranslator


@lru_cache
def get_translator() -> TranslationProvider:
    if settings.translate_provider.lower() == "nllb":
        from app.services.translation.nllb import NLLBTranslator

        return NLLBTranslator()
    return StubTranslator()
