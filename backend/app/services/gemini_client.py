import asyncio
import json
from typing import TypeVar

from google import genai
from pydantic import BaseModel

from app.config import settings

T = TypeVar("T", bound=BaseModel)


class GeminiNotConfiguredError(RuntimeError):
    """Raised when GEMINI_API_KEY is missing."""


class GeminiClientService:
    """Thin async wrapper around the google-genai v1 Interactions API."""

    def __init__(self) -> None:
        self._client: genai.Client | None = None
        self._cached_key: str = ""

    def is_configured(self) -> bool:
        key = settings.gemini_api_key.strip()
        return bool(key) and key != "your_gemini_api_key_here"

    def _get_client(self) -> genai.Client:
        if not self.is_configured():
            raise GeminiNotConfiguredError(
                "GEMINI_API_KEY is not configured. Set it in .env to enable Gemini."
            )
        if self._client is None or self._cached_key != settings.gemini_api_key:
            self._client = genai.Client(api_key=settings.gemini_api_key)
            self._cached_key = settings.gemini_api_key
        return self._client

    def _call_structured_sync(
        self,
        model: str,
        prompt: str | list,
        schema_cls: type[T],
        system_instruction: str,
        thinking_level: str,
    ) -> T:
        client = self._get_client()
        kwargs: dict = {
            "model": model,
            "input": prompt,
            "store": False,
            "generation_config": {"thinking_level": thinking_level},
            "response_format": {
                "type": "text",
                "mime_type": "application/json",
                "schema": schema_cls.model_json_schema(),
            },
        }
        if system_instruction:
            kwargs["system_instruction"] = system_instruction

        interaction = client.interactions.create(**kwargs)
        raw = (interaction.output_text or "").strip()
        if raw.startswith("```"):
            lines = raw.splitlines()
            if lines and lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            raw = "\n".join(lines).strip()

        return schema_cls.model_validate_json(raw)

    async def generate_structured(
        self,
        model: str,
        prompt: str | list,
        schema_cls: type[T],
        system_instruction: str = "",
        thinking_level: str = "low",
    ) -> T:
        """Run a structured JSON Gemini Interaction without blocking the event loop."""
        return await asyncio.to_thread(
            self._call_structured_sync,
            model,
            prompt,
            schema_cls,
            system_instruction,
            thinking_level,
        )


gemini_service = GeminiClientService()
