"""Reasoning Agent (W2_MULTIAGENT.md §2, LLM_PROMPTS.md §2): from the evidence
bundle ONLY, proposes the causal story + must cite the exact feature/technique
names it relies on — this is what the Coordinator checks next.
"""
from __future__ import annotations

import json

from app.services.llm import LLMClient
from app.v2.agents import base

_SYSTEM_PROMPT = (
    "You are the Reasoning Agent. Using ONLY the evidence bundle, explain why "
    "this is the given attack class and why the action is appropriate. You "
    "MUST cite the exact feature names and technique id you rely on. Respond "
    "with ONLY a valid JSON object, no preamble, no markdown fences, in "
    "exactly this schema:\n"
    '{"reasoning": "<your explanation as a string>", '
    '"claimed_features": ["<exact feature names you actually used>"], '
    '"claimed_techniques": ["<exact technique ids you actually used>"]}\n'
    "Do not introduce anything not in the evidence bundle."
)

_RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "reasoning": {"type": "string"},
        "claimed_features": {"type": "array", "items": {"type": "string"}},
        "claimed_techniques": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["reasoning", "claimed_features", "claimed_techniques"],
}


def _build_user_prompt(evidence_bundle: dict, audience: str) -> str:
    return (
        "EVIDENCE BUNDLE:\n"
        f"{json.dumps(evidence_bundle)}\n\n"
        f"AUDIENCE: {audience}\n\n"
        "Return the reasoning JSON now."
    )


def _parse(raw: str) -> dict | None:
    data = base.load_json_or_none(raw)
    if data is None:
        return None
    if not all(k in data for k in ("reasoning", "claimed_features", "claimed_techniques")):
        return None
    if not isinstance(data["reasoning"], str):
        return None
    claimed_features, claimed_techniques = data["claimed_features"], data["claimed_techniques"]
    if not isinstance(claimed_features, list) or not isinstance(claimed_techniques, list):
        return None
    if not all(isinstance(f, str) for f in claimed_features):
        return None
    if not all(isinstance(t, str) for t in claimed_techniques):
        return None
    return {
        "reasoning": data["reasoning"],
        "claimed_features": claimed_features,
        "claimed_techniques": claimed_techniques,
    }


def _fallback(evidence_bundle: dict) -> dict:
    features = evidence_bundle.get("features", [])[:3]
    technique = evidence_bundle.get("technique") or {}
    technique_id = technique.get("technique_id")
    feature_names = [f["feature"] for f in features]
    reasoning = (
        f"Primary drivers: {', '.join(feature_names) or 'none'}. Mapped to "
        f"{technique_id or 'an unmapped technique'}. [Auto-generated fallback "
        "— reasoning agent LLM unavailable.]"
    )
    return {
        "reasoning": reasoning,
        "claimed_features": feature_names,
        "claimed_techniques": [technique_id] if technique_id else [],
    }


def run(evidence_bundle: dict, audience: str = "analyst", llm_client: LLMClient | None = None) -> tuple[dict, dict]:
    client = base.get_client(llm_client)
    user_prompt = _build_user_prompt(evidence_bundle, audience)
    parsed = (
        base.call_with_retry(client, _SYSTEM_PROMPT, user_prompt, _RESPONSE_SCHEMA, _parse)
        if client is not None
        else None
    )
    fallback_used = parsed is None
    result = parsed if parsed is not None else _fallback(evidence_bundle)
    meta = {
        "llm_provider": client.provider_name if client is not None else "unavailable",
        "model_name": client.model_name if client is not None else "unavailable",
        "fallback_used": fallback_used,
    }
    return result, meta
