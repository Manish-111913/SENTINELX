"""Production LLM provider stub (AI_MODELS.md §3.1) — same interface as
Ollama, API key from env. Minimal direct REST call against the Messages API;
no SDK dependency added for this."""
from __future__ import annotations

import httpx

from app.config import get_settings

ANTHROPIC_API_URL = "https://api.anthropic.com/v1/messages"
DEFAULT_MODEL = "claude-sonnet-4-5"


class AnthropicClient:
    provider_name = "anthropic"

    def __init__(self) -> None:
        settings = get_settings()
        if not settings.ANTHROPIC_API_KEY:
            raise ValueError("ANTHROPIC_API_KEY is not set")
        self.api_key = settings.ANTHROPIC_API_KEY
        self.model_name = DEFAULT_MODEL

    def complete(self, system: str, user: str, schema: dict | None = None) -> str:
        response = httpx.post(
            ANTHROPIC_API_URL,
            headers={
                "x-api-key": self.api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": self.model_name,
                "system": system,
                "messages": [{"role": "user", "content": user}],
                "max_tokens": 1024,
                "temperature": 0,
            },
            timeout=60.0,
        )
        response.raise_for_status()
        return response.json()["content"][0]["text"]
