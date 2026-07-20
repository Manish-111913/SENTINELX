"""Full pipeline integration test (SYSTEM_ARCHITECTURE.md §3, BACKEND.md §5):
replay a small attack file end-to-end and confirm alert -> justified action ->
narrative + EFM -> correlated incident -> latency stats, all visible via the
real HTTP API — plus a live WS /stream connection actually receiving events.
"""
from __future__ import annotations

import json
import re
import threading
from pathlib import Path

import pandas as pd
import pytest

import train as train_module
from app.auth.security import hash_password
from app.db import SessionLocal
from app.models import User
from app.services import detection

FIXTURE_DIR = Path(__file__).parent / "fixtures"
FIXTURE_CSV = FIXTURE_DIR / "synthetic_cicids_sample.csv"


@pytest.fixture(scope="module")
def replay_csv(tmp_path_factory) -> Path:
    """A copy of the fixture with every Source IP remapped to a range
    ("10.250.x.x") no other test file uses. This test's whole point is that a
    *fresh* replay produces real WS events end-to-end; without this, IDS.md
    §4 deduplication correctly (but inconveniently, for this specific test)
    collapses every flow into alerts other test files already raised earlier
    in the same shared session DB, and no new_alert/narrative_ready events
    fire at all."""
    df = pd.read_csv(FIXTURE_CSV, low_memory=False)
    df.columns = [str(c).strip() for c in df.columns]
    df["Source IP"] = [f"10.250.{i // 256}.{i % 256}" for i in range(len(df))]
    out_path = tmp_path_factory.mktemp("replay") / "pipeline_integration_sample.csv"
    df.to_csv(out_path, index=False)
    return out_path

_TOP_FEATURES_RE = re.compile(r"top_features=(\[.*?\]); attck=")


class _FaithfulFakeLLMClient:
    """Deterministic stand-in for a real LLM: echoes back exactly the
    top_features it was shown, so the resulting narrative is faithful (high
    ANA, not a fallback) without depending on real Ollama in this test."""

    provider_name = "fake"
    model_name = "fake-faithful-v1"

    def complete(self, system: str, user: str, schema: dict | None = None) -> str:
        match = _TOP_FEATURES_RE.search(user)
        top_features = json.loads(match.group(1)) if match else []
        claimed = [f["feature"] for f in top_features]
        return json.dumps(
            {
                "narrative": f"Detected due to {', '.join(claimed) or 'the provided evidence'}.",
                "claimed_features": claimed,
                "claimed_techniques": [],
            }
        )


@pytest.fixture(scope="module", autouse=True)
def _train_once():
    train_module.main(FIXTURE_DIR)
    detection._registry.reset()
    yield


@pytest.fixture(scope="module", autouse=True)
def _faithful_llm():
    mp = pytest.MonkeyPatch()
    mp.setattr("app.services.narrate.get_llm_client", lambda: _FaithfulFakeLLMClient())
    yield
    mp.undo()


def _login(client, email: str, role: str) -> str:
    db = SessionLocal()
    try:
        db.add(User(email=email, password_hash=hash_password("Password123!"), role=role))
        db.commit()
    finally:
        db.close()
    resp = client.post("/auth/login", json={"email": email, "password": "Password123!"})
    return resp.json()["access_token"]


def _try_receive_json(websocket, timeout: float = 10.0) -> dict | None:
    """Starlette's TestClient WS receive() blocks on a plain queue.get() with
    no timeout — a genuinely broken broadcast would hang the whole suite.
    Run it in a daemon thread with a bounded join instead."""
    result: dict = {}

    def _recv() -> None:
        try:
            result["value"] = websocket.receive_json()
        except Exception as exc:  # noqa: BLE001
            result["error"] = exc

    thread = threading.Thread(target=_recv, daemon=True)
    thread.start()
    thread.join(timeout=timeout)
    if thread.is_alive():
        return None
    return result.get("value")


def test_full_pipeline_end_to_end_via_api_and_ws(client, replay_csv):
    token = _login(client, "pipeline-admin@example.com", "admin")
    headers = {"Authorization": f"Bearer {token}"}

    known_event_types = {
        "new_alert",
        "new_pending_action",
        "action_applied",
        "action_rolled_back",
        "narrative_ready",
    }
    received_types: set[str] = set()

    with client.websocket_connect(f"/stream?token={token}") as websocket:
        resp = client.post(
            "/experiments/replay",
            json={"csv_path": str(replay_csv), "model": "xgboost"},
            headers=headers,
        )
        assert resp.status_code == 200
        summary = resp.json()
        assert summary["alerts_raised"] > 0

        # Drain a bounded number of WS messages rather than looping forever.
        for _ in range(30):
            message = _try_receive_json(websocket, timeout=5.0)
            if message is None:
                break
            received_types.add(message.get("type"))
            if {"new_alert", "narrative_ready"}.issubset(received_types):
                break

    assert received_types, "no WS events received from /stream during replay"
    assert received_types.issubset(known_event_types)
    assert "new_alert" in received_types

    # --- everything visible via the REST API -------------------------------

    alerts_resp = client.get("/alerts", params={"limit": 5}, headers=headers)
    assert alerts_resp.status_code == 200
    alerts = alerts_resp.json()["items"]
    assert alerts
    alert = alerts[0]

    action_resp = client.get("/actions", params={"limit": 50}, headers=headers)
    actions = [a for a in action_resp.json()["items"] if a["alert_id"] == alert["id"]]
    assert actions, "no action found for the alert"
    action = actions[0]
    from app.services import xpe

    assert xpe.is_valid_justification(action["justification_json"])

    narrative_resp = client.get(f"/narratives/{alert['id']}", headers=headers)
    assert narrative_resp.status_code == 200
    narrative = narrative_resp.json()
    assert narrative["text"]
    assert narrative["efm"] is not None

    incidents_resp = client.get("/incidents", headers=headers)
    assert incidents_resp.status_code == 200
    incidents = incidents_resp.json()
    assert incidents
    incident_ids = {i["id"] for i in incidents}
    assert action["incident_id"] in incident_ids

    incident_detail_resp = client.get(f"/incidents/{action['incident_id']}", headers=headers)
    assert incident_detail_resp.status_code == 200
    member_alert_ids = {a["id"] for a in incident_detail_resp.json()["alerts"]}
    assert alert["id"] in member_alert_ids

    researcher_token = _login(client, "pipeline-researcher@example.com", "researcher")
    e6_resp = client.get(
        "/experiments/metrics",
        params={"exp": "E6"},
        headers={"Authorization": f"Bearer {researcher_token}"},
    )
    assert e6_resp.status_code == 200
    e6_stages = e6_resp.json()["stages"]
    for stage in ("detect", "explain", "correlate", "risk_xpe", "narrate_efm"):
        assert stage in e6_stages
        assert e6_stages[stage]["count"] >= 1
        assert e6_stages[stage]["avg_ms"] >= 0
