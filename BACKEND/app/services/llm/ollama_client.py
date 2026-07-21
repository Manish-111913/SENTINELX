"""Local Ollama client (AI_MODELS.md §3.1, AI_ENV_SETUP.md §4). Temperature 0.

`schema`, when given, is passed straight through as Ollama's `format` field.
Ollama (>=0.5) accepts a full JSON Schema there and constrains generation to
match it exactly — this matters in practice: without a real schema (just
`format: "json"`), llama3.1:8b reliably returns `claimed_features` as a list
of the whole feature *objects* it was shown instead of plain name strings,
which would silently corrupt EFM's ANA/hallucination scoring.
"""
from __future__ import annotations

import httpx

from app.config import get_settings
from app.services.llm.base import DEFAULT_MAX_TOKENS


class OllamaClient:
    provider_name = "ollama"

    def __init__(self) -> None:
        settings = get_settings()
        self.base_url = settings.OLLAMA_URL
        self.model_name = settings.OLLAMA_MODEL

    def complete(self, system: str, user: str, schema: dict | None = None) -> str:
        payload: dict = {
            "model": self.model_name,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            # LLM_PROMPTS.md §3: temperature 0 + a modest token cap
            # (num_predict is Ollama's name for max_tokens).
            "options": {"temperature": 0, "num_predict": DEFAULT_MAX_TOKENS},
            "stream": False,
        }
        if schema is not None:
            payload["format"] = schema
        response = httpx.post(f"{self.base_url}/api/chat", json=payload, timeout=90.0)
        response.raise_for_status()
        return response.json()["message"]["content"]
