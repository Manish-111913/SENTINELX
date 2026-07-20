from pathlib import Path

import pytest

import train as train_module
from app.auth.security import hash_password
from app.db import SessionLocal
from app.models import User
from app.services import detection

FIXTURE_DIR = Path(__file__).parent / "fixtures"
FIXTURE_CSV = FIXTURE_DIR / "synthetic_cicids_sample.csv"


@pytest.fixture(scope="module", autouse=True)
def _train_once():
    train_module.main(FIXTURE_DIR)
    detection._registry.reset()
    yield


@pytest.fixture(scope="module", autouse=True)
def _fast_llm():
    # /experiments/replay goes through the real pipeline, which now narrates
    # every alert. This module isn't about narration, so swap in an
    # instant-fail stub instead of paying for real (slow, sandbox-only)
    # network round-trips per alert. pytest's function-scoped `monkeypatch`
    # fixture can't be used at module scope, hence MonkeyPatch() directly.
    from tests.conftest import NullLLMClient

    mp = pytest.MonkeyPatch()
    mp.setattr("app.services.narrate.get_llm_client", lambda: NullLLMClient())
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


def test_replay_raises_alerts_and_metrics_exportable(client):
    token = _login(client, "exp-admin@example.com", "admin")
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.post(
        "/experiments/replay",
        json={"csv_path": str(FIXTURE_CSV), "model": "xgboost"},
        headers=headers,
    )
    assert resp.status_code == 200
    summary = resp.json()
    assert summary["flows_processed"] == 120
    assert summary["alerts_raised"] > 0

    alerts_resp = client.get("/alerts", headers=headers)
    assert alerts_resp.status_code == 200
    # /alerts total is a session-cumulative row count (includes other tests'
    # alerts too), so it dominates this one call's alerts_raised regardless
    # of IDS.md §4 deduplication (which only ever makes a call's own row
    # contribution <= its alerts_raised, never more).
    assert alerts_resp.json()["total"] >= summary["alerts_raised"]

    metrics_resp = client.get("/experiments/metrics", params={"exp": "E1"}, headers=headers)
    assert metrics_resp.status_code == 200
    metrics = metrics_resp.json()
    assert "xgboost" in metrics and "mlp" in metrics
    assert "confusion_matrix" in metrics["xgboost"]
    assert "per_class" in metrics["xgboost"]


def test_replay_rejects_non_csv_path(client):
    token = _login(client, "exp-admin2@example.com", "admin")
    resp = client.post(
        "/experiments/replay",
        json={"csv_path": str(FIXTURE_DIR / "does_not_exist.csv")},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 400


def test_replay_requires_researcher_or_admin_role(client):
    token = _login(client, "exp-viewer@example.com", "viewer")
    resp = client.post(
        "/experiments/replay",
        json={"csv_path": str(FIXTURE_CSV)},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403


def test_metrics_unknown_experiment_404(client):
    token = _login(client, "exp-admin3@example.com", "admin")
    resp = client.get(
        "/experiments/metrics",
        params={"exp": "E9"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 404


def test_metrics_csv_export_for_e1_e2_e3_e4(client):
    # SRS AC-5: "Researcher can export E1-E4 metrics as CSV." Relies on
    # test_replay_raises_alerts_and_metrics_exportable (earlier in this same
    # module) having already populated real alerts/attributions/actions/
    # narratives via a real replay.
    token = _login(client, "exp-admin4@example.com", "admin")
    headers = {"Authorization": f"Bearer {token}"}

    for exp in ("E1", "E2", "E3", "E4"):
        resp = client.get(
            "/experiments/metrics", params={"exp": exp, "format": "csv"}, headers=headers
        )
        assert resp.status_code == 200, f"{exp} CSV export failed: {resp.text}"
        assert resp.headers["content-type"].startswith("text/csv")
        assert f"{exp}_metrics.csv" in resp.headers["content-disposition"]
        lines = resp.text.strip().splitlines()
        assert len(lines) >= 2, f"{exp} CSV export has no data rows"  # header + >=1 row
