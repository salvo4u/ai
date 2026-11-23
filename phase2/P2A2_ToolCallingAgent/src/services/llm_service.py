"""Thin asynchronous wrapper around the OpenAI Chat Completions API."""

import json
from src.config import settings


class LLMService:
    """Provide chat-completion and plain-text completion helpers.

    When ``OPENAI_API_KEY`` is missing the client is left as None and
    callers receive a clear RuntimeError or a fallback summary message.
    """

    def __init__(self) -> None:
        if settings.openai_api_key:
            from openai import AsyncOpenAI
            self.client = AsyncOpenAI(api_key=settings.openai_api_key)
        else:
            self.client = None
        self.model = settings.openai_model

    async def chat(self, messages: list[dict], tools: list[dict]):
        """Call the chat-completions endpoint with optional tool definitions.

        Raises RuntimeError when no API key has been configured.
        """
        if not self.client:
            raise RuntimeError("OPENAI_API_KEY is not configured")
        return await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            tools=tools or None,
            tool_choice="auto" if tools else "none",
            temperature=0.2,
        )

    async def complete_text(self, prompt: str, system: str = "") -> str:
        """Simple single-turn completion used by the conversation summariser.

        Returns a human-readable fallback string when the API key is absent
        so that summarisation does not hard-fail local development.
        """
        if not self.client:
            return "Summary unavailable because OPENAI_API_KEY is not configured."
        response = await self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            temperature=0.1,
        )
        return response.choices[0].message.content or ""
