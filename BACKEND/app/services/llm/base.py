"""LLM provider abstraction (AI_MODELS.md §3.1). Backend code never hardcodes
a provider — selection happens via LLM_PROVIDER env, behind this one
interface. `complete()` always returns the raw text response; JSON
parsing/validation/retry lives in narrate.py (AI_CONTRACTS.md §7), not here.
`schema`, when given, is a hint to request structured/JSON output from the
provider — not a formally validated JSON Schema.
"""
from __future__ import annotations

from typing import Protocol


class LLMClient(Protocol):
    provider_name: str
    model_name: str

    def complete(self, system: str, user: str, schema: dict | None = None) -> str: ...
