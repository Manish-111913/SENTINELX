"""Tests for narrate.py (AI_CONTRACTS.md §7, AI_GOLDEN_TESTS.md GT-6)."""
import json

import httpx
import pytest

from app.services import narrate


class _FakeLLMClient:
    provider_name = "fake"
    model_name = "fake-model-v1"

    def __init__(self, responses: list):
        self._responses = list(responses)

    def complete(self, system: str, user: str, schema: dict | None = None) -> str:
        response = self._responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def _attribution() -> dict:
    return {
        "top_features": [
            {"feature": "Flow Bytes/s", "value": 100.0, "contribution": 0.5},
            {"feature": "SYN Flag Count", "value": 1.0, "contribution": 0.3},
        ]
    }


def _detection() -> dict:
    return {"predicted_class": "DoS-Hulk", "confidence": 0.95}


def _techniques() -> list[dict]:
    return [
        {
            "technique_id": "T1498",
            "name": "Network Denial of Service",
            "tactic": "Impact",
            "severity": 0.8,
            "description": "...",
            "mitigation": "...",
        }
    ]


def _action() -> dict:
    return {
        "type": "BLOCK_IP",
        "target": "10.0.0.5",
        "policy": {"rule_id": "p1", "autonomy": "approval_required"},
    }


def test_valid_json_parses_and_claimed_features_are_subset_of_provided():
    provided = {f["feature"] for f in _attribution()["top_features"]}
    valid = json.dumps(
        {
            "narrative": "Blocked 10.0.0.5 due to high Flow Bytes/s and SYN Flag Count.",
            "claimed_features": ["Flow Bytes/s", "SYN Flag Count"],
            "claimed_techniques": ["T1498"],
        }
    )
    client = _FakeLLMClient([valid])
    result = narrate.generate(_attribution(), _detection(), _techniques(), _action(), llm_client=client)

    assert result["fallback_used"] is False
    assert result["narrative"]
    assert set(result["claimed_features"]) <= provided
    assert result["llm_provider"] == "fake"
    assert result["model_name"] == "fake-model-v1"


def test_invalid_json_then_valid_retry_succeeds():
    client = _FakeLLMClient(
        [
            "not json at all",
            json.dumps(
                {
                    "narrative": "ok",
                    "claimed_features": ["Flow Bytes/s"],
                    "claimed_techniques": ["T1498"],
                }
            ),
        ]
    )
    result = narrate.generate(_attribution(), _detection(), _techniques(), _action(), llm_client=client)
    assert result["fallback_used"] is False
    assert result["narrative"] == "ok"


def test_invalid_json_twice_falls_back_gt6():
    client = _FakeLLMClient(["still not json", '{"missing": "fields"}'])
    result = narrate.generate(_attribution(), _detection(), _techniques(), _action(), llm_client=client)

    assert result["fallback_used"] is True
    assert result["narrative"]  # deterministic template, never empty
    # Fallback claims exactly the provided features — never invents new ones.
    assert set(result["claimed_features"]) == {"Flow Bytes/s", "SYN Flag Count"}
    assert result["claimed_techniques"] == ["T1498"]
    # llm_provider/model_name still recorded even on fallback (GT-6).
    assert result["llm_provider"] == "fake"
    assert result["model_name"] == "fake-model-v1"


def test_connection_error_falls_back_without_crashing():
    client = _FakeLLMClient(
        [httpx.ConnectError("connection refused"), httpx.ConnectError("connection refused")]
    )
    result = narrate.generate(_attribution(), _detection(), _techniques(), _action(), llm_client=client)
    assert result["fallback_used"] is True
    assert result["narrative"]


def test_rejects_unknown_audience():
    client = _FakeLLMClient([])
    with pytest.raises(ValueError):
        narrate.generate(
            _attribution(), _detection(), _techniques(), _action(), audience="bogus", llm_client=client
        )


def test_markdown_fenced_json_is_stripped_and_parsed():
    """LLM_PROMPTS.md §1 Post-processing step 1: a model wrapping its JSON in
    ```json fences (despite being told not to) shouldn't alone count as a
    parse failure/trigger the fallback."""
    fenced = "```json\n" + json.dumps(
        {
            "narrative": "Blocked due to high Flow Bytes/s.",
            "claimed_features": ["Flow Bytes/s"],
            "claimed_techniques": ["T1498"],
        }
    ) + "\n```"
    client = _FakeLLMClient([fenced])
    result = narrate.generate(_attribution(), _detection(), _techniques(), _action(), llm_client=client)

    assert result["fallback_used"] is False
    assert result["claimed_features"] == ["Flow Bytes/s"]


def test_fallback_claims_only_top_3_features_and_one_technique():
    """LLM_PROMPTS.md §1 fallback template: "Primary drivers: {top 3 feature
    names}" and "claimed_techniques = [technique_id]" — a single primary
    technique, not every retrieved neighbor."""
    attribution = {
        "top_features": [
            {"feature": f"f{i}", "value": float(i), "contribution": 1.0 / (i + 1)}
            for i in range(5)
        ]
    }
    techniques = [
        {"technique_id": "T1498", "name": "DoS", "tactic": "Impact", "severity": 0.8,
         "description": "...", "mitigation": "..."},
        {"technique_id": "T1046", "name": "Discovery", "tactic": "Discovery", "severity": 0.5,
         "description": "...", "mitigation": "..."},
    ]
    client = _FakeLLMClient(["not json", "still not json"])
    result = narrate.generate(attribution, _detection(), techniques, _action(), llm_client=client)

    assert result["fallback_used"] is True
    assert result["claimed_features"] == ["f0", "f1", "f2"]
    assert result["claimed_techniques"] == ["T1498"]
    assert "[Auto-generated fallback" in result["narrative"]


def test_exec_audience_accepted():
    valid = json.dumps(
        {"narrative": "Impact summary.", "claimed_features": ["Flow Bytes/s"], "claimed_techniques": ["T1498"]}
    )
    client = _FakeLLMClient([valid])
    result = narrate.generate(
        _attribution(), _detection(), _techniques(), _action(), audience="exec", llm_client=client
    )
    assert result["audience"] == "exec"
