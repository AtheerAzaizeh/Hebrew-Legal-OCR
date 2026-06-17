"""Translation provider abstraction (Phase 6).

Dedicated component (per the architecture) rather than the chat LLM, because
DictaLM is weak in Arabic. A dev stub works with no model; NLLB-200 plugs in via
the [ml] extra. Supported languages: he, ar, en.
"""
from __future__ import annotations

from typing import Protocol

SUPPORTED_LANGS = ("he", "ar", "en")

# NLLB-200 language codes.
NLLB_CODES = {"he": "heb_Hebr", "ar": "arb_Arab", "en": "eng_Latn"}


class TranslationProvider(Protocol):
    name: str

    def translate(self, text: str, source_lang: str, target_lang: str) -> str: ...
