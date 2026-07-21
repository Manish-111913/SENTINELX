"""Production LLM provider stub (AI_MODELS.md §3.1) — same interface as
Ollama, API key from env. Minimal direct REST call against the Chat
Completions API; no SDK dependency added for this."""
from __future__ import annotations

import httpx

from app.config import get_settings
from app.services.llm.base import DEFAULT_MAX_TOKENS

OPENAI_API_URL = "https://api.openai.com/v1/chat/completions"
DEFAULT_MODEL = "gpt-4o-mini"


class OpenAIClient:
    provider_name = "openai"

    def __init__(self) -> None:
        settings = get_settings()
        if not settings.OPENAI_API_KEY:
            raise ValueError("OPENAI_API_KEY is not set")
        self.api_key = settings.OPENAI_API_KEY
        self.model_name = DEFAULT_MODEL

    def complete(self, system: str, user: str, schema: dict | None = None) -> str:
        payload: dict = {
            "model": self.model_name,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": 0,
            "max_tokens": DEFAULT_MAX_TOKENS,
        }
        if schema is not None:
            payload["response_format"] = {"type": "json_object"}
        response = httpx.post(
            OPENAI_API_URL,
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
            json=payload,
            timeout=60.0,
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]
