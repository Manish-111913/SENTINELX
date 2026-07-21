"""Grounded NL narrative generation (C2) — AI_MODELS.md §3.2-3.4,
EXPLAINABLE_AI.md §4. The narrative is a TRANSLATION of the attribution +
justification, not new reasoning: the system prompt forbids introducing any
cause outside the provided evidence, and the model must return structured
JSON so EFM can check it (AI_CONTRACTS.md §7).

CRITICAL (AI_CONTRACTS.md §7): if the LLM returns anything that isn't
parseable as NarrativeResult, retry once with a stricter instruction, then
fall back to a deterministic template narrative and flag it. A parse failure
must never crash the pipeline (AI_GOLDEN_TESTS.md GT-6).
"""
from __future__ import annotations

import json
import logging
import re

import httpx

from app.config import get_settings
from app.services.llm import LLMClient, get_llm_client

logger = logging.getLogger("sentinelx.narrate")


def _try_complete(client: LLMClient, system: str, user: str, schema: dict) -> str | None:
    """A network/provider failure (e.g. Ollama unreachable — AI_ENV_SETUP.md
    §11 "Ollama connection refused") must fall back exactly like a parse
    failure (AI_ENV_SETUP.md §10: "narration will fall back"), not crash the
    pipeline."""
    try:
        raw = client.complete(system, user, schema)
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("LLM completion failed (%s): %s", client.provider_name, exc)
        return None
    # LLM_PROMPTS.md §3: "log the raw LLM response ... (debugging + audit)" —
    # paired with the parsed-or-fallback outcome logged in generate() below.
    logger.info("Raw LLM response (%s/%s): %s", client.provider_name, client.model_name, raw)
    return raw

# LLM_PROMPTS.md §1 — "the EXACT prompt strings the application uses at
# runtime" (more authoritative/detailed than AI_MODELS.md §3.3's short
# illustrative version, which this doc explicitly expands on).
SYSTEM_PROMPT = (
    "You are SENTINELX's security explanation engine. Your job is to explain, "
    "in clear language, why a network flow was classified as an attack and "
    "why a prevention action was chosen.\n\n"
    "STRICT RULES:\n"
    "- You may ONLY reference the features, values, technique, and action "
    "provided in the input. Do NOT introduce any cause, feature, or "
    "technique that is not in the input.\n"
    "- Do NOT speculate about attacker identity, motivation, or events not "
    "in the data.\n"
    "- Be concise and factual. No marketing language.\n"
    "- You MUST respond with ONLY a valid JSON object, no preamble, no "
    "markdown fences, in exactly this schema:\n"
    '  {"narrative": "<your explanation as a string>", '
    '"claimed_features": ["<exact feature names you actually used>"], '
    '"claimed_techniques": ["<exact technique ids you actually used>"]}\n'
    "- Every name in claimed_features MUST be copied exactly from the "
    "provided top_features. Every id in claimed_techniques MUST be a "
    "provided technique id."
)

_RETRY_SUFFIX = (
    "\n\nYour previous response was not valid JSON matching the required schema. "
    "Return ONLY the JSON object described above — no other text."
)

_RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "narrative": {"type": "string"},
        "claimed_features": {"type": "array", "items": {"type": "string"}},
        "claimed_techniques": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["narrative", "claimed_features", "claimed_techniques"],
}

FALLBACK_TEMPLATE = (
    "Flow classified as {predicted_class} (confidence {confidence:.2f}). "
    "Primary drivers: {feature_list}. Mapped to {technique_id} {technique_name}. "
    "Action: {action_type} on {target}. [Auto-generated fallback — LLM "
    "explanation unavailable.]"
)

_FENCE_RE = re.compile(r"^```(?:json)?\s*\n?(.*?)\n?```$", re.DOTALL)


def _strip_markdown_fences(raw: str) -> str:
    """LLM_PROMPTS.md §1 Post-processing step 1: "If it fails: strip ```json
    fences, retry parse." Some models wrap JSON in fences despite being told
    not to — this shouldn't alone count as a parse failure."""
    text = raw.strip()
    match = _FENCE_RE.match(text)
    return match.group(1).strip() if match else text


def _build_user_prompt(
    detection: dict, top_features: list[dict], techniques: list[dict], action: dict, audience: str
) -> str:
    """LLM_PROMPTS.md §1 — the doc's own structured user prompt template."""
    feature_lines = (
        "\n".join(f"- {f['feature']} | {f['value']} | {f['contribution']}" for f in top_features)
        or "- (none provided)"
    )
    technique = techniques[0] if techniques else {}
    policy = action.get("policy") or {}

    if audience == "analyst":
        audience_instructions = (
            "be technical; reference the specific features and technique; "
            "end with the recommended next step."
        )
    else:
        risk_band = action.get("risk_band", "unknown")
        audience_instructions = (
            "no jargon; 2-3 sentences; focus on what was detected, the "
            f"business risk level ({risk_band}), and what action was taken."
        )

    return (
        "DETECTION:\n"
        f"- predicted_class: {detection.get('predicted_class')}\n"
        f"- confidence: {detection.get('confidence')}\n\n"
        "TOP CONTRIBUTING FEATURES (name | value | contribution toward the classification):\n"
        f"{feature_lines}\n\n"
        "ATT&CK TECHNIQUE:\n"
        f"- id: {technique.get('technique_id', 'unknown')}\n"
        f"- name: {technique.get('name', 'unknown')}\n"
        f"- tactic: {technique.get('tactic', 'unknown')}\n"
        f"- mitigation: {technique.get('mitigation', 'unknown')}\n\n"
        "PREVENTION ACTION CHOSEN:\n"
        f"- action_type: {action.get('type')}\n"
        f"- target: {action.get('target')}\n"
        f"- policy autonomy: {policy.get('autonomy')}\n\n"
        f"AUDIENCE: {audience}\n"
        f"- {audience_instructions}\n\n"
        "Produce the JSON now."
    )


def _parse_response(raw: str) -> dict | None:
    try:
        data = json.loads(_strip_markdown_fences(raw))
    except (json.JSONDecodeError, TypeError):
        return None
    if not isinstance(data, dict):
        return None
    if not all(key in data for key in ("narrative", "claimed_features", "claimed_techniques")):
        return None
    if not isinstance(data["narrative"], str):
        return None
    claimed_features, claimed_techniques = data["claimed_features"], data["claimed_techniques"]
    if not isinstance(claimed_features, list) or not isinstance(claimed_techniques, list):
        return None
    # Reject rather than str()-coerce: a model that returns whole feature
    # objects (not name strings) must not silently corrupt EFM's ANA scoring
    # with a garbage "feature name" like "{'feature': 'X', 'value': 1.0}".
    if not all(isinstance(f, str) for f in claimed_features):
        return None
    if not all(isinstance(t, str) for t in claimed_techniques):
        return None
    return {
        "narrative": data["narrative"],
        "claimed_features": claimed_features,
        "claimed_techniques": claimed_techniques,
    }


def _fallback_narrative(detection: dict, top_features: list[dict], techniques: list[dict], action: dict) -> dict:
    """LLM_PROMPTS.md §1 fallback template (deterministic, no LLM): claims
    only the top 3 drivers and the single primary technique — a template
    over real evidence, never invented content, and never more than the doc
    specifies."""
    top_3 = top_features[:3]
    feature_list = ", ".join(f["feature"] for f in top_3) or "none"
    technique = techniques[0] if techniques else {}
    technique_id = technique.get("technique_id", "unknown")
    narrative = FALLBACK_TEMPLATE.format(
        predicted_class=detection.get("predicted_class", "unknown"),
        confidence=detection.get("confidence", 0.0),
        feature_list=feature_list,
        technique_id=technique_id,
        technique_name=technique.get("name", "unknown"),
        action_type=action.get("type", "none"),
        target=action.get("target", "unknown"),
    )
    return {
        "narrative": narrative,
        "claimed_features": [f["feature"] for f in top_3],
        "claimed_techniques": [technique_id] if techniques else [],
    }


def generate(
    attribution: dict,
    detection: dict,
    techniques: list[dict],
    action: dict,
    audience: str = "analyst",
    llm_client: LLMClient | None = None,
) -> dict:
    """narrate.generate(attribution, detection, techniques, action, audience)
    -> NarrativeResult + provider metadata (AI_CONTRACTS.md §7)."""
    if audience not in ("analyst", "exec"):
        raise ValueError(f"Unknown audience: {audience}")

    top_features = attribution["top_features"]

    try:
        client = llm_client or get_llm_client()
    except ValueError as exc:
        # Misconfigured provider (e.g. LLM_PROVIDER=anthropic with no API key)
        # — no client to even attempt a completion with.
        logger.warning("LLM client unavailable: %s", exc)
        result = _fallback_narrative(detection, top_features, techniques, action)
        return {
            **result,
            "audience": audience,
            "llm_provider": get_settings().LLM_PROVIDER,
            "model_name": "unavailable",
            "fallback_used": True,
        }

    user_prompt = _build_user_prompt(detection, top_features, techniques, action, audience)

    raw = _try_complete(client, SYSTEM_PROMPT, user_prompt, _RESPONSE_SCHEMA)
    parsed = _parse_response(raw) if raw is not None else None

    if parsed is None:
        raw_retry = _try_complete(client, SYSTEM_PROMPT + _RETRY_SUFFIX, user_prompt, _RESPONSE_SCHEMA)
        parsed = _parse_response(raw_retry) if raw_retry is not None else None

    fallback_used = parsed is None
    result = parsed if parsed is not None else _fallback_narrative(detection, top_features, techniques, action)
    logger.info("Parsed narrative result (fallback_used=%s): %s", fallback_used, result)

    return {
        **result,
        "audience": audience,
        "llm_provider": client.provider_name,
        "model_name": client.model_name,
        "fallback_used": fallback_used,
    }
