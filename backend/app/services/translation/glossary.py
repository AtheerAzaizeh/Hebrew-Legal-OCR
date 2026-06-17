"""Legal terminology glossary for translation consistency (Phase 6).

A small, extensible map enforcing canonical legal terms in the target language.
Applied as a post-translation pass. Intentionally minimal — extend per practice.
"""
from __future__ import annotations

# target_lang -> { variant_or_source_term: canonical_term }
_GLOSSARY: dict[str, dict[str, str]] = {
    "ar": {
        "اتفاقية": "عقد",  # prefer عقد for חוזה/contract
    },
    "en": {
        "renter": "lessee",
        "landlord": "lessor",
    },
    "he": {},
}


def apply_glossary(text: str, target_lang: str) -> str:
    mapping = _GLOSSARY.get(target_lang, {})
    for variant, canonical in mapping.items():
        text = text.replace(variant, canonical)
    return text
