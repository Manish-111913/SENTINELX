"""Shared LLM-call-with-retry mechanics for the W2 agent pipeline (Evidence /
Reasoning / Coordinator). Mirrors app/services/narrate.py's own retry/fallback
pattern (parse fail -> strip markdown fences -> retry once with a stricter
suffix -> deterministic fallback, never crash) so all three agents fail
exactly as safely as v1's single narrator already does (AI_GOLDEN_TESTS.md
GT-6). Each agent module owns its own JSON-schema validation function
(rejecting malformed shapes, never coercing) and its own fallback.
"""
from __future__ import annotations

import json
import logging
import re
from typing import Callable

import httpx

from app.services.llm import LLMClient, get_llm_client

logger = logging.getLogger("sentinelx.v2.agents")

_FENCE_RE = re.compile(r"^```(?:json)?\s*\n?(.*?)\n?```$", re.DOTALL)
RETRY_SUFFIX = (
    "\n\nYour previous response was not valid JSON matching the required schema. "
    "Return ONLY the JSON object described above — no other text."
)


def strip_markdown_fences(raw: str) -> str:
    text = raw.strip()
    match = _FENCE_RE.match(text)
    return match.group(1).strip() if match else text


def load_json_or_none(raw: str) -> dict | None:
    try:
        data = json.loads(strip_markdown_fences(raw))
    except (json.JSONDecodeError, TypeError):
        return None
    return data if isinstance(data, dict) else None


def _try_complete(client: LLMClient, system: str, user: str, schema: dict) -> str | None:
    try:
        raw = client.complete(system, user, schema)
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("Agent LLM completion failed (%s): %s", client.provider_name, exc)
        return None
    # LLM_PROMPTS.md §3: "log the raw LLM response ... (debugging + audit)".
    logger.info("Raw agent LLM response (%s/%s): %s", client.provider_name, client.model_name, raw)
    return raw


def get_client(llm_client: LLMClient | None) -> LLMClient | None:
    """Returns the given client, or the configured default — None if
    misconfigured (e.g. LLM_PROVIDER=anthropic with no API key), mirroring
    narrate.py's own handling of that case."""
    if llm_client is not None:
        return llm_client
    try:
        return get_llm_client()
    except ValueError as exc:
        logger.warning("LLM client unavailable: %s", exc)
        return None


def call_with_retry(
    client: LLMClient | None,
    system: str,
    user: str,
    schema: dict,
    parse: Callable[[str], dict | None],
) -> dict | None:
    """Returns the parsed, validated dict, or None if the client is
    unavailable or both the initial call and the one retry failed to parse."""
    if client is None:
        return None

    raw = _try_complete(client, system, user, schema)
    parsed = parse(raw) if raw is not None else None
    if parsed is not None:
        logger.info("Parsed agent result: %s", parsed)
        return parsed

    raw_retry = _try_complete(client, system + RETRY_SUFFIX, user, schema)
    parsed_retry = parse(raw_retry) if raw_retry is not None else None
    logger.info("Parsed agent result after retry (parsed=%s): %s", parsed_retry is not None, parsed_retry)
    return parsed_retry
