"""Evidence Agent (W2_MULTIAGENT.md §2, LLM_PROMPTS.md §2): assembles ONLY the
provided facts into a structured bundle — no reasoning, no recommendations.
Fallback is a direct Python construction from the same real inputs (guaranteed
faithful, since there's no reasoning step to get wrong).
"""
from __future__ import annotations

from app.services.llm import LLMClient
from app.v2.agents import base

_SYSTEM_PROMPT = (
    "You are the Evidence Agent. Assemble ONLY the facts provided into a "
    "structured evidence bundle. Do not reason about causes or recommend "
    "actions. Respond with ONLY a valid JSON object, no preamble, no markdown "
    "fences, in exactly this schema:\n"
    '{"features": [{"feature": "<name>", "value": <number>, "contribution": <number>}], '
    '"technique": {"technique_id": "<id>", "name": "<name>", "tactic": "<tactic>"}, '
    '"action": {"type": "<action_type>", "target": "<target>"}, '
    '"correlated_alerts": <integer>}\n'
    "Copy values exactly from the input. Add nothing."
)

_RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "features": {"type": "array"},
        "technique": {"type": "object"},
        "action": {"type": "object"},
        "correlated_alerts": {"type": "integer"},
    },
    "required": ["features", "technique", "action", "correlated_alerts"],
}


def _build_user_prompt(
    detection: dict, top_features: list[dict], techniques: list[dict], action: dict, correlated_alerts: int
) -> str:
    feature_lines = (
        "\n".join(f"- {f['feature']} | {f['value']} | {f['contribution']}" for f in top_features)
        or "- (none provided)"
    )
    technique = techniques[0] if techniques else {}
    return (
        "DETECTION:\n"
        f"- predicted_class: {detection.get('predicted_class')}\n"
        f"- confidence: {detection.get('confidence')}\n\n"
        "TOP CONTRIBUTING FEATURES (name | value | contribution toward the classification):\n"
        f"{feature_lines}\n\n"
        "ATT&CK TECHNIQUE:\n"
        f"- id: {technique.get('technique_id', 'unknown')}\n"
        f"- name: {technique.get('name', 'unknown')}\n"
        f"- tactic: {technique.get('tactic', 'unknown')}\n\n"
        "PREVENTION ACTION CHOSEN:\n"
        f"- action_type: {action.get('type')}\n"
        f"- target: {action.get('target')}\n\n"
        f"CORRELATED ALERTS: {correlated_alerts}\n\n"
        "Return the evidence bundle JSON now."
    )


def _parse(raw: str) -> dict | None:
    data = base.load_json_or_none(raw)
    if data is None:
        return None
    if not all(k in data for k in ("features", "technique", "action", "correlated_alerts")):
        return None
    features, technique, action, correlated_alerts = (
        data["features"], data["technique"], data["action"], data["correlated_alerts"]
    )
    if not isinstance(features, list) or not isinstance(technique, dict) or not isinstance(action, dict):
        return None
    if not isinstance(correlated_alerts, int):
        return None
    for f in features:
        if not (isinstance(f, dict) and isinstance(f.get("feature"), str)):
            return None
    return data


def _fallback(top_features: list[dict], techniques: list[dict], action: dict, correlated_alerts: int) -> dict:
    technique = techniques[0] if techniques else {}
    return {
        "features": [dict(f) for f in top_features],
        "technique": (
            {k: technique.get(k) for k in ("technique_id", "name", "tactic")} if technique else {}
        ),
        "action": {"type": action.get("type"), "target": action.get("target")},
        "correlated_alerts": correlated_alerts,
    }


def run(
    detection: dict,
    top_features: list[dict],
    techniques: list[dict],
    action: dict,
    correlated_alerts: int = 0,
    llm_client: LLMClient | None = None,
) -> tuple[dict, dict]:
    """Returns (evidence_bundle, meta) where meta has llm_provider/model_name/fallback_used."""
    client = base.get_client(llm_client)
    user_prompt = _build_user_prompt(detection, top_features, techniques, action, correlated_alerts)
    parsed = (
        base.call_with_retry(client, _SYSTEM_PROMPT, user_prompt, _RESPONSE_SCHEMA, _parse)
        if client is not None
        else None
    )
    fallback_used = parsed is None
    bundle = parsed if parsed is not None else _fallback(top_features, techniques, action, correlated_alerts)
    meta = {
        "llm_provider": client.provider_name if client is not None else "unavailable",
        "model_name": client.model_name if client is not None else "unavailable",
        "fallback_used": fallback_used,
    }
    return bundle, meta
