"""W3 counterfactual/contrastive recourse tests. No LLM involved anywhere in
this workstream (pure ML inference), so — unlike W1/W2 — these run fast.
"""
import json
from pathlib import Path

import pandas as pd
import pytest

import train as train_module
from app.auth.security import hash_password
from app.db import SessionLocal
from app.models import Action, Alert, Flow, ThreatTechnique, User
from app.services import detection, ingestion
from app.v2.explain import contrastive, counterfactual, service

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
            exists = db.query(ThreatTechnique).filter(ThreatTechnique.technique_id == t["technique_id"]).first()
            if not exists:
                db.add(ThreatTechnique(**t))
        db.commit()
    finally:
        db.close()
    yield


class _NullLLMClient:
    """Never actually reasoned about — W3 has no LLM step — but ingestion
    always narrates, so this keeps that step instant/deterministic."""

    provider_name = "fake"
    model_name = "fake-model-v1"

    def complete(self, system, user, schema=None) -> str:
        return json.dumps({"narrative": "test", "claimed_features": [], "claimed_techniques": []})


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
        alert = ingestion.process_flow(db, flow_row, model="xgboost", llm_client=_NullLLMClient())
        assert alert is not None
        return alert.id
    finally:
        db.close()


# --- Pure search correctness ------------------------------------------------


def test_search_counterfactual_returns_valid_shape():
    alert_id = _make_dos_hulk_alert("10.250.1.1")
    db = SessionLocal()
    try:
        alert = db.get(Alert, alert_id)
        flow = db.get(Flow, alert.flow_id)
        result = counterfactual.search_counterfactual(flow.features_json, alert.predicted_class, alert.model_version_id)
        assert set(result) == {"counterfactual", "validity", "num_features_changed", "within_feasible_range"}
        assert isinstance(result["validity"], bool)
        assert result["num_features_changed"] == len(result["counterfactual"])
        for entry in result["counterfactual"]:
            assert set(entry) == {"feature", "from", "to_below", "to_above"}
            assert (entry["to_below"] is None) != (entry["to_above"] is None)
    finally:
        db.close()


def test_counterfactual_validity_is_independently_verifiable():
    """If validity=True, actually applying every committed change to the real
    flow must really flip detection.predict to BENIGN — not just trust the
    internal bookkeeping."""
    alert_id = _make_dos_hulk_alert("10.250.2.2")
    db = SessionLocal()
    try:
        alert = db.get(Alert, alert_id)
        flow = db.get(Flow, alert.flow_id)
        result = counterfactual.search_counterfactual(flow.features_json, alert.predicted_class, alert.model_version_id)
        if result["validity"]:
            candidate = dict(flow.features_json)
            for entry in result["counterfactual"]:
                candidate[entry["feature"]] = entry["to_below"] if entry["to_below"] is not None else entry["to_above"]
            verified = detection.predict(candidate, model="xgboost")
            assert verified["predicted_class"] == "BENIGN"
    finally:
        db.close()


def test_search_contrastive_absent_entries_independently_flip_to_benign():
    alert_id = _make_dos_hulk_alert("10.250.3.3")
    db = SessionLocal()
    try:
        alert = db.get(Alert, alert_id)
        flow = db.get(Flow, alert.flow_id)
        absent = contrastive.search_contrastive_absent(flow.features_json, alert.predicted_class, alert.model_version_id)
        assert isinstance(absent, list)
        for feature in absent:
            from app.services import explain

            result = explain.perturb(flow.features_json, [feature], mode="remove")
            assert result["perturbed"]["predicted_class"] == "BENIGN"
    finally:
        db.close()


# --- Service: persistence + xpe additive default ----------------------------


def test_build_justification_always_has_recourse_none_by_default():
    alert_id = _make_dos_hulk_alert("10.250.4.4")
    db = SessionLocal()
    try:
        action = db.query(Action).filter(Action.alert_id == alert_id).order_by(Action.created_at.desc()).first()
        assert action is not None
        assert "recourse" in action.justification_json
        assert action.justification_json["recourse"] is None
    finally:
        db.close()


def test_generate_recourse_persists_into_action_justification():
    alert_id = _make_dos_hulk_alert("10.250.5.5")
    db = SessionLocal()
    try:
        recourse = service.generate_recourse(db, alert_id)
        assert set(recourse) == {
            "counterfactual", "contrastive_absent", "validity", "num_features_changed", "within_feasible_range", "note",
        }
        action = db.query(Action).filter(Action.alert_id == alert_id).order_by(Action.created_at.desc()).first()
        assert action.justification_json["recourse"] == recourse
    finally:
        db.close()


def test_generate_recourse_unknown_alert_raises():
    db = SessionLocal()
    try:
        with pytest.raises(service.RecourseServiceError):
            service.generate_recourse(db, "not-a-real-id")
    finally:
        db.close()


def test_generate_recourse_rejects_benign_alert():
    """process_flow never raises an Alert for BENIGN (IDS.md §4: BENIGN has
    no alert threshold), so there's no way to reach one through real
    ingestion — construct one directly to exercise generate_recourse's own
    guard against it."""
    db = SessionLocal()
    try:
        from app.models import ModelVersion

        flow_row = _dos_hulk_row("10.250.6.6")
        model_version = db.query(ModelVersion).filter(ModelVersion.kind == "xgboost").first()
        assert model_version is not None

        flow = Flow(src_ip="10.250.6.6", dst_ip="0.0.0.0", src_port=1, dst_port=1, protocol="TCP", features_json=flow_row, source="test")
        db.add(flow)
        db.flush()
        benign_alert = Alert(
            flow_id=flow.id,
            predicted_class="BENIGN",
            confidence=0.9,
            model_version_id=model_version.id,
            threshold=0.5,
            status="new",
            severity=0.0,
        )
        db.add(benign_alert)
        db.commit()

        with pytest.raises(service.RecourseServiceError):
            service.generate_recourse(db, benign_alert.id)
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


def test_recourse_endpoint_open_to_any_authenticated_role(client):
    alert_id = _make_dos_hulk_alert("10.250.7.7")
    token = _login(client, "w3-viewer@example.com", "viewer")
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.get(f"/v2/recourse/{alert_id}", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert "note" in body
    assert isinstance(body["counterfactual"], list)


def test_recourse_endpoint_404_for_unknown_alert(client):
    token = _login(client, "w3-viewer2@example.com", "viewer")
    headers = {"Authorization": f"Bearer {token}"}
    resp = client.get("/v2/recourse/not-a-real-id", headers=headers)
    assert resp.status_code == 404


def test_recourse_endpoint_requires_auth(client):
    resp = client.get("/v2/recourse/some-id")
    assert resp.status_code == 401


def test_recourse_endpoint_503s_when_enable_counterfactuals_is_off(client, monkeypatch):
    from app.config import get_settings

    alert_id = _make_dos_hulk_alert("10.250.7.8")
    token = _login(client, "w3-viewer3@example.com", "viewer")
    headers = {"Authorization": f"Bearer {token}"}

    monkeypatch.setattr(get_settings(), "ENABLE_COUNTERFACTUALS", False)
    resp = client.get(f"/v2/recourse/{alert_id}", headers=headers)
    assert resp.status_code == 503
    assert "ENABLE_COUNTERFACTUALS" in resp.json()["detail"]
