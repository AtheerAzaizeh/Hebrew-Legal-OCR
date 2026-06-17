"""Development stub translation provider — no model download."""
from __future__ import annotations


class StubTranslator:
    name = "stub"

    def translate(self, text: str, source_lang: str, target_lang: str) -> str:
        return f"[תרגום stub {source_lang}->{target_lang}]\n{text}"
