"""Integration tests for the narration worker (Roadmap Sprint 4): a real
alert, real SHAP attribution, real perturbation — only the LLM is faked, so
EFM math runs against genuine model sensitivity, not a mock.
"""
import json
from pathlib import Path

import pandas as pd
import pytest

import train as train_module
from app.auth.security import hash_password
from app.db import SessionLocal
from app.models import Action, Approval, Narrative, Policy, ThreatTechnique, User
from app.services import detection, explain, ingestion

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
    # Without this, technique_severity() reads 0.0 for an unseeded technique,
    # which can drop the risk score into the "ambiguous" band and mask what
    # these tests actually mean to exercise (the policy.autonomy path).
    db = SessionLocal()
    try:
        techniques = json.loads(ATTACK_SUBSET_PATH.read_text(encoding="utf-8"))
        for t in techniques:
            exists = (
                db.query(ThreatTechnique)
                .filter(ThreatTechnique.technique_id == t["technique_id"])
                .first()
            )
            if not exists:
                db.add(ThreatTechnique(**t))
        db.commit()
    finally:
        db.close()
    yield


class _FakeLLMClient:
    provider_name = "fake"
    model_name = "fake-model-v1"

    def __init__(self, response: str):
        self._response = response

    def complete(self, system, user, schema=None) -> str:
        return self._response


def _dos_hulk_row(distinguisher: str = "") -> dict:
    """`distinguisher` overrides Source IP so calls from different test
    functions don't collide under alert deduplication (IDS.md §4) — each
    test here otherwise wants its own fresh alert, not a dedup bump of
    another test's. Note this returns only `feature_names`-filtered values
    (detection.predict's contract) plus, when given, the raw Source IP that
    ingestion._flow_meta reads ahead of any synthetic fallback."""
    df = pd.read_csv(FIXTURE_CSV, low_memory=False)
    df.columns = [c.strip() for c in df.columns]
    row = df[df["Label"] == "DoS Hulk"].iloc[0]
    feature_names = detection.get_feature_names()
    flow = {name: float(row[name]) for name in feature_names}
    if distinguisher:
        flow["Source IP"] = distinguisher
    return flow


def test_faithful_narrative_yields_high_ana_and_is_not_flagged():
    db = SessionLocal()
    try:
        flow_row = _dos_hulk_row(distinguisher="10.223.1.1")
        prediction = detection.predict(flow_row, model="xgboost")
        attribution = explain.attribute_shap(
            flow_row, prediction["predicted_class"], prediction["model_version_id"]
        )
        claimed = [f["feature"] for f in attribution["top_features"]]

        response = json.dumps(
            {
                "narrative": f"{prediction['predicted_class']} detected due to {', '.join(claimed)}.",
                "claimed_features": claimed,
                "claimed_techniques": ["T1498"],
            }
        )
        alert = ingestion.process_flow(
            db, flow_row, model="xgboost", llm_client=_FakeLLMClient(response)
        )
        assert alert is not None

        narrative = db.query(Narrative).filter(Narrative.alert_id == alert.id).first()
        assert narrative is not None
        assert narrative.efm_ana == 1.0
        assert narrative.flagged is False
        assert narrative.llm_provider == "fake"
    finally:
        db.close()


def test_deliberately_wrong_narrative_gets_low_efm_flagged_and_gates_the_action():
    db = SessionLocal()
    try:
        # DoS-Hulk already has policies from seed.py and other tests (e.g.
        # min_risk=0.1/0.6) — xpe picks the strictest one whose min_risk the
        # alert's risk_score still clears. Rather than deleting anything
        # (which would break seed.py's own idempotency contract for other
        # tests), use a high enough min_risk that this policy deterministically
        # wins for this real, high-confidence DoS-Hulk row without touching
        # what's already there.
        db.add(
            Policy(
                name="test-dos-hulk-suggest",
                match_class="DoS-Hulk",
                min_risk=0.75,
                action_type="rate_limit",
                autonomy="suggest",
                reversible=True,
                enabled=True,
            )
        )
        db.commit()

        flow_row = _dos_hulk_row(distinguisher="10.223.2.2")
        response = json.dumps(
            {
                "narrative": "Detected due to a totally made-up signal the model never saw.",
                "claimed_features": ["TotallyFakeFeatureNotInModel"],
                "claimed_techniques": ["T9999"],
            }
        )
        alert = ingestion.process_flow(
            db, flow_row, model="xgboost", llm_client=_FakeLLMClient(response)
        )
        assert alert is not None

        narrative = db.query(Narrative).filter(Narrative.alert_id == alert.id).first()
        assert narrative is not None
        assert narrative.efm_ana == 0.0
        assert narrative.efm < 0.6
        assert narrative.flagged is True

        action = (
            db.query(Action)
            .filter(Action.alert_id == alert.id)
            .order_by(Action.created_at.desc())
            .first()
        )
        assert action is not None
        assert action.action_type == "RATE_LIMIT"
        assert action.justification_json["faithfulness"]["flagged"] is True
        # BR-2: a flagged, real-effect action that was merely "suggested" is
        # upgraded to a genuine approval_required queue entry.
        assert action.status == "pending"
        assert action.justification_json["policy"]["autonomy"] == "approval_required"
        approval = db.query(Approval).filter(Approval.action_id == action.id).first()
        assert approval is not None
        assert approval.decision is None
    finally:
        db.close()


# --- API-level: GET /narratives/{alert_id}, feedback, E3 export ------------


def _login(client, email: str, role: str) -> str:
    db = SessionLocal()
    try:
        db.add(User(email=email, password_hash=hash_password("Password123!"), role=role))
        db.commit()
    finally:
        db.close()
    resp = client.post("/auth/login", json={"email": email, "password": "Password123!"})
    return resp.json()["access_token"]


def test_get_narrative_and_feedback_and_e3_endpoints(client):
    db = SessionLocal()
    try:
        flow_row = _dos_hulk_row(distinguisher="10.223.3.3")
        response = json.dumps(
            {
                "narrative": "Faithful narrative for the API test.",
                "claimed_features": [],
                "claimed_techniques": ["T1498"],
            }
        )
        alert = ingestion.process_flow(
            db, flow_row, model="xgboost", llm_client=_FakeLLMClient(response)
        )
        alert_id = alert.id
    finally:
        db.close()

    token = _login(client, "narrate-analyst@example.com", "analyst")
    headers = {"Authorization": f"Bearer {token}"}

    get_resp = client.get(f"/narratives/{alert_id}", headers=headers)
    assert get_resp.status_code == 200
    body = get_resp.json()
    assert body["audience"] == "analyst"
    narrative_id = body["id"]

    missing_resp = client.get(f"/narratives/{alert_id}", params={"audience": "exec"}, headers=headers)
    assert missing_resp.status_code == 404

    feedback_resp = client.post(
        f"/narratives/{narrative_id}/feedback", json={"feedback": "faithful"}, headers=headers
    )
    assert feedback_resp.status_code == 200

    bad_feedback_resp = client.post(
        f"/narratives/{narrative_id}/feedback", json={"feedback": "not-a-real-value"}, headers=headers
    )
    assert bad_feedback_resp.status_code == 400

    researcher_token = _login(client, "narrate-researcher@example.com", "researcher")
    e3_resp = client.get(
        "/experiments/metrics",
        params={"exp": "E3"},
        headers={"Authorization": f"Bearer {researcher_token}"},
    )
    assert e3_resp.status_code == 200
    e3_body = e3_resp.json()
    assert e3_body["count"] >= 1
    assert 0.0 <= e3_body["avg_efm"] <= 1.0

    # Phase 9 (frontend wiring): FRONTEND_UI.md S7 needs a real list endpoint.
    list_resp = client.get(
        "/narratives", params={"limit": 500}, headers={"Authorization": f"Bearer {researcher_token}"}
    )
    assert list_resp.status_code == 200
    list_body = list_resp.json()
    assert list_body["total"] >= 1
    assert narrative_id in {item["id"] for item in list_body["items"]}

    viewer_token = _login(client, "narrate-viewer@example.com", "viewer")
    viewer_list_resp = client.get("/narratives", headers={"Authorization": f"Bearer {viewer_token}"})
    assert viewer_list_resp.status_code == 403


def test_autonomous_action_auto_applies_once_narration_confirms_a_faithful_efm():
    """IPS.md §2 "else use policy.autonomy": xpe.create_action alone can't
    apply an "autonomous"-policy action — EFM isn't known yet at that point,
    so xpe._gate correctly holds it to "pending" (efm=None branch). Once this
    module's narration_worker.process_alert computes a real, non-flagged EFM
    (a genuinely faithful narrative against real SHAP top_features, real
    perturbation), xpe.reconcile_after_narration must release it to applied —
    that's what "autonomous" is supposed to mean."""
    db = SessionLocal()
    try:
        # min_risk=0.78 deterministically beats every other DoS-Hulk policy
        # already in the shared test DB by this point (seed.py's 0.6, and
        # this file's own 0.75 from the "wrong narrative" test above) while
        # still clearing a real DoS-Hulk flow's risk score (confidence~0.95,
        # severity 0.8 -> risk~0.79, "High" band — not ambiguous).
        db.add(
            Policy(
                name="test-dos-hulk-autonomous",
                match_class="DoS-Hulk",
                min_risk=0.78,
                action_type="rate_limit",
                autonomy="autonomous",
                reversible=True,
                enabled=True,
            )
        )
        db.commit()

        flow_row = _dos_hulk_row(distinguisher="10.223.4.4")
        prediction = detection.predict(flow_row, model="xgboost")
        attribution = explain.attribute_shap(
            flow_row, prediction["predicted_class"], prediction["model_version_id"]
        )
        claimed = [f["feature"] for f in attribution["top_features"]]
        response = json.dumps(
            {
                "narrative": f"{prediction['predicted_class']} detected due to {', '.join(claimed)}.",
                "claimed_features": claimed,
                "claimed_techniques": ["T1498"],
            }
        )

        alert = ingestion.process_flow(
            db, flow_row, model="xgboost", llm_client=_FakeLLMClient(response)
        )
        assert alert is not None

        action = (
            db.query(Action)
            .filter(Action.alert_id == alert.id)
            .order_by(Action.created_at.desc())
            .first()
        )
        assert action is not None
        assert action.justification_json["risk_band"] == "High"
        assert action.justification_json["policy"]["autonomy"] == "autonomous"
        assert action.status == "applied"
        assert action.justification_json["human"]["required"] is False
        assert action.justification_json["human"]["decided_by"] is None
        assert action.justification_json["faithfulness"]["flagged"] is False

        approval = db.query(Approval).filter(Approval.action_id == action.id).first()
        assert approval is not None
        assert approval.decision == "approve"
        assert approval.decided_by is None
    finally:
        db.close()


def test_gt5_autonomous_action_with_low_efm_stays_pending_never_auto_applies():
    """AI_GOLDEN_TESTS.md GT-5, literal scenario: an AUTONOMOUS-policy action
    whose narrative computes a low/flagged EFM (<0.6) must never reach
    "applied" — reconcile_after_narration's release-to-applied branch
    requires `not flagged`, so this exercises the one prior test
    (test_autonomous_action_auto_applies_once_narration_confirms_a_faithful_efm)
    didn't cover: the inverse, flagged=True input to that same function."""
    db = SessionLocal()
    try:
        # min_risk=0.79 deterministically beats every other DoS-Hulk policy
        # already in the shared test DB by this point (0.6/0.75/0.78 from
        # seed.py and the two tests above) for a real DoS-Hulk flow's risk
        # score (~0.79, "High" band — not ambiguous).
        db.add(
            Policy(
                name="test-dos-hulk-autonomous-low-efm",
                match_class="DoS-Hulk",
                min_risk=0.79,
                action_type="rate_limit",
                autonomy="autonomous",
                reversible=True,
                enabled=True,
            )
        )
        db.commit()

        flow_row = _dos_hulk_row(distinguisher="10.223.5.5")
        response = json.dumps(
            {
                "narrative": "Detected due to a totally made-up signal the model never saw.",
                "claimed_features": ["TotallyFakeFeatureNotInModel"],
                "claimed_techniques": ["T9999"],
            }
        )
        alert = ingestion.process_flow(
            db, flow_row, model="xgboost", llm_client=_FakeLLMClient(response)
        )
        assert alert is not None

        narrative = db.query(Narrative).filter(Narrative.alert_id == alert.id).first()
        assert narrative is not None
        assert narrative.efm < 0.6
        assert narrative.flagged is True

        action = (
            db.query(Action)
            .filter(Action.alert_id == alert.id)
            .order_by(Action.created_at.desc())
            .first()
        )
        assert action is not None
        assert action.justification_json["policy"]["autonomy"] == "autonomous"
        assert action.justification_json["risk_band"] == "High"
        # GT-5: never released to "applied" — stays exactly where _gate's
        # efm=None branch put it at create-time (human already required).
        assert action.status == "pending"
        assert action.justification_json["human"]["required"] is True

        approval = db.query(Approval).filter(Approval.action_id == action.id).first()
        assert approval is not None
        assert approval.decision is None  # never auto-approved
    finally:
        db.close()


def test_irreversible_autonomous_action_is_never_auto_applied_even_with_faithful_efm():
    """BR-4 regression: an irreversible action (TERMINATE_SESSION) under an
    AUTONOMOUS policy is held to approval at create-time. A faithful,
    non-flagged EFM must NOT release it to "applied" — reconcile_after_
    narration may only release actions held purely because EFM was unknown.
    (Found by the AIEI 2027 revision gating scenarios, scenario G10.)"""
    db = SessionLocal()
    others = []
    policy = None
    try:
        # Isolate this test from DoS-Hulk policies other tests left behind,
        # so select_policy deterministically picks the one under test.
        others = (
            db.query(Policy)
            .filter(Policy.match_class == "DoS-Hulk", Policy.enabled.is_(True))
            .all()
        )
        for p in others:
            p.enabled = False
        policy = Policy(
            name="test-dos-hulk-autonomous-irreversible",
            match_class="DoS-Hulk",
            min_risk=0.0,
            action_type="terminate_session",
            autonomy="autonomous",
            reversible=True,  # TERMINATE_SESSION is irreversible by action type regardless
            enabled=True,
        )
        db.add(policy)
        db.commit()

        flow_row = _dos_hulk_row(distinguisher="10.223.6.6")
        prediction = detection.predict(flow_row, model="xgboost")
        attribution = explain.attribute_shap(
            flow_row, prediction["predicted_class"], prediction["model_version_id"]
        )
        claimed = [f["feature"] for f in attribution["top_features"]]
        response = json.dumps(
            {
                "narrative": f"{prediction['predicted_class']} detected due to {', '.join(claimed)}.",
                "claimed_features": claimed,
                "claimed_techniques": ["T1498"],
            }
        )
        alert = ingestion.process_flow(
            db, flow_row, model="xgboost", llm_client=_FakeLLMClient(response)
        )
        assert alert is not None

        action = (
            db.query(Action)
            .filter(Action.alert_id == alert.id)
            .order_by(Action.created_at.desc())
            .first()
        )
        assert action is not None
        assert action.action_type == "TERMINATE_SESSION"
        assert action.justification_json["rollback"]["reversible"] is False
        assert action.justification_json["faithfulness"]["flagged"] is False
        assert action.status == "pending"
        assert action.justification_json["human"]["required"] is True

        approval = db.query(Approval).filter(Approval.action_id == action.id).first()
        assert approval is not None
        assert approval.decision is None
    finally:
        for p in others:
            p.enabled = True
        if policy is not None:
            policy.enabled = False
        db.commit()
        db.close()
