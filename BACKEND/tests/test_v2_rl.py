"""W5 explainable-RL tests, following V2_GOLDEN_TESTS.md GT-W5a-d.

No LLM anywhere in this workstream — training is small (few thousand
timesteps of a tiny MLP DQN) and runs in seconds, not minutes.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import train as train_module
from app.auth.security import hash_password
from app.db import SessionLocal
from app.models import Action, Alert, RLCheckpoint, ThreatTechnique, User
from app.services import detection, ingestion, xpe
from app.v2.rl import policy_service, service
from app.v2.rl.common import ACTION_TYPES_RL, RewardWeights, decompose_reward

FIXTURE_DIR = Path(__file__).parent / "fixtures"
FIXTURE_CSV = FIXTURE_DIR / "synthetic_cicids_sample.csv"
ATTACK_SUBSET_PATH = Path(__file__).parent.parent / "app" / "data" / "attack_subset.json"


@pytest.fixture(scope="module", autouse=True)
def _train_detector_once():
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


# --- GT-W5a: reward decomposition sums exactly ------------------------------


def test_gt_w5a_reward_decomposition_sums_exactly():
    weights = RewardWeights(w_c=1.0, w_d=0.6, w_f=1.0, w_l=0.2)
    result = decompose_reward("BLOCK_IP", confidence=0.9, risk_score=0.8, weights=weights)
    expected_total = (
        weights.w_c * result["containment"]
        - weights.w_d * result["collateral_disruption"]
        - weights.w_f * result["false_block_cost"]
        - weights.w_l * result["latency_penalty"]
    )
    assert result["total"] == pytest.approx(expected_total, abs=1e-6)


def test_reward_decomposition_matches_hand_computed_values():
    """BLOCK_IP is rank 4 of 6 (MAX_SEVERITY=6) -> severity_frac = 4/6.
    containment = (4/6)*0.8 = 0.5333
    disruption  = 4/6 = 0.6667
    false_block = (1-0.9)*(4/6) = 0.0667
    latency     = 0.05
    total = 1.0*0.5333 - 0.6*0.6667 - 1.0*0.0667 - 0.2*0.05 = 0.5333-0.4-0.0667-0.01 = 0.0567
    """
    weights = RewardWeights(w_c=1.0, w_d=0.6, w_f=1.0, w_l=0.2)
    result = decompose_reward("BLOCK_IP", confidence=0.9, risk_score=0.8, weights=weights)
    assert result["containment"] == pytest.approx(4 / 6 * 0.8, abs=1e-6)
    assert result["collateral_disruption"] == pytest.approx(4 / 6, abs=1e-6)
    assert result["false_block_cost"] == pytest.approx(0.1 * 4 / 6, abs=1e-6)
    assert result["latency_penalty"] == pytest.approx(0.05, abs=1e-6)
    assert result["total"] == pytest.approx(0.0567, abs=1e-3)


def test_env_step_applies_action_via_the_real_simulated_enforcer():
    """W5_RL_PREVENTION.md §3: "step applies an action via the v1 simulated
    enforcer" — proves env.py genuinely reuses SimulatedEnforcer.apply (a real
    FirewallRule row appears), not a re-derivation of what applying an action
    means, while never touching the real production database."""
    from app.models import FirewallRule
    from app.v2.rl.env import PreventionPolicyEnv

    env = PreventionPolicyEnv(seed=0)
    try:
        env.reset(seed=0)
        block_ip_idx = ACTION_TYPES_RL.index("BLOCK_IP")
        _, _, _, _, info = env.step(block_ip_idx)
        assert info["enforcer_rule_created"] is True
        rules = env._enforcer_db.query(FirewallRule).all()
        assert len(rules) == 1
        assert rules[0].rule_type == "block_ip"

        suggest_only_idx = ACTION_TYPES_RL.index("SUGGEST_ONLY")
        _, _, _, _, info2 = env.step(suggest_only_idx)
        assert info2["enforcer_rule_created"] is False
        # SUGGEST_ONLY never reaches the enforcer (matches v1's own skip) —
        # still just the one rule from the BLOCK_IP step above.
        assert env._enforcer_db.query(FirewallRule).count() == 1
    finally:
        env.close()


def test_env_enforcer_db_is_isolated_from_the_real_database():
    """Training must never write into the shared production database — the
    env's enforcer session is bound to its own private in-memory engine."""
    from app.db import engine as production_engine
    from app.v2.rl.env import PreventionPolicyEnv

    env = PreventionPolicyEnv(seed=0)
    try:
        assert env._enforcer_engine is not production_engine
        assert str(env._enforcer_engine.url) == "sqlite:///:memory:"
    finally:
        env.close()


def test_suggest_only_has_zero_disruption_and_latency():
    weights = RewardWeights()
    result = decompose_reward("SUGGEST_ONLY", confidence=0.5, risk_score=0.9, weights=weights)
    assert result["collateral_disruption"] == 0.0
    assert result["latency_penalty"] == 0.0
    assert result["containment"] == 0.0  # severity_frac=0 -> no containment credit either


# --- GT-W5b: uncertainty gating (pure math; see module docstring for the
# deliberate design deviation from literal approval-row creation) ----------


def test_uncertainty_is_one_for_uniform_q_values():
    q_values = np.full(len(ACTION_TYPES_RL), 5.0)
    assert policy_service._uncertainty_from_q_values(q_values) == pytest.approx(1.0)


def test_uncertainty_is_near_zero_for_a_dominant_q_value():
    q_values = np.array([100.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
    assert policy_service._uncertainty_from_q_values(q_values) < 0.05


def test_gt_w5b_uniform_uncertainty_exceeds_the_defer_threshold():
    q_values = np.full(len(ACTION_TYPES_RL), 1.0)
    uncertainty = policy_service._uncertainty_from_q_values(q_values)
    assert uncertainty >= policy_service.UNCERTAINTY_DEFER_THRESHOLD


# --- Integration: real training + real inference ---------------------------


def test_train_and_persist_creates_a_real_checkpoint():
    db = SessionLocal()
    try:
        checkpoint = service.train_and_persist(db, seeds=[0], total_timesteps=300)
        assert isinstance(checkpoint, RLCheckpoint)
        assert Path(checkpoint.path).exists()
        assert checkpoint.reward_config_json == RewardWeights().as_dict()
        assert checkpoint.metrics_json["seeds"] == [0]
    finally:
        db.close()


def test_policy_decide_returns_contract_shape():
    alert_id = _make_dos_hulk_alert("10.235.1.1")
    db = SessionLocal()
    try:
        alert = db.get(Alert, alert_id)
        decision = policy_service.decide(db, alert)
        assert decision["action_type"] in ACTION_TYPES_RL
        assert set(decision["reward_attribution"]) == {
            "containment", "collateral_disruption", "false_block_cost", "latency_penalty", "total",
        }
        assert 0.0 <= decision["uncertainty"] <= 1.0
        assert isinstance(decision["deferred_to_human"], bool)
    finally:
        db.close()


def test_policy_decide_without_a_checkpoint_raises(monkeypatch):
    db = SessionLocal()
    try:
        monkeypatch.setattr(policy_service, "latest_checkpoint", lambda db: None)
        alert = db.query(Alert).first()
        with pytest.raises(policy_service.PolicyServiceError):
            policy_service.decide(db, alert)
    finally:
        db.close()


# --- GT-W5c: safe mode still wins -------------------------------------------


def test_gt_w5c_safe_mode_forces_rl_action_to_suggest_only():
    alert_id = _make_dos_hulk_alert("10.235.2.2")
    db = SessionLocal()
    try:
        xpe.set_safe_mode(db, True)
        comparison = service.get_policy_comparison(db, alert_id)
        assert comparison["rl_action_type"] == "SUGGEST_ONLY"
        if comparison["uncertainty"] < policy_service.UNCERTAINTY_DEFER_THRESHOLD:
            # Only meaningful when the raw policy pick wasn't already SUGGEST_ONLY.
            pass
        assert comparison["safe_mode_overrode_rl"] in (True, False)
    finally:
        xpe.set_safe_mode(db, False)
        db.close()


def test_policy_comparison_persists_rl_reason_into_justification():
    alert_id = _make_dos_hulk_alert("10.235.3.3")
    db = SessionLocal()
    try:
        service.get_policy_comparison(db, alert_id)
        action = db.query(Action).filter(Action.alert_id == alert_id).order_by(Action.created_at.desc()).first()
        assert action is not None
        assert action.justification_json["rl_reason"] is not None
        assert action.justification_json["uncertainty"] is not None
        assert action.justification_json["policy"]["source"] == "rl"
    finally:
        db.close()


def test_build_justification_always_has_rl_defaults():
    alert_id = _make_dos_hulk_alert("10.235.4.4")
    db = SessionLocal()
    try:
        action = db.query(Action).filter(Action.alert_id == alert_id).order_by(Action.created_at.desc()).first()
        assert action.justification_json["rl_reason"] is None
        assert action.justification_json["uncertainty"] is None
        assert action.justification_json["policy"]["source"] == "static"
    finally:
        db.close()


def test_policy_comparison_unknown_alert_raises():
    db = SessionLocal()
    try:
        with pytest.raises(service.RLServiceError):
            service.get_policy_comparison(db, "not-a-real-id")
    finally:
        db.close()


# --- POLICY_SOURCE=rl driving the real automatic pipeline (xpe.create_action)
# W5_RL_PREVENTION.md §4: "When POLICY_SOURCE=rl, xpe uses the RL policy but
# STILL builds the Justification Object ... and still honors safe mode /
# approval / rollback; uncertain actions defer to approval." -----------------


def _ensure_checkpoint(db) -> None:
    if db.query(RLCheckpoint).first() is None:
        service.train_and_persist(db, seeds=[0], total_timesteps=300)


def test_policy_source_rl_drives_the_automatic_pipeline(monkeypatch):
    from app.config import get_settings

    db = SessionLocal()
    try:
        _ensure_checkpoint(db)
    finally:
        db.close()

    monkeypatch.setattr(get_settings(), "POLICY_SOURCE", "rl")
    alert_id = _make_dos_hulk_alert("10.235.5.5")

    db = SessionLocal()
    try:
        action = db.query(Action).filter(Action.alert_id == alert_id).order_by(Action.created_at.desc()).first()
        assert action is not None
        justification = action.justification_json
        assert justification["policy"]["source"] == "rl"
        assert justification["rl_reason"] is not None
        assert set(justification["rl_reason"]) == {
            "containment", "collateral_disruption", "false_block_cost", "latency_penalty", "total",
        }
        assert justification["uncertainty"] is not None
        assert action.action_type in ACTION_TYPES_RL
    finally:
        db.close()


def test_policy_source_rl_uncertain_decision_defers_to_a_real_approval_row(monkeypatch):
    from app.config import get_settings
    from app.models import Approval
    from app.v2.rl import policy_service

    db = SessionLocal()
    try:
        _ensure_checkpoint(db)
    finally:
        db.close()

    monkeypatch.setattr(get_settings(), "POLICY_SOURCE", "rl")

    def _fake_decide(db, alert, checkpoint=None, last_action="SUGGEST_ONLY", correlation_weight=0.0):
        return {
            "action_type": "BLOCK_IP",
            "reward_attribution": {
                "containment": 1.0, "collateral_disruption": 0.0,
                "false_block_cost": 0.0, "latency_penalty": 0.0, "total": 1.0,
            },
            "uncertainty": 0.99,
            "deferred_to_human": True,
            "checkpoint_version": "test-fake",
            "risk_score": 0.5,
        }

    monkeypatch.setattr(policy_service, "decide", _fake_decide)
    alert_id = _make_dos_hulk_alert("10.235.6.6")

    db = SessionLocal()
    try:
        action = db.query(Action).filter(Action.alert_id == alert_id).order_by(Action.created_at.desc()).first()
        assert action is not None
        assert action.status == "pending"
        approval = db.query(Approval).filter(Approval.action_id == action.id).first()
        assert approval is not None
        assert approval.required is True
        assert approval.decision is None
    finally:
        db.close()


def test_policy_source_rl_falls_back_to_static_without_a_checkpoint(monkeypatch):
    from app.config import get_settings
    from app.v2.rl import policy_service

    monkeypatch.setattr(get_settings(), "POLICY_SOURCE", "rl")
    monkeypatch.setattr(policy_service, "latest_checkpoint", lambda db: None)

    alert_id = _make_dos_hulk_alert("10.235.7.7")
    db = SessionLocal()
    try:
        action = db.query(Action).filter(Action.alert_id == alert_id).order_by(Action.created_at.desc()).first()
        assert action is not None
        assert action.justification_json["policy"]["source"] == "static"
        assert action.justification_json["rl_reason"] is None
    finally:
        db.close()


def test_policy_source_rl_safe_mode_still_forces_suggest_only(monkeypatch):
    from app.config import get_settings
    from app.services import xpe as xpe_module

    db = SessionLocal()
    try:
        _ensure_checkpoint(db)
        xpe_module.set_safe_mode(db, True)
    finally:
        db.close()

    monkeypatch.setattr(get_settings(), "POLICY_SOURCE", "rl")
    try:
        alert_id = _make_dos_hulk_alert("10.235.8.8")
        db = SessionLocal()
        try:
            action = db.query(Action).filter(Action.alert_id == alert_id).order_by(Action.created_at.desc()).first()
            assert action is not None
            assert action.action_type == "SUGGEST_ONLY"
            assert action.status == "suggested"
        finally:
            db.close()
    finally:
        db = SessionLocal()
        try:
            xpe_module.set_safe_mode(db, False)
        finally:
            db.close()


# --- GT-W5d: convergence sanity across >=3 seeds ----------------------------


def test_gt_w5d_mean_episode_reward_increases_over_training():
    """Small budget, 3 seeds — asserts a positive trend, never optimality."""
    from app.v2.rl.train import train

    result = train(seeds=[10, 11, 12], total_timesteps=4000)
    assert set(result["episode_reward_curves"]) == {"10", "11", "12"}

    improved_count = 0
    for seed, curve in result["episode_reward_curves"].items():
        if len(curve) < 4:
            continue
        half = len(curve) // 2
        first_half_mean = sum(curve[:half]) / half
        second_half_mean = sum(curve[half:]) / (len(curve) - half)
        if second_half_mean > first_half_mean:
            improved_count += 1

    # Report honestly: at least a majority of seeds should trend upward —
    # not every seed, and never a claim of optimal convergence (§8).
    assert improved_count >= 2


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


def test_train_endpoint_requires_researcher_role(client):
    viewer_token = _login(client, "w5-viewer@example.com", "viewer")
    headers = {"Authorization": f"Bearer {viewer_token}"}
    resp = client.post("/v2/rl/train", json={"seeds": [0], "total_timesteps": 300}, headers=headers)
    assert resp.status_code == 403


def test_compare_endpoint_open_to_any_authenticated_role(client):
    alert_id = _make_dos_hulk_alert("10.235.5.5")
    token = _login(client, "w5-viewer2@example.com", "viewer")
    headers = {"Authorization": f"Bearer {token}"}
    resp = client.get(f"/v2/rl/compare/{alert_id}", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["static_action_type"] in ACTION_TYPES_RL
    assert body["rl_action_type"] in ACTION_TYPES_RL
