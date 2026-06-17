"""LLM provider abstraction.

A provider takes a list of chat messages ({"role", "content"}) and returns the
assistant's reply. This single seam lets us run a dev stub today and swap to
vLLM-served DictaLM (or any OpenAI-compatible endpoint) by config alone.
"""
from __future__ import annotations

from typing import Protocol, TypedDict


class ChatMessage(TypedDict):
    role: str  # "system" | "user" | "assistant"
    content: str


class LLMProvider(Protocol):
    name: str

    async def chat(self, messages: list[ChatMessage]) -> str:
        """Return the assistant reply for the given conversation."""
        ...
