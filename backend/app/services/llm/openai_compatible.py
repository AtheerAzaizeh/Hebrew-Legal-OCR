"""OpenAI-compatible LLM provider.

Targets a vLLM server running DictaLM (or any OpenAI-compatible API). Uses the
chat-completions endpoint over httpx so we avoid a hard SDK dependency.
"""
from __future__ import annotations

import httpx

from app.core.config import settings
from app.services.llm.base import ChatMessage


class OpenAICompatibleProvider:
    name = "openai_compatible"

    def __init__(self) -> None:
        self.base_url = settings.llm_base_url.rstrip("/")
        self.model = settings.llm_model
        self.api_key = settings.llm_api_key

    async def chat(self, messages: list[ChatMessage]) -> str:
        url = f"{self.base_url}/chat/completions"
        payload = {
            "model": self.model,
            "messages": messages,
            "max_tokens": settings.llm_max_tokens,
            "temperature": settings.llm_temperature,
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}
        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
        return data["choices"][0]["message"]["content"].strip()
