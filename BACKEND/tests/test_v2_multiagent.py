"""W2 multi-agent tests: unit tests for each agent's parse/fallback logic
(fast, no model needed), plus real end-to-end tests over a trained model and
real SHAP (only the LLM is faked, same pattern as test_narration_worker.py
and test_v2_adversarial.py).
"""
import json
from pathlib import Path

import pandas as pd
import pytest

import train as train_module
from app.auth.security import hash_password
from app.db import SessionLocal
from app.models import Narrative, ThreatTechnique, User
from app.services import detection, ingestion
from app.v2.agents import coordinator_agent, evidence_agent, orchestrator, reasoning_agent, service

FIXTURE_DIR = Path(__file__).parent / "fixtures"
FIXTURE_CSV = FIXTURE_DIR / "synthetic_cicids_sample.csv"
ATTACK_SUBSET_PATH = Path(__file__).parent.parent / "app" / "data" / "attack_subset.json"


@pytest.fixture(scope="module", autouse=True)
def _train_once():
    train_module.main(FIXTURE_DIR)
    detection._registry.reset()
    yield


@pytest.fixture(scope="module", autouse=True)
def _seed_threat_techniques():
    db = SessionLocal()
    try:
        techniques = json.loads(ATTACK_SUBSET_PATH.read_text(encoding="utf-8"))
        for t in techniques:
            exists = (
                db.query(ThreatTechnique).filter(ThreatTechnique.technique_id == t["technique_id"]).first()
            )
            if not exists:
                db.add(ThreatTechnique(**t))
        db.commit()
    finally:
        db.close()
    yield


# --- Pure unit tests: parse / fallback (no model, no network) --------------


def test_evidence_agent_parse_rejects_missing_keys():
    assert evidence_agent._parse(json.dumps({"features": []})) is None


def test_evidence_agent_parse_rejects_non_dict_feature():
    assert evidence_agent._parse(json.dumps(
        {"features": ["not-a-dict"], "technique": {}, "action": {}, "correlated_alerts": 0}
    )) is None


def test_evidence_agent_parse_accepts_valid_shape():
    data = {
        "features": [{"feature": "A", "value": 1.0, "contribution": 0.5}],
        "technique": {"technique_id": "T1498"},
        "action": {"type": "BLOCK_IP", "target": "10.0.0.1"},
        "correlated_alerts": 2,
    }
    assert evidence_agent._parse(json.dumps(data)) == data


def test_evidence_agent_fallback_is_faithful_to_real_inputs():
    top_features = [{"feature": "A", "value": 1.0, "contribution": 0.5}]
    techniques = [{"technique_id": "T1498", "name": "DoS", "tactic": "Impact"}]
    action = {"type": "BLOCK_IP", "target": "10.0.0.1"}
    bundle = evidence_agent._fallback(top_features, techniques, action, 3)
    assert bundle["features"] == top_features
    assert bundle["technique"]["technique_id"] == "T1498"
    assert bundle["correlated_alerts"] == 3


def test_reasoning_agent_parse_rejects_non_string_claimed_feature():
    assert reasoning_agent._parse(json.dumps(
        {"reasoning": "x", "claimed_features": [123], "claimed_techniques": []}
    )) is None


def test_reasoning_agent_fallback_cites_evidence_features():
    bundle = {
        "features": [{"feature": "A", "value": 1.0, "contribution": 0.9}],
        "technique": {"technique_id": "T1498"},
    }
    result = reasoning_agent._fallback(bundle)
    assert result["claimed_features"] == ["A"]
    assert result["claimed_techniques"] == ["T1498"]


def test_coordinator_agent_fallback_strips_unsupported_claims():
    bundle = {
        "features": [{"feature": "A", "value": 1.0, "contribution": 0.9}],
        "technique": {"technique_id": "T1498"},
    }
    reasoning_result = {
        "reasoning": "Because of A and B.",
        "claimed_features": ["A", "NotInEvidence"],
        "claimed_techniques": ["T1498", "T9999"],
    }
    result = coordinator_agent._fallback(bundle, reasoning_result)
    assert result["claimed_features"] == ["A"]
    assert result["claimed_techniques"] == ["T1498"]
    assert set(result["removed_unsupported"]) == {"NotInEvidence", "T9999"}


def test_coordinator_agent_fallback_keeps_everything_when_fully_supported():
    bundle = {"features": [{"feature": "A"}], "technique": {"technique_id": "T1498"}}
    reasoning_result = {"reasoning": "x", "claimed_features": ["A"], "claimed_techniques": ["T1498"]}
    result = coordinator_agent._fallback(bundle, reasoning_result)
    assert result["removed_unsupported"] == []


# --- Fake multi-agent LLM client for end-to-end tests -----------------------


class _FakeAgentLLMClient:
    """Cites ALL of the given feature names (normally the flow's full real
    top-k SHAP set) so ANA against that same top-k is a clean 1.0 — a
    faithful multi-agent run, not a partial-citation one."""

    provider_name = "fake"
    model_name = "fake-agents-v1"

    def __init__(self, feature_names: list[str], technique_id: str):
        self._feature_names = feature_names
        self._technique_id = technique_id

    def complete(self, system: str, user: str, schema=None) -> str:
        if "Evidence Agent" in system:
            return json.dumps(
                {
                    "features": [{"feature": f, "value": 1.0, "contribution": 0.5} for f in self._feature_names],
                    "technique": {"technique_id": self._technique_id, "name": "test", "tactic": "Impact"},
                    "action": {"type": "BLOCK_IP", "target": "10.0.0.1"},
                    "correlated_alerts": 0,
                }
            )
        if "Reasoning Agent" in system:
            return json.dumps(
                {
                    "reasoning": f"Classified due to {', '.join(self._feature_names)}.",
                    "claimed_features": self._feature_names,
                    "claimed_techniques": [self._technique_id],
                }
            )
        if "Coordinator" in system:
            return json.dumps(
                {
                    "narrative": f"Final narrative: {', '.join(self._feature_names)} drove this classification.",
                    "claimed_features": self._feature_names,
                    "claimed_techniques": [self._technique_id],
                    "removed_unsupported": [],
                }
            )
        raise AssertionError(f"unexpected system prompt: {system[:60]}")


import re

_FEATURE_LINE_RE = re.compile(r"^- (.+?) \| ")


class _FakeSingleLLMClient:
    """Faithful fake for the v1 single-narrator prompt used by ingestion when
    seeding a test alert — distinct from _FakeAgentLLMClient, which only
    understands the W2 agent prompts. See test_v2_adversarial.py for the
    same pattern."""

    provider_name = "fake"
    model_name = "fake-model-v1"

    def complete(self, system: str, user: str, schema=None) -> str:
        claimed = [
            m.group(1)
            for line in user.splitlines()
            if (m := _FEATURE_LINE_RE.match(line)) and m.group(1) != "(none provided)"
        ]
        return json.dumps(
            {
                "narrative": f"Flow classified based on {', '.join(claimed) or 'no cited features'}.",
                "claimed_features": claimed,
                "claimed_techniques": ["T1498"],
            }
        )


def _dos_hulk_row(distinguisher: str) -> dict:
    df = pd.read_csv(FIXTURE_CSV, low_memory=False)
    df.columns = [c.strip() for c in df.columns]
    row = df[df["Label"] == "DoS Hulk"].iloc[0]
    feature_names = detection.get_feature_names()
    flow = {name: float(row[name]) for name in feature_names}
    flow["Source IP"] = distinguisher
    return flow


def _make_dos_hulk_alert(distinguisher: str) -> str:
    db = SessionLocal()
    try:
        flow_row = _dos_hulk_row(distinguisher)
        alert = ingestion.process_flow(db, flow_row, model="xgboost", llm_client=_FakeSingleLLMClient())
        assert alert is not None
        return alert.id
    finally:
        db.close()


def test_orchestrator_assembles_three_step_trace():
    alert_id = _make_dos_hulk_alert("10.240.1.1")
    db = SessionLocal()
    try:
        from app.models import Alert, Attribution

        alert = db.get(Alert, alert_id)
        attribution_row = (
            db.query(Attribution).filter(Attribution.alert_id == alert_id, Attribution.method == "shap").first()
        )
        real_features = [f["feature"] for f in attribution_row.top_features_json]
        fake_client = _FakeAgentLLMClient(real_features, "T1498")

        detection_dict = {"predicted_class": alert.predicted_class, "confidence": alert.confidence}
        narrative_result, trace = orchestrator.run(
            detection_dict,
            attribution_row.top_features_json,
            [{"technique_id": "T1498", "name": "DoS", "tactic": "Impact"}],
            {"type": "BLOCK_IP", "target": "10.0.0.1"},
            llm_client=fake_client,
        )
        assert set(trace) == {"evidence_bundle", "reasoning", "coordinator"}
        assert narrative_result["claimed_features"] == real_features
        assert narrative_result["fallback_used"] is False
    finally:
        db.close()


def test_generate_multiagent_narrative_persists_a_separate_narrative_row():
    alert_id = _make_dos_hulk_alert("10.240.2.2")
    db = SessionLocal()
    try:
        from app.models import Attribution

        attribution_row = (
            db.query(Attribution).filter(Attribution.alert_id == alert_id, Attribution.method == "shap").first()
        )
        real_features = [f["feature"] for f in attribution_row.top_features_json]
        fake_client = _FakeAgentLLMClient(real_features, "T1498")

        narrative = service.generate_multiagent_narrative(db, alert_id, llm_client=fake_client)
        assert narrative.explainer_mode == "multiagent"
        assert set(narrative.agent_trace_json) == {"evidence_bundle", "reasoning", "coordinator"}
        assert 0.0 <= narrative.efm <= 1.0
        # Citing the flow's ENTIRE real top-k SHAP set should score perfectly
        # against itself (ANA=1.0 exactly, by efm.compute's own formula).
        assert narrative.efm_ana == 1.0

        # The single-LLM narrative from ingestion still exists, untouched.
        single_count = (
            db.query(Narrative)
            .filter(Narrative.alert_id == alert_id, Narrative.explainer_mode.is_(None))
            .count()
        )
        assert single_count == 1
    finally:
        db.close()


def test_generate_multiagent_narrative_unknown_alert_raises():
    db = SessionLocal()
    try:
        with pytest.raises(service.MultiagentServiceError):
            service.generate_multiagent_narrative(db, "not-a-real-id")
    finally:
        db.close()


def test_latest_trace_returns_none_when_no_multiagent_narrative_exists():
    alert_id = _make_dos_hulk_alert("10.240.3.3")
    db = SessionLocal()
    try:
        assert service.latest_trace(db, alert_id) is None
    finally:
        db.close()


# --- API level ---------------------------------------------------------


def _login(client, email: str, role: str) -> str:
    db = SessionLocal()
    try:
        db.add(User(email=email, password_hash=hash_password("Password123!"), role=role))
        db.commit()
    finally:
        db.close()
    resp = client.post("/auth/login", json={"email": email, "password": "Password123!"})
    return resp.json()["access_token"]


def test_multiagent_endpoints_require_researcher_role(client):
    alert_id = _make_dos_hulk_alert("10.240.4.4")
    viewer_token = _login(client, "w2-viewer@example.com", "viewer")
    headers = {"Authorization": f"Bearer {viewer_token}"}

    resp = client.post(f"/v2/narratives/{alert_id}/multiagent", json={}, headers=headers)
    assert resp.status_code == 403

    resp = client.get(f"/v2/narratives/{alert_id}/trace", headers=headers)
    assert resp.status_code == 403


def test_trace_endpoint_404s_before_generation_then_200s_after(client):
    alert_id = _make_dos_hulk_alert("10.240.5.5")
    token = _login(client, "w2-researcher@example.com", "researcher")
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.get(f"/v2/narratives/{alert_id}/trace", headers=headers)
    assert resp.status_code == 404

    resp = client.post(f"/v2/narratives/{alert_id}/multiagent", json={}, headers=headers)
    assert resp.status_code == 200
    assert resp.json()["explainer_mode"] == "multiagent"

    resp = client.get(f"/v2/narratives/{alert_id}/trace", headers=headers)
    assert resp.status_code == 200
    assert set(resp.json()) == {"evidence_bundle", "reasoning", "coordinator"}


def test_get_narrative_mode_param_distinguishes_single_vs_multiagent(client):
    alert_id = _make_dos_hulk_alert("10.240.6.6")
    token = _login(client, "w2-researcher2@example.com", "researcher")
    headers = {"Authorization": f"Bearer {token}"}

    client.post(f"/v2/narratives/{alert_id}/multiagent", json={}, headers=headers)

    single_resp = client.get(f"/narratives/{alert_id}", params={"mode": "single"}, headers=headers)
    assert single_resp.status_code == 200
    assert single_resp.json()["explainer_mode"] is None

    multiagent_resp = client.get(f"/narratives/{alert_id}", params={"mode": "multiagent"}, headers=headers)
    assert multiagent_resp.status_code == 200
    assert multiagent_resp.json()["explainer_mode"] == "multiagent"

    # Default (no mode param) matches the old, pre-W2 behavior exactly.
    default_resp = client.get(f"/narratives/{alert_id}", headers=headers)
    assert default_resp.status_code == 200
    assert default_resp.json()["explainer_mode"] is None


def test_get_narrative_default_mode_follows_explainer_mode_setting(client, monkeypatch):
    """W2_MULTIAGENT.md §4: the config flag is supposed to make single/
    multiagent "directly swappable" — omitting `mode` must now genuinely
    follow settings.EXPLAINER_MODE, not a hardcoded literal."""
    from app.config import get_settings

    alert_id = _make_dos_hulk_alert("10.240.7.7")
    token = _login(client, "w2-researcher3@example.com", "researcher")
    headers = {"Authorization": f"Bearer {token}"}
    client.post(f"/v2/narratives/{alert_id}/multiagent", json={}, headers=headers)

    monkeypatch.setattr(get_settings(), "EXPLAINER_MODE", "multiagent")
    resp = client.get(f"/narratives/{alert_id}", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["explainer_mode"] == "multiagent"


# --- E8 paired single-vs-multiagent metrics (W2_MULTIAGENT.md §5/§6) --------


class _FakeCombinedLLMClient:
    """Understands BOTH v1's single-narrator prompt AND the three W2 agent
    prompts, needed because compute_e8_metrics genuinely calls both
    narrate.generate() and orchestrator.run() with the same injected client."""

    provider_name = "fake"
    model_name = "fake-combined-v1"

    def __init__(self, feature_names: list[str], technique_id: str):
        self._feature_names = feature_names
        self._technique_id = technique_id

    def complete(self, system: str, user: str, schema=None) -> str:
        if "Evidence Agent" in system:
            return json.dumps(
                {
                    "features": [{"feature": f, "value": 1.0, "contribution": 0.5} for f in self._feature_names],
                    "technique": {"technique_id": self._technique_id, "name": "test", "tactic": "Impact"},
                    "action": {"type": "BLOCK_IP", "target": "10.0.0.1"},
                    "correlated_alerts": 0,
                }
            )
        if "Reasoning Agent" in system:
            return json.dumps(
                {
                    "reasoning": f"Classified due to {', '.join(self._feature_names)}.",
                    "claimed_features": self._feature_names,
                    "claimed_techniques": [self._technique_id],
                }
            )
        if "Coordinator" in system:
            return json.dumps(
                {
                    "narrative": f"Final narrative: {', '.join(self._feature_names)} drove this classification.",
                    "claimed_features": self._feature_names,
                    "claimed_techniques": [self._technique_id],
                    "removed_unsupported": [],
                }
            )
        # v1's single-narrator prompt: parse claimed features from the
        # "TOP CONTRIBUTING FEATURES" block, same as _FakeSingleLLMClient.
        claimed = [
            m.group(1)
            for line in user.splitlines()
            if (m := _FEATURE_LINE_RE.match(line)) and m.group(1) != "(none provided)"
        ]
        return json.dumps(
            {
                "narrative": f"Flow classified based on {', '.join(claimed) or 'no cited features'}.",
                "claimed_features": claimed,
                "claimed_techniques": [self._technique_id],
            }
        )


def test_compute_e8_metrics_returns_real_paired_comparison():
    alert_id = _make_dos_hulk_alert("10.240.8.8")
    db = SessionLocal()
    try:
        from app.models import Attribution

        attribution_row = (
            db.query(Attribution).filter(Attribution.alert_id == alert_id, Attribution.method == "shap").first()
        )
        real_features = [f["feature"] for f in attribution_row.top_features_json]
        fake_client = _FakeCombinedLLMClient(real_features, "T1498")

        metrics = service.compute_e8_metrics(db, sample_size=1, llm_client=fake_client)
        assert metrics["n"] > 0
        # Both narrators cite the full real top-k here -> ANA=1.0 both sides,
        # so EFM should match closely (a faithful single vs faithful multi).
        assert 0.0 <= metrics["mean_efm_single"] <= 1.0
        assert 0.0 <= metrics["mean_efm_multiagent"] <= 1.0
        assert metrics["llm_calls_single"] == 1
        assert metrics["llm_calls_multiagent"] == 3
        assert metrics["mean_latency_seconds_single"] >= 0.0
        assert metrics["mean_latency_seconds_multiagent"] >= 0.0
    finally:
        db.close()


def test_e8_metrics_endpoint_requires_researcher_role(client):
    _make_dos_hulk_alert("10.240.9.9")
    viewer_token = _login(client, "w2-viewer2@example.com", "viewer")
    resp = client.get(
        "/v2/narratives/e8-metrics", headers={"Authorization": f"Bearer {viewer_token}"}
    )
    assert resp.status_code == 403
