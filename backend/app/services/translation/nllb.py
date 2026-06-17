"""NLLB-200 translation provider (requires the [ml] extra).

Translates between he/ar/en using Meta's NLLB-200. Long texts are split on
paragraph/sentence boundaries to stay within the model's max length.
"""
from __future__ import annotations

import re

from app.core.config import settings
from app.services.translation.base import NLLB_CODES


class NLLBTranslator:
    name = "nllb"

    def __init__(self) -> None:
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

        self._tokenizer = AutoTokenizer.from_pretrained(settings.nllb_model)
        self._model = AutoModelForSeq2SeqLM.from_pretrained(settings.nllb_model)

    def _translate_segment(self, text: str, src_code: str, tgt_code: str) -> str:
        self._tokenizer.src_lang = src_code
        inputs = self._tokenizer(text, return_tensors="pt", truncation=True, max_length=512)
        bos = self._tokenizer.convert_tokens_to_ids(tgt_code)
        out = self._model.generate(**inputs, forced_bos_token_id=bos, max_length=512)
        return self._tokenizer.batch_decode(out, skip_special_tokens=True)[0]

    def translate(self, text: str, source_lang: str, target_lang: str) -> str:
        src_code = NLLB_CODES[source_lang]
        tgt_code = NLLB_CODES[target_lang]
        segments = [s for s in re.split(r"\n{2,}", text.strip()) if s.strip()]
        return "\n\n".join(
            self._translate_segment(seg, src_code, tgt_code) for seg in segments
        )
