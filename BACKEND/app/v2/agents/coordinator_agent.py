"""Coordinator Agent (W2_MULTIAGENT.md §2, LLM_PROMPTS.md §2): the lightweight
faithfulness pre-filter, run BEFORE EFM — checks every claim the Reasoning
Agent made against the evidence bundle and strips anything unsupported,
logging what it removed. Its fallback runs this same consistency check in
plain Python (deterministic, no LLM needed to do a set-membership check),
which is why the Coordinator's fallback is meaningfully different from (and
more useful than) "just return a template."
"""
from __future__ import annotations

import json
import logging

from app.services.llm import LLMClient
from app.v2.agents import base

logger = logging.getLogger("sentinelx.v2.agents")

_SYSTEM_PROMPT = (
    "You are the Coordinator. You receive an evidence bundle and a reasoning "
    "object. Check that every claimed_feature and claimed_technique in the "
    "reasoning actually appears in the evidence bundle. Remove any that do "
    "not. Produce the final audience-appropriate narrative. Respond with "
    "ONLY a valid JSON object, no preamble, no markdown fences, in exactly "
    "this schema:\n"
    '{"narrative": "<string>", "claimed_features": [...], '
    '"claimed_techniques": [...], "removed_unsupported": [...]}'
)

_RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "narrative": {"type": "string"},
        "claimed_features": {"type": "array", "items": {"type": "string"}},
        "claimed_techniques": {"type": "array", "items": {"type": "string"}},
        "removed_unsupported": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["narrative", "claimed_features", "claimed_techniques", "removed_unsupported"],
}


def _build_user_prompt(evidence_bundle: dict, reasoning_result: dict, audience: str) -> str:
    return (
        f"EVIDENCE BUNDLE:\n{json.dumps(evidence_bundle)}\n\n"
        f"REASONING:\n{json.dumps(reasoning_result)}\n\n"
        f"AUDIENCE: {audience}\n\n"
        "Return the final JSON now."
    )


def _parse(raw: str) -> dict | None:
    data = base.load_json_or_none(raw)
    if data is None:
        return None
    required = ("narrative", "claimed_features", "claimed_techniques", "removed_unsupported")
    if not all(k in data for k in required):
        return None
    if not isinstance(data["narrative"], str):
        return None
    for key in ("claimed_features", "claimed_techniques", "removed_unsupported"):
        value = data[key]
        if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
            return None
    return {
        "narrative": data["narrative"],
        "claimed_features": data["claimed_features"],
        "claimed_techniques": data["claimed_techniques"],
        "removed_unsupported": data["removed_unsupported"],
    }


def _consistency_check(evidence_bundle: dict, reasoning_result: dict) -> tuple[list[str], list[str], list[str]]:
    evidence_features = {f["feature"] for f in evidence_bundle.get("features", [])}
    technique = evidence_bundle.get("technique") or {}
    evidence_technique_id = technique.get("technique_id")

    claimed_features = reasoning_result.get("claimed_features", [])
    claimed_techniques = reasoning_result.get("claimed_techniques", [])

    valid_features = [f for f in claimed_features if f in evidence_features]
    valid_techniques = [t for t in claimed_techniques if evidence_technique_id and t == evidence_technique_id]
    removed = [x for x in claimed_features if x not in valid_features] + [
        x for x in claimed_techniques if x not in valid_techniques
    ]
    return valid_features, valid_techniques, removed


def _fallback(evidence_bundle: dict, reasoning_result: dict) -> dict:
    valid_features, valid_techniques, removed = _consistency_check(evidence_bundle, reasoning_result)
    narrative = (
        reasoning_result.get("reasoning", "")
        + " [Auto-generated fallback — coordinator LLM unavailable; unsupported claims removed deterministically.]"
    )
    return {
        "narrative": narrative,
        "claimed_features": valid_features,
        "claimed_techniques": valid_techniques,
        "removed_unsupported": removed,
    }


def run(
    evidence_bundle: dict, reasoning_result: dict, audience: str = "analyst", llm_client: LLMClient | None = None
) -> tuple[dict, dict]:
    client = base.get_client(llm_client)
    user_prompt = _build_user_prompt(evidence_bundle, reasoning_result, audience)
    parsed = (
        base.call_with_retry(client, _SYSTEM_PROMPT, user_prompt, _RESPONSE_SCHEMA, _parse)
        if client is not None
        else None
    )
    fallback_used = parsed is None
    result = parsed if parsed is not None else _fallback(evidence_bundle, reasoning_result)
    # LLM_PROMPTS.md §2: "removed_unsupported is logged — a nonzero value is
    # itself a faithfulness signal (the reasoning agent tried to hallucinate;
    # the coordinator caught it)." — a real log line, not just a persisted
    # trace field, so it's visible in real time without querying the DB.
    removed = result.get("removed_unsupported") or []
    if removed:
        logger.warning("Coordinator removed unsupported claims: %s", removed)
    meta = {
        "llm_provider": client.provider_name if client is not None else "unavailable",
        "model_name": client.model_name if client is not None else "unavailable",
        "fallback_used": fallback_used,
    }
    return result, meta
