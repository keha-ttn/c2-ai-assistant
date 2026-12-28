"""Thin wrapper around the Gemini API."""

from __future__ import annotations

from functools import lru_cache

from google import genai

from app.assistant.prompts import SYSTEM_INSTRUCTION
from app.core.config import Settings, get_settings


class GeminiClient:
    """Generate text with the configured Gemini model."""

    def __init__(self, settings: Settings) -> None:
        if not settings.gemini_api_key:
            msg = "GEMINI_API_KEY is not configured"
            raise ValueError(msg)
        self._settings = settings
        self._client = genai.Client(api_key=settings.gemini_api_key)

    def generate(
        self,
        prompt: str,
        *,
        system_instruction: str | None = None,
    ) -> str:
        instruction = system_instruction or SYSTEM_INSTRUCTION
        response = self._client.models.generate_content(
            model=self._settings.gemini_model,
            contents=prompt,
            config={"system_instruction": instruction},
        )
        return (response.text or "").strip()


@lru_cache
def get_gemini_client() -> GeminiClient:
    return GeminiClient(get_settings())