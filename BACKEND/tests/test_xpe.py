from datetime import datetime, timedelta, timezone

import pytest

from app.auth.security import hash_password
from app.db import SessionLocal
from app.models import (
    Alert,
    Approval,
    Attribution,
    AuditLog,
    Flow,
    FirewallRule,
    ModelVersion,
    Policy,
    Rollback,
    ThreatTechnique,
    User,
)
from app.services import xpe


def _get_or_create_model_version(db) -> str:
    mv = db.query(ModelVersion).filter(ModelVersion.kind == "xgboost").first()
    if mv is None:
        mv = ModelVersion(name="xgboost_test", kind="xgboost", path="test", metrics_json=None)
        db.add(mv)
        db.commit()
        db.refresh(mv)
    return mv.id


def _get_or_create_technique(db, technique_id: str, severity: float) -> None:
    if db.query(ThreatTechnique).filter(ThreatTechnique.technique_id == technique_id).first():
        return
    db.add(
        ThreatTechnique(
            technique_id=technique_id,
            name=f"Test {technique_id}",
            tactic="Impact",
            severity=severity,
            description="test",
            mitigation="test",
        )
    )
    db.commit()


def make_alert(
    db, predicted_class: str, confidence: float, technique_id: str, severity: float, src_ip: str = "10.0.0.9"
) -> Alert:
    model_version_id = _get_or_create_model_version(db)
    _get_or_create_technique(db, technique_id, severity)

    flow = Flow(
        src_ip=src_ip,
        dst_ip="192.168.1.1",
        src_port=1234,
        dst_port=80,
        protocol="TCP",
        features_json={"Flow Bytes/s": 1000.0},
        source="test",
    )
    db.add(flow)
    db.flush()

    alert = Alert(
        flow_id=flow.id,
        predicted_class=predicted_class,
        confidence=confidence,
        model_version_id=model_version_id,
        threshold=0.5,
        status="new",
        severity=severity,
    )
    db.add(alert)
    db.flush()

    db.add(
        Attribution(
            alert_id=alert.id,
            method="shap",
            top_features_json=[{"feature": "Flow Bytes/s", "value": 1000.0, "contribution": 0.5}],
            base_value=0.1,
        )
    )
    db.commit()
    db.refresh(alert)
    return alert


def make_policy(db, match_class, min_risk, action_type, autonomy, reversible=True, enabled=True) -> Policy:
    policy = Policy(
        name=f"test-{match_class}-{action_type}-{autonomy}",
        match_class=match_class,
        min_risk=min_risk,
        action_type=action_type,
        autonomy=autonomy,
        reversible=reversible,
        enabled=enabled,
    )
    db.add(policy)
    db.commit()
    db.refresh(policy)
    return policy


# --- service-level: risk score, justification, gating, full lifecycle ------


def test_high_risk_alert_produces_justified_action_then_approve_then_rollback():
    # DoS-GoldenEye is never used by seed.py's DEFAULT_POLICIES, so this test's
    # policy is guaranteed to be the only match regardless of what else exists
    # in the shared test DB.
    db = SessionLocal()
    try:
        make_policy(db, "DoS-GoldenEye", min_risk=0.6, action_type="block_ip", autonomy="approval_required")
        alert = make_alert(db, "DoS-GoldenEye", confidence=0.95, technique_id="T1498", severity=0.8)
        src_ip = db.get(Flow, alert.flow_id).src_ip

        action = xpe.create_action(db, alert)

        assert xpe.is_valid_justification(action.justification_json)
        assert action.justification_json["risk_band"] in ("High", "Critical")
        assert action.justification_json["action_type"] == "BLOCK_IP"
        assert action.justification_json["target"] == src_ip
        assert action.status == "pending"
        assert action.justification_json["human"]["required"] is True
        assert action.justification_json["narrative"] is None
        assert action.justification_json["faithfulness"] == {"efm": None, "flagged": False}
        assert action.justification_json["rollback"]["reversible"] is True
        assert action.justification_json["rollback"]["restore_action"] == "UNBLOCK_IP"
        # T1498 may already exist in the shared test DB (e.g. seeded by test_seed.py)
        # with its real name — only the technique_id prefix is ours to assert on.
        assert action.justification_json["evidence"]["attack_technique"].startswith("T1498 ")
        assert action.justification_json["evidence"]["top_features"]

        approved = xpe.approve(db, action, decided_by="tester")
        assert approved.status == "applied"
        rule = db.query(FirewallRule).filter(FirewallRule.created_by_action == action.id).first()
        assert rule is not None
        assert rule.active is True
        assert rule.rule_type == "block_ip"
        assert rule.target == src_ip

        rolled_back = xpe.rollback(db, approved, executed_by="tester")
        assert rolled_back.status == "rolled_back"
        db.refresh(rule)
        assert rule.active is False
        assert rule.removed_at is not None
    finally:
        db.close()


def test_irreversible_action_forces_approval_and_blocks_rollback():
    # FTP-Patator is never used by seed.py's DEFAULT_POLICIES, so this test's
    # policy is guaranteed to be the only match — no ordering ambiguity with
    # policies other tests (or seed.run()) leave behind in the shared test DB.
    db = SessionLocal()
    try:
        make_policy(db, "FTP-Patator", min_risk=0.1, action_type="terminate_session", autonomy="autonomous")
        alert = make_alert(db, "FTP-Patator", confidence=0.9, technique_id="T1110", severity=0.7)

        action = xpe.create_action(db, alert)

        assert action.action_type == "TERMINATE_SESSION"
        assert action.status in ("pending", "suggested")
        assert action.justification_json["human"]["required"] is True
        assert action.justification_json["rollback"]["reversible"] is False
        assert action.justification_json["rollback"]["restore_action"] is None

        approved = xpe.approve(db, action, decided_by="tester")
        assert approved.status == "applied"

        with pytest.raises(ValueError):
            xpe.rollback(db, approved, executed_by="tester")
    finally:
        db.close()


def test_autonomous_policy_without_efm_still_requires_approval():
    db = SessionLocal()
    try:
        make_policy(db, "DoS-slowloris", min_risk=0.1, action_type="rate_limit", autonomy="autonomous")
        alert = make_alert(db, "DoS-slowloris", confidence=0.95, technique_id="T1498", severity=0.8)

        action = xpe.create_action(db, alert)

        assert action.justification_json["risk_band"] not in ("Medium",)  # isolate from the ambiguous-band gate
        assert action.status == "pending"
        assert action.justification_json["human"]["required"] is True
        assert action.justification_json["policy"]["autonomy"] == "autonomous"
    finally:
        db.close()


def test_ambiguous_risk_band_forces_approval_even_if_autonomous():
    db = SessionLocal()
    try:
        make_policy(db, "PortScan", min_risk=0.1, action_type="block_ip", autonomy="autonomous")
        alert = make_alert(db, "PortScan", confidence=0.6, technique_id="T1046", severity=0.5)

        action = xpe.create_action(db, alert)

        assert action.justification_json["risk_band"] == "Medium"
        assert action.status == "pending"
    finally:
        db.close()


def test_safe_mode_converts_actions_to_suggested():
    db = SessionLocal()
    try:
        xpe.set_safe_mode(db, True)
        make_policy(db, "SSH-Patator", min_risk=0.1, action_type="lock_account", autonomy="autonomous")
        alert = make_alert(db, "SSH-Patator", confidence=0.9, technique_id="T1110", severity=0.7)

        action = xpe.create_action(db, alert)

        # IPS.md §8: safe mode forces the action_type itself to SUGGEST_ONLY,
        # not just the approval gate — the matched policy's lock_account is
        # overridden entirely.
        assert action.action_type == "SUGGEST_ONLY"
        assert action.status == "suggested"
        assert action.justification_json["human"]["required"] is True
        assert action.justification_json["rollback"]["restore_action"] is None
    finally:
        xpe.set_safe_mode(db, False)
        db.close()


def test_safe_mode_retroactively_converts_existing_pending_actions():
    # SRS AC-4: "Safe mode converts all pending autonomous actions to
    # suggestions" — not just ones created after the toggle. Create a real,
    # approval_required action FIRST (safe mode off), then flip safe mode on
    # and confirm that pre-existing action gets converted too.
    # T1110's severity is already 0.7 in the shared test DB (first test to
    # seed it wins — make_alert's severity arg is a no-op once that row
    # exists) -> risk = 0.5*0.95 + 0.4*0.7 = 0.755 (High band).
    db = SessionLocal()
    try:
        xpe.set_safe_mode(db, False)
        make_policy(db, "FTP-Patator", min_risk=0.5, action_type="block_ip", autonomy="approval_required")
        alert = make_alert(db, "FTP-Patator", confidence=0.95, technique_id="T1110", severity=0.7)
        action = xpe.create_action(db, alert)
        assert action.status == "pending"
        assert action.action_type == "BLOCK_IP"

        xpe.set_safe_mode(db, True)
        db.refresh(action)

        assert action.status == "suggested"
        assert action.action_type == "SUGGEST_ONLY"
        assert action.justification_json["action_type"] == "SUGGEST_ONLY"
        assert action.justification_json["policy"]["autonomy"] == "suggest"
        assert action.justification_json["rollback"]["restore_action"] is None
    finally:
        xpe.set_safe_mode(db, False)
        db.close()


def test_safe_mode_does_not_touch_applied_or_suggested_actions():
    # T1498's severity is already 0.8 -> risk = 0.5*0.95 + 0.4*0.8 = 0.795
    # (High band). min_risk=0.65 beats the highest pre-existing DoS-slowloris
    # policy elsewhere in this shared test DB (0.6).
    db = SessionLocal()
    try:
        xpe.set_safe_mode(db, False)
        make_policy(db, "DoS-slowloris", min_risk=0.65, action_type="rate_limit", autonomy="approval_required")
        alert = make_alert(db, "DoS-slowloris", confidence=0.95, technique_id="T1498", severity=0.8)
        action = xpe.create_action(db, alert)
        applied = xpe.approve(db, action, decided_by="tester")
        assert applied.status == "applied"
        original_action_type = applied.action_type

        xpe.set_safe_mode(db, True)
        db.refresh(applied)

        # Already-applied actions are terminal — safe mode can't retroactively
        # un-apply an effect that already happened.
        assert applied.status == "applied"
        assert applied.action_type == original_action_type
    finally:
        xpe.set_safe_mode(db, False)
        db.close()


def test_no_matching_policy_falls_back_to_suggest_only():
    db = SessionLocal()
    try:
        # Explicitly clear any policy for this class rather than relying on no
        # other test having claimed it — the shared test DB makes that fragile.
        db.query(Policy).filter(Policy.match_class == "DoS-GoldenEye").delete()
        db.commit()
        alert = make_alert(db, "DoS-GoldenEye", confidence=0.9, technique_id="T1498", severity=0.8)
        action = xpe.create_action(db, alert)

        assert action.action_type == "SUGGEST_ONLY"
        assert action.status == "suggested"
        assert action.justification_json["rollback"]["restore_action"] is None
    finally:
        db.close()


def test_pending_action_queues_an_approval_row_immediately():
    # IPS.md §6: "approval_required actions create an approvals row
    # (required=true, decided_by=null)" — queued as soon as the action becomes
    # pending, before any human has acted, not only at decision time.
    db = SessionLocal()
    try:
        make_policy(db, "DoS-slowloris", min_risk=0.6, action_type="rate_limit", autonomy="approval_required")
        alert = make_alert(db, "DoS-slowloris", confidence=0.95, technique_id="T1498", severity=0.8)

        action = xpe.create_action(db, alert)
        assert action.status == "pending"

        approvals = db.query(Approval).filter(Approval.action_id == action.id).all()
        assert len(approvals) == 1
        assert approvals[0].required is True
        assert approvals[0].decided_by is None
        assert approvals[0].decision is None

        xpe.approve(db, action, decided_by="tester")

        # Same row updated in place, not a second one inserted.
        approvals = db.query(Approval).filter(Approval.action_id == action.id).all()
        assert len(approvals) == 1
        assert approvals[0].decision == "approve"
        assert approvals[0].decided_by == "tester"
    finally:
        db.close()


def test_e4_metrics_reports_valid_justification_and_rollback_rate():
    db = SessionLocal()
    try:
        make_policy(db, "DoS-Hulk", min_risk=0.1, action_type="block_ip", autonomy="approval_required")
        alert = make_alert(db, "DoS-Hulk", confidence=0.9, technique_id="T1498", severity=0.8)
        action = xpe.create_action(db, alert)
        approved = xpe.approve(db, action, decided_by="tester")
        xpe.rollback(db, approved, executed_by="tester")

        metrics = xpe.compute_e4_metrics(db)
        assert metrics["total_actions"] >= 1
        assert metrics["valid_justification_rate"] == 1.0
        assert metrics["rollback_attempts"] >= 1
        assert metrics["rollback_success_rate"] == 1.0
    finally:
        db.close()


# --- API-level: actions, admin/safe-mode, policies CRUD ---------------------


def _login(client, email: str, role: str) -> str:
    db = SessionLocal()
    try:
        db.add(User(email=email, password_hash=hash_password("Password123!"), role=role))
        db.commit()
    finally:
        db.close()
    resp = client.post("/auth/login", json={"email": email, "password": "Password123!"})
    return resp.json()["access_token"]


def test_manual_action_endpoint_applies_immediately(client):
    db = SessionLocal()
    try:
        alert = make_alert(db, "PortScan", confidence=0.9, technique_id="T1046", severity=0.5)
        alert_id = alert.id
    finally:
        db.close()

    token = _login(client, "xpe-analyst@example.com", "analyst")
    headers = {"Authorization": f"Bearer {token}"}
    resp = client.post(
        "/actions/manual", json={"alert_id": alert_id, "action_type": "block_ip"}, headers=headers
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "applied"
    assert body["action_type"] == "BLOCK_IP"


def test_manual_action_requires_analyst_or_admin(client):
    db = SessionLocal()
    try:
        alert = make_alert(db, "PortScan", confidence=0.9, technique_id="T1046", severity=0.5)
        alert_id = alert.id
    finally:
        db.close()

    token = _login(client, "xpe-viewer@example.com", "viewer")
    resp = client.post(
        "/actions/manual",
        json={"alert_id": alert_id, "action_type": "block_ip"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403


def test_approve_and_rollback_endpoints(client):
    db = SessionLocal()
    try:
        make_policy(db, "SSH-Patator", min_risk=0.1, action_type="lock_account", autonomy="approval_required")
        alert = make_alert(db, "SSH-Patator", confidence=0.85, technique_id="T1110", severity=0.7)
        action = xpe.create_action(db, alert)
        action_id = action.id
    finally:
        db.close()

    token = _login(client, "xpe-analyst2@example.com", "analyst")
    headers = {"Authorization": f"Bearer {token}"}

    get_resp = client.get(f"/actions/{action_id}", headers=headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["status"] == "pending"

    approve_resp = client.post(f"/actions/{action_id}/approve", headers=headers)
    assert approve_resp.status_code == 200
    assert approve_resp.json()["status"] == "applied"

    rollback_resp = client.post(f"/actions/{action_id}/rollback", headers=headers)
    assert rollback_resp.status_code == 200
    assert rollback_resp.json()["status"] == "rolled_back"

    reapprove_resp = client.post(f"/actions/{action_id}/approve", headers=headers)
    assert reapprove_resp.status_code == 400


def test_reject_endpoint(client):
    db = SessionLocal()
    try:
        make_policy(db, "SSH-Patator", min_risk=0.1, action_type="lock_account", autonomy="approval_required")
        alert = make_alert(db, "SSH-Patator", confidence=0.85, technique_id="T1110", severity=0.7)
        action = xpe.create_action(db, alert)
        action_id = action.id
    finally:
        db.close()

    token = _login(client, "xpe-analyst3@example.com", "analyst")
    headers = {"Authorization": f"Bearer {token}"}
    resp = client.post(
        f"/actions/{action_id}/reject", json={"reason": "false positive"}, headers=headers
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "rejected"


def test_safe_mode_toggle_endpoint(client):
    token = _login(client, "xpe-admin@example.com", "admin")
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.post("/admin/safe-mode", json={"enabled": True}, headers=headers)
    assert resp.status_code == 200
    assert resp.json()["enabled"] is True

    get_resp = client.get("/admin/safe-mode", headers=headers)
    assert get_resp.json()["enabled"] is True

    client.post("/admin/safe-mode", json={"enabled": False}, headers=headers)


def test_safe_mode_requires_admin(client):
    token = _login(client, "xpe-analyst4@example.com", "analyst")
    resp = client.post(
        "/admin/safe-mode", json={"enabled": True}, headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 403


def test_policies_crud_endpoints(client):
    token = _login(client, "xpe-admin2@example.com", "admin")
    headers = {"Authorization": f"Bearer {token}"}

    create_resp = client.post(
        "/policies",
        json={
            "name": "test policy",
            "match_class": "PortScan",
            "min_risk": 0.2,
            "action_type": "block_ip",
            "autonomy": "suggest",
            "reversible": True,
            "enabled": True,
        },
        headers=headers,
    )
    assert create_resp.status_code == 200
    policy_id = create_resp.json()["id"]

    list_resp = client.get("/policies", headers=headers)
    assert list_resp.status_code == 200
    assert any(p["id"] == policy_id for p in list_resp.json())

    update_resp = client.put(
        f"/policies/{policy_id}",
        json={
            "name": "test policy updated",
            "match_class": "PortScan",
            "min_risk": 0.3,
            "action_type": "rate_limit",
            "autonomy": "approval_required",
            "reversible": True,
            "enabled": True,
        },
        headers=headers,
    )
    assert update_resp.status_code == 200
    assert update_resp.json()["name"] == "test policy updated"
    assert update_resp.json()["action_type"] == "rate_limit"


def test_policies_require_admin(client):
    token = _login(client, "xpe-viewer2@example.com", "viewer")
    resp = client.get("/policies", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 403


# --- TTL auto-rollback (IPS.md §7) ------------------------------------------


def test_expire_ttl_actions_auto_rolls_back_lapsed_applied_action():
    db = SessionLocal()
    try:
        make_policy(
            db, "SSH-Patator", min_risk=0.05, action_type="rate_limit", autonomy="approval_required"
        )
        alert = make_alert(db, "SSH-Patator", confidence=0.9, technique_id="T1110", severity=0.3)

        action = xpe.create_action(db, alert)
        action = xpe.approve(db, action, decided_by="tester")
        assert action.status == "applied"
        rule = db.query(FirewallRule).filter(FirewallRule.created_by_action == action.id).first()
        assert rule is not None and rule.active is True

        # Backdate applied_at past the TTL so the sweep sees it as lapsed,
        # rather than waiting out a real ROLLBACK_TTL_SECONDS in a test.
        action.applied_at = datetime.now(timezone.utc) - timedelta(hours=2)
        db.commit()

        expired = xpe.expire_ttl_actions(db)

        assert len(expired) == 1
        assert expired[0].id == action.id
        db.refresh(action)
        assert action.status == "rolled_back"
        db.refresh(rule)
        assert rule.active is False

        rollback_row = db.query(Rollback).filter(Rollback.action_id == action.id).first()
        assert rollback_row is not None
        assert rollback_row.executed_by is None  # system-initiated, not a human click
        assert rollback_row.ttl_expires_at is not None
    finally:
        db.close()


def test_expire_ttl_actions_leaves_fresh_applied_actions_alone():
    db = SessionLocal()
    try:
        make_policy(
            db, "DoS-slowloris", min_risk=0.05, action_type="rate_limit", autonomy="approval_required"
        )
        alert = make_alert(db, "DoS-slowloris", confidence=0.9, technique_id="T1498", severity=0.3)
        action = xpe.create_action(db, alert)
        fresh_action = xpe.approve(db, action, decided_by="tester")
        assert fresh_action.status == "applied"  # applied_at is "now" — TTL hasn't lapsed

        expired = xpe.expire_ttl_actions(db)

        assert fresh_action.id not in {a.id for a in expired}
        db.refresh(fresh_action)
        assert fresh_action.status == "applied"
    finally:
        db.close()


def test_list_actions_filters_by_alert_id(client):
    """Phase 9 (frontend wiring): the alert detail page needs actions scoped
    to one alert without pulling the whole table down."""
    db = SessionLocal()
    try:
        make_policy(
            db, "DoS-slowloris", min_risk=0.05, action_type="rate_limit", autonomy="approval_required"
        )
        alert1 = make_alert(db, "DoS-slowloris", confidence=0.9, technique_id="T1498", severity=0.3, src_ip="10.9.9.1")
        alert2 = make_alert(db, "DoS-slowloris", confidence=0.9, technique_id="T1498", severity=0.3, src_ip="10.9.9.2")
        action1 = xpe.create_action(db, alert1)
        xpe.create_action(db, alert2)
        alert1_id, action1_id = alert1.id, action1.id
    finally:
        db.close()

    token = _login(client, "actions-filter@example.com", "analyst")
    resp = client.get(
        "/actions", params={"alert_id": alert1_id}, headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 1
    assert body["items"][0]["id"] == action1_id


def test_list_actions_filters_by_incident_id(client):
    """Phase 9 (frontend wiring): the incident detail page needs the
    remediation actions spawned across ALL of its correlated alerts."""
    from app.services import correlation

    db = SessionLocal()
    try:
        make_policy(
            db, "PortScan", min_risk=0.05, action_type="block_ip", autonomy="approval_required"
        )
        alert1 = make_alert(db, "PortScan", confidence=0.9, technique_id="T1046", severity=0.3, src_ip="10.9.9.5")
        alert2 = make_alert(db, "PortScan", confidence=0.9, technique_id="T1046", severity=0.3, src_ip="10.9.9.5")
        incident1 = correlation.correlate(db, alert1, "10.9.9.5")
        incident2 = correlation.correlate(db, alert2, "10.9.9.5")
        assert incident1.id == incident2.id  # same src+technique+window -> one incident

        action1 = xpe.create_action(db, alert1, incident=incident1)
        xpe.create_action(db, alert2, incident=incident2)
        incident_id, action1_id = incident1.id, action1.id
    finally:
        db.close()

    token = _login(client, "actions-filter-incident@example.com", "analyst")
    resp = client.get(
        "/actions", params={"incident_id": incident_id}, headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 2
    assert action1_id in {item["id"] for item in body["items"]}




# --- BR-1 at enforcement time: no complete justification, no effect --------


def _tamper_justification(db, action, mutate) -> None:
    justification = dict(action.justification_json)
    mutate(justification)
    action.justification_json = justification
    db.commit()
    db.refresh(action)


def _drop_trigger_confidence(justification: dict) -> None:
    justification["trigger"] = {k: v for k, v in justification["trigger"].items() if k != "confidence"}


@pytest.mark.parametrize(
    "case, mutate",
    [
        ("empty", lambda j: j.clear()),
        ("evidence_removed", lambda j: j.pop("evidence")),
        ("trigger_confidence_removed", _drop_trigger_confidence),
    ],
)
def test_approve_refuses_action_without_complete_justification(case, mutate):
    db = SessionLocal()
    try:
        make_policy(db, "DoS-GoldenEye", min_risk=0.6, action_type="block_ip", autonomy="approval_required")
        alert = make_alert(db, "DoS-GoldenEye", confidence=0.95, technique_id="T1498", severity=0.8)
        action = xpe.create_action(db, alert)
        assert action.status == "pending"
        assert xpe.is_valid_justification(action.justification_json)

        _tamper_justification(db, action, mutate)
        assert not xpe.is_valid_justification(action.justification_json)

        with pytest.raises(xpe.InvalidJustificationError):
            xpe.approve(db, action, decided_by="tester")

        db.refresh(action)
        assert action.status == "pending", case
        assert db.query(FirewallRule).filter(FirewallRule.created_by_action == action.id).count() == 0
        blocked = (
            db.query(AuditLog)
            .filter(AuditLog.entity_id == action.id, AuditLog.event_type == "action_blocked")
            .count()
        )
        assert blocked == 1
    finally:
        db.close()


def test_reconcile_never_releases_autonomous_action_with_incomplete_justification():
    db = SessionLocal()
    try:
        # risk = 0.5*0.95 + 0.4*0.8 = 0.795 ("High", not ambiguous); min_risk=0.79
        # beats the 0.1 autonomous slowloris policy another test leaves behind.
        make_policy(db, "DoS-slowloris", min_risk=0.79, action_type="rate_limit", autonomy="autonomous")
        alert = make_alert(db, "DoS-slowloris", confidence=0.95, technique_id="T1498", severity=0.8)
        action = xpe.create_action(db, alert)
        assert action.status == "pending"
        assert action.justification_json["policy"]["autonomy"] == "autonomous"
        assert action.justification_json["risk_band"] == "High"

        _tamper_justification(db, action, lambda j: j.pop("evidence"))

        # A passing (non-flagged) EFM would normally release this action.
        xpe.reconcile_after_narration(db, action, flagged=False)
        db.commit()
        db.refresh(action)
        assert action.status == "pending"
        assert db.query(FirewallRule).filter(FirewallRule.created_by_action == action.id).count() == 0
        assert (
            db.query(AuditLog)
            .filter(AuditLog.entity_id == action.id, AuditLog.event_type == "action_blocked")
            .count()
            == 1
        )

        with pytest.raises(xpe.InvalidJustificationError):
            xpe.autonomous_apply(db, action)
    finally:
        db.close()


def test_approve_endpoint_returns_400_for_incomplete_justification(client):
    db = SessionLocal()
    try:
        make_policy(db, "SSH-Patator", min_risk=0.1, action_type="lock_account", autonomy="approval_required")
        alert = make_alert(db, "SSH-Patator", confidence=0.85, technique_id="T1110", severity=0.7)
        action = xpe.create_action(db, alert)
        _tamper_justification(db, action, lambda j: j.pop("evidence"))
        action_id = action.id
    finally:
        db.close()

    token = _login(client, "xpe-analyst-invalid-justification@example.com", "analyst")
    resp = client.post(f"/actions/{action_id}/approve", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 400
    assert "justification" in resp.json()["detail"]

    db = SessionLocal()
    try:
        assert db.query(FirewallRule).filter(FirewallRule.created_by_action == action_id).count() == 0
    finally:
        db.close()


def test_safe_mode_never_fails_on_pending_action_with_incomplete_justification():
    db = SessionLocal()
    try:
        make_policy(db, "DoS-GoldenEye", min_risk=0.6, action_type="block_ip", autonomy="approval_required")
        alert = make_alert(db, "DoS-GoldenEye", confidence=0.95, technique_id="T1498", severity=0.8)
        action = xpe.create_action(db, alert)
        assert action.status == "pending"
        _tamper_justification(db, action, lambda j: j.clear())

        xpe.set_safe_mode(db, True)  # must not raise
        db.refresh(action)
        assert action.status == "suggested"
        assert action.action_type == "SUGGEST_ONLY"
        assert db.query(FirewallRule).filter(FirewallRule.created_by_action == action.id).count() == 0
    finally:
        xpe.set_safe_mode(db, False)
        db.close()
