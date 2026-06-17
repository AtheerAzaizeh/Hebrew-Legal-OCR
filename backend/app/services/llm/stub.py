"""Development stub LLM provider — works with no GPU.

Echoes the last user message inside a Hebrew scaffold so the full chat flow
(persist user msg -> generate -> persist assistant msg) is exercisable
end-to-end before a real model endpoint exists.
"""
from __future__ import annotations

from app.services.llm.base import ChatMessage


class StubProvider:
    name = "stub"

    async def chat(self, messages: list[ChatMessage]) -> str:
        last_user = next(
            (m["content"] for m in reversed(messages) if m["role"] == "user"),
            "",
        )
        return (
            "‏[מצב פיתוח — תשובת stub ללא מודל אמיתי]\n"
            f"קיבלתי את הודעתך: «{last_user}».\n"
            "כאשר נחבר את DictaLM (LLM_PROVIDER=openai_compatible) תתקבל כאן תשובה משפטית אמיתית."
        )
