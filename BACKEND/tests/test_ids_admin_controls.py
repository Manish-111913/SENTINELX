"""Tests for IDS.md §4 features found missing on a fresh re-read of AI_MODELS.md
/ IDS.md / AI_CONTRACTS.md against the running system: alert deduplication,
admin-tunable per-class thresholds, and the alert-ack endpoint (BACKEND.md §4)."""
from pathlib import Path

import pandas as pd
import pytest

import train as train_module
from app.auth.security import hash_password
from app.db import SessionLocal
from app.models import Alert, User
from app.services import detection, ingestion
from app.services.preprocess import ATTACK_CLASSES
from tests.conftest import NullLLMClient

FIXTURE_DIR = Path(__file__).parent / "fixtures"
FIXTURE_CSV = FIXTURE_DIR / "synthetic_cicids_sample.csv"


@pytest.fixture(scope="module", autouse=True)
def _train_once():
    train_module.main(FIXTURE_DIR)
    detection._registry.reset()
    yield


def _dos_hulk_row(distinguisher: str = "") -> dict:
    """`distinguisher` overrides Source IP so calls across test
    functions/modules don't collide under alert deduplication (IDS.md §4)
    when a fresh alert is actually wanted. This fixture (unlike a real
    metadata-stripped CICIDS2017 distribution) ships real Source IP values,
    so `_flow_meta` uses those directly rather than ingestion.py's
    content-hash synthetic-IP fallback — nudging a feature does nothing."""
    df = pd.read_csv(FIXTURE_CSV, low_memory=False)
    df.columns = [c.strip() for c in df.columns]
    row = df[df["Label"] == "DoS Hulk"].iloc[0].to_dict()
    if distinguisher:
        row["Source IP"] = distinguisher
    return row


def _login(client, email: str, role: str) -> str:
    db = SessionLocal()
    try:
        db.add(User(email=email, password_hash=hash_password("Password123!"), role=role))
        db.commit()
    finally:
        db.close()
    resp = client.post("/auth/login", json={"email": email, "password": "Password123!"})
    return resp.json()["access_token"]


# --- Deduplication (IDS.md §4) ---


def test_replaying_the_same_flow_increments_duplicate_count_not_a_new_row():
    db = SessionLocal()
    try:
        row = _dos_hulk_row(distinguisher="10.222.1.1")
        first = ingestion.process_flow(db, row, llm_client=NullLLMClient())
        assert first is not None
        assert first.duplicate_count == 1

        second = ingestion.process_flow(db, dict(row), llm_client=NullLLMClient())

        assert second is not None
        assert second.id == first.id
        assert second.duplicate_count == 2
        # Only one Alert row exists for this (src, class) pair, not two.
        count = (
            db.query(Alert)
            .filter(Alert.predicted_class == first.predicted_class, Alert.id == first.id)
            .count()
        )
        assert count == 1
    finally:
        db.close()


def test_acked_alert_is_not_matched_by_dedup():
    db = SessionLocal()
    try:
        row = _dos_hulk_row(distinguisher="10.222.2.2")

        first = ingestion.process_flow(db, row, llm_client=NullLLMClient())
        assert first is not None
        first.status = "ack"
        db.commit()

        second = ingestion.process_flow(db, dict(row), llm_client=NullLLMClient())

        assert second is not None
        assert second.id != first.id
        assert second.duplicate_count == 1
    finally:
        db.close()


# --- Admin-tunable thresholds (IDS.md §4, BACKEND.md §4) ---


def test_get_thresholds_defaults_to_0_5_for_every_attack_class():
    db = SessionLocal()
    try:
        thresholds = detection.get_thresholds(db)
    finally:
        db.close()
    assert set(thresholds) == set(ATTACK_CLASSES)
    assert all(v == 0.5 for v in thresholds.values())


def test_set_thresholds_persists_and_merges_with_defaults():
    db = SessionLocal()
    try:
        merged = detection.set_thresholds(db, {"DoS-Hulk": 0.9})
        assert merged["DoS-Hulk"] == 0.9
        # Untouched classes keep the default.
        assert merged["PortScan"] == 0.5

        reloaded = detection.get_thresholds(db)
        assert reloaded["DoS-Hulk"] == 0.9
    finally:
        db.close()


def test_set_thresholds_rejects_unknown_class_and_out_of_range_value():
    db = SessionLocal()
    try:
        with pytest.raises(ValueError):
            detection.set_thresholds(db, {"NOT-A-CLASS": 0.5})
        with pytest.raises(ValueError):
            detection.set_thresholds(db, {"DoS-Hulk": 1.5})
    finally:
        db.close()


def test_raising_a_class_threshold_above_actual_confidence_suppresses_the_alert():
    db = SessionLocal()
    try:
        row = _dos_hulk_row()
        row = dict(row)
        row["Flow Duration"] = float(row.get("Flow Duration", 0)) + 12345.0
        result = detection.predict(row, model="xgboost")
        assert result["predicted_class"] == "DoS-Hulk"

        detection.set_thresholds(db, {"DoS-Hulk": min(1.0, result["confidence"] + 0.01)})
        suppressed = ingestion.process_flow(db, dict(row), llm_client=NullLLMClient())
        assert suppressed is None

        detection.set_thresholds(db, {"DoS-Hulk": 0.5})
    finally:
        db.close()


def test_admin_thresholds_endpoints_require_admin_role(client):
    token = _login(client, "threshold-admin@example.com", "admin")
    headers = {"Authorization": f"Bearer {token}"}

    get_resp = client.get("/admin/thresholds", headers=headers)
    assert get_resp.status_code == 200
    assert set(get_resp.json()["thresholds"]) == set(ATTACK_CLASSES)

    post_resp = client.post(
        "/admin/thresholds", json={"thresholds": {"SSH-Patator": 0.8}}, headers=headers
    )
    assert post_resp.status_code == 200
    assert post_resp.json()["thresholds"]["SSH-Patator"] == 0.8

    bad_resp = client.post(
        "/admin/thresholds", json={"thresholds": {"SSH-Patator": 5.0}}, headers=headers
    )
    assert bad_resp.status_code == 400


def test_admin_thresholds_forbidden_for_non_admin(client):
    token = _login(client, "threshold-viewer@example.com", "viewer")
    resp = client.get(
        "/admin/thresholds", headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 403


# --- Alert ack (BACKEND.md §4) ---


def test_ack_alert_endpoint_moves_status_to_ack(client):
    token = _login(client, "ack-analyst@example.com", "analyst")
    headers = {"Authorization": f"Bearer {token}"}

    db = SessionLocal()
    try:
        source = ingestion.ReplaySource(FIXTURE_CSV)
        ingestion.run_replay(db, source, llm_client=NullLLMClient())
    finally:
        db.close()

    list_resp = client.get("/alerts", params={"limit": 1}, headers=headers)
    alert_id = list_resp.json()["items"][0]["id"]

    ack_resp = client.post(f"/alerts/{alert_id}/ack", headers=headers)
    assert ack_resp.status_code == 200
    body = ack_resp.json()
    assert body["status"] == "ack"
    assert "duplicate_count" in body


def test_ack_unknown_alert_404s(client):
    token = _login(client, "ack-viewer@example.com", "viewer")
    resp = client.post(
        "/alerts/does-not-exist/ack", headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 404
