from pathlib import Path

import pandas as pd
import pytest

import train as train_module
from app.auth.security import hash_password
from app.db import SessionLocal
from app.models import User
from app.services import detection, explain, ingestion

FIXTURE_DIR = Path(__file__).parent / "fixtures"
FIXTURE_CSV = FIXTURE_DIR / "synthetic_cicids_sample.csv"


@pytest.fixture(scope="module", autouse=True)
def _train_once():
    train_module.main(FIXTURE_DIR)
    detection._registry.reset()
    yield


def _sample_flow() -> dict:
    df = pd.read_csv(FIXTURE_CSV, low_memory=False)
    df.columns = [c.strip() for c in df.columns]
    # DoS Hulk row: an attack-class flow so SHAP/LIME explain something non-trivial.
    row = df[df["Label"] == "DoS Hulk"].iloc[0]
    feature_names = detection.get_feature_names()
    return {name: float(row[name]) for name in feature_names}


def test_attribute_shap_returns_k_features_sorted_and_valid():
    flow = _sample_flow()
    result = detection.predict(flow, model="xgboost")
    attribution = explain.attribute_shap(
        flow, result["predicted_class"], result["model_version_id"], k=5
    )

    assert attribution["method"] == "shap"
    assert len(attribution["top_features"]) == 5
    feature_names = set(detection.get_feature_names())
    contributions = [abs(f["contribution"]) for f in attribution["top_features"]]
    assert contributions == sorted(contributions, reverse=True)
    for f in attribution["top_features"]:
        assert f["feature"] in feature_names
        assert isinstance(f["value"], float)


def test_attribute_lime_returns_k_features_sorted_and_valid():
    flow = _sample_flow()
    result = detection.predict(flow, model="xgboost")
    attribution = explain.attribute_lime(
        flow, result["predicted_class"], result["model_version_id"], k=5
    )

    assert attribution["method"] == "lime"
    assert len(attribution["top_features"]) == 5
    feature_names = set(detection.get_feature_names())
    contributions = [abs(f["contribution"]) for f in attribution["top_features"]]
    assert contributions == sorted(contributions, reverse=True)
    for f in attribution["top_features"]:
        assert f["feature"] in feature_names


def test_attribute_rejects_unknown_method():
    flow = _sample_flow()
    with pytest.raises(ValueError):
        explain.attribute(flow, "DoS-Hulk", "v1", method="bogus")


def test_perturb_returns_before_after_and_consistent_changed_flag():
    flow = _sample_flow()
    original = detection.predict(flow, model="xgboost")
    attribution = explain.attribute_shap(
        flow, original["predicted_class"], original["model_version_id"], k=3
    )
    top_features = [f["feature"] for f in attribution["top_features"]]

    result = explain.perturb(flow, top_features, mode="remove")

    assert result["original"]["predicted_class"] == original["predicted_class"]
    assert result["features_perturbed"] == top_features
    assert result["changed"] == (
        result["original"]["predicted_class"] != result["perturbed"]["predicted_class"]
    )
    assert result["confidence_drop"] == pytest.approx(
        result["original"]["confidence"] - result["perturbed"]["confidence"]
    )


def test_perturb_replace_mode_uses_background_mean():
    flow = _sample_flow()
    result = explain.perturb(flow, [detection.get_feature_names()[0]], mode="replace")
    assert "changed" in result and isinstance(result["changed"], bool)


def test_perturb_rejects_empty_features():
    with pytest.raises(ValueError):
        explain.perturb(_sample_flow(), [], mode="remove")


def test_perturb_rejects_unknown_mode():
    with pytest.raises(ValueError):
        explain.perturb(_sample_flow(), ["x"], mode="bogus")


# --- API-level: explanation persisted at ingestion time, perturb endpoint, E2 export ---


def _login(client, email: str, role: str) -> str:
    db = SessionLocal()
    try:
        db.add(User(email=email, password_hash=hash_password("Password123!"), role=role))
        db.commit()
    finally:
        db.close()
    resp = client.post("/auth/login", json={"email": email, "password": "Password123!"})
    return resp.json()["access_token"]


def _seed_alerts(db) -> None:
    from tests.conftest import NullLLMClient

    source = ingestion.ReplaySource(FIXTURE_CSV)
    ingestion.run_replay(db, source, model="xgboost", llm_client=NullLLMClient())


def test_explanation_and_perturb_endpoints_and_e2_export(client):
    token = _login(client, "explain-admin@example.com", "admin")
    headers = {"Authorization": f"Bearer {token}"}

    db = SessionLocal()
    try:
        _seed_alerts(db)
    finally:
        db.close()

    alerts_resp = client.get(
        "/alerts", params={"class": "DoS-Hulk", "limit": 1}, headers=headers
    )
    alert_item = alerts_resp.json()["items"][0]
    alert_id = alert_item["id"]
    # Phase 9 (frontend wiring): the alerts table needs src/dst IP without a
    # second round-trip per row (FRONTEND_UI.md S3).
    assert alert_item["src_ip"]
    assert alert_item["dst_ip"]

    single_resp = client.get(f"/alerts/{alert_id}", headers=headers)
    assert single_resp.json()["src_ip"] == alert_item["src_ip"]

    shap_resp = client.get(f"/alerts/{alert_id}/explanation", headers=headers)
    assert shap_resp.status_code == 200
    shap_body = shap_resp.json()
    assert shap_body["method"] == "shap"
    assert len(shap_body["top_features"]) == explain.DEFAULT_K

    lime_resp = client.get(
        f"/alerts/{alert_id}/explanation", params={"method": "lime"}, headers=headers
    )
    assert lime_resp.status_code == 200
    assert lime_resp.json()["method"] == "lime"

    perturb_resp = client.post(f"/alerts/{alert_id}/perturb", json={}, headers=headers)
    assert perturb_resp.status_code == 200
    perturb_body = perturb_resp.json()
    assert "original" in perturb_body and "perturbed" in perturb_body
    assert len(perturb_body["features_perturbed"]) == explain.DEFAULT_K

    e2_resp = client.get(
        "/experiments/metrics", params={"exp": "E2"}, headers=headers
    )
    assert e2_resp.status_code == 200
    e2_body = e2_resp.json()
    assert e2_body["table"]
    for row in e2_body["table"]:
        assert 0.0 <= row["flip_rate"] <= 1.0
        assert row["n"] > 0


def test_explanation_404_for_unknown_alert(client):
    token = _login(client, "explain-viewer@example.com", "viewer")
    resp = client.get(
        "/alerts/does-not-exist/explanation",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 404
