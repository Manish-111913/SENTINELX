"""Tests for the audit trail (SRS FR-A3: "Immutable audit log of all actions,
approvals, rollbacks, config changes"; BACKEND.md §4 `GET /audit?filters`).
Wired for the first time in this phase — app.services.audit.log_event existed
since P1 but was never actually called anywhere.
"""
from app.auth.security import hash_password
from app.db import SessionLocal
from app.models import AuditLog, User
from app.services import detection, xpe
from tests.test_xpe import make_alert, make_policy


def _login(client, email: str, role: str) -> str:
    db = SessionLocal()
    try:
        db.add(User(email=email, password_hash=hash_password("Password123!"), role=role))
        db.commit()
    finally:
        db.close()
    resp = client.post("/auth/login", json={"email": email, "password": "Password123!"})
    return resp.json()["access_token"]


def _events_for(db, entity_id: str) -> list[str]:
    rows = (
        db.query(AuditLog)
        .filter(AuditLog.entity_id == entity_id)
        .order_by(AuditLog.ts)
        .all()
    )
    return [r.event_type for r in rows]


def test_action_lifecycle_is_audited_created_approved_applied():
    db = SessionLocal()
    try:
        make_policy(
            db, "DoS-Hulk", min_risk=0.05, action_type="block_ip", autonomy="approval_required"
        )
        alert = make_alert(db, "DoS-Hulk", confidence=0.9, technique_id="T1498", severity=0.8)
        action = xpe.create_action(db, alert)

        assert _events_for(db, action.id) == ["action_created"]

        approved = xpe.approve(db, action, decided_by="tester-1")
        events = _events_for(db, action.id)
        assert "action_approved" in events
        assert "action_applied" in events

        applied_row = (
            db.query(AuditLog)
            .filter(AuditLog.entity_id == action.id, AuditLog.event_type == "action_applied")
            .first()
        )
        assert applied_row.actor_id == "tester-1"

        rolled_back = xpe.rollback(db, approved, executed_by="tester-1")
        assert "action_rolled_back" in _events_for(db, action.id)
        rollback_row = (
            db.query(AuditLog)
            .filter(AuditLog.entity_id == action.id, AuditLog.event_type == "action_rolled_back")
            .first()
        )
        assert rollback_row.actor_id == "tester-1"
        assert rolled_back.status == "rolled_back"
    finally:
        db.close()


def test_rejected_action_is_audited():
    db = SessionLocal()
    try:
        make_policy(
            db, "FTP-Patator", min_risk=0.05, action_type="lock_account", autonomy="approval_required"
        )
        alert = make_alert(db, "FTP-Patator", confidence=0.9, technique_id="T1110", severity=0.5)
        action = xpe.create_action(db, alert)

        xpe.reject(db, action, decided_by="tester-2", reason="false positive")

        row = (
            db.query(AuditLog)
            .filter(AuditLog.entity_id == action.id, AuditLog.event_type == "action_rejected")
            .first()
        )
        assert row is not None
        assert row.actor_id == "tester-2"
        assert row.detail_json == {"reason": "false positive"}
    finally:
        db.close()


def test_system_initiated_ttl_rollback_is_audited_with_no_actor():
    db = SessionLocal()
    try:
        from datetime import datetime, timedelta, timezone

        make_policy(
            db, "SSH-Patator", min_risk=0.05, action_type="rate_limit", autonomy="approval_required"
        )
        alert = make_alert(db, "SSH-Patator", confidence=0.9, technique_id="T1110", severity=0.3)
        action = xpe.create_action(db, alert)
        action = xpe.approve(db, action, decided_by="tester-3")
        action.applied_at = datetime.now(timezone.utc) - timedelta(hours=2)
        db.commit()

        xpe.expire_ttl_actions(db)

        row = (
            db.query(AuditLog)
            .filter(AuditLog.entity_id == action.id, AuditLog.event_type == "action_rolled_back")
            .order_by(AuditLog.ts.desc())
            .first()
        )
        assert row is not None
        assert row.actor_id is None
    finally:
        db.close()


def test_safe_mode_toggle_is_audited(client):
    token = _login(client, "audit-admin@example.com", "admin")
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.post("/admin/safe-mode", json={"enabled": True}, headers=headers)
    assert resp.status_code == 200
    client.post("/admin/safe-mode", json={"enabled": False}, headers=headers)

    db = SessionLocal()
    try:
        rows = (
            db.query(AuditLog)
            .filter(AuditLog.event_type == "safe_mode_changed")
            .order_by(AuditLog.ts.desc())
            .all()
        )
        assert len(rows) >= 2
        assert rows[0].detail_json == {"enabled": False}
    finally:
        db.close()


def test_thresholds_change_is_audited(client):
    token = _login(client, "audit-admin2@example.com", "admin")
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.post(
        "/admin/thresholds", json={"thresholds": {"PortScan": 0.77}}, headers=headers
    )
    assert resp.status_code == 200

    db = SessionLocal()
    try:
        row = (
            db.query(AuditLog)
            .filter(AuditLog.event_type == "thresholds_changed")
            .order_by(AuditLog.ts.desc())
            .first()
        )
        assert row is not None
        assert row.detail_json == {"changed": {"PortScan": 0.77}}
    finally:
        db.close()
        # Reset — other tests (e.g. test_ids_admin_controls.py) assume the
        # untouched default (0.5) for every class in the shared test DB.
        db2 = SessionLocal()
        try:
            detection.set_thresholds(db2, {"PortScan": 0.5})
        finally:
            db2.close()


def test_policy_create_and_update_are_audited(client):
    token = _login(client, "audit-admin3@example.com", "admin")
    headers = {"Authorization": f"Bearer {token}"}

    create_resp = client.post(
        "/policies",
        json={
            "name": "audit-test-policy",
            "match_class": "PortScan",
            "min_risk": 0.9,
            "action_type": "block_ip",
            "autonomy": "approval_required",
            "reversible": True,
            "enabled": True,
        },
        headers=headers,
    )
    assert create_resp.status_code == 200
    policy_id = create_resp.json()["id"]

    client.put(
        f"/policies/{policy_id}",
        json={
            "name": "audit-test-policy",
            "match_class": "PortScan",
            "min_risk": 0.95,
            "action_type": "block_ip",
            "autonomy": "approval_required",
            "reversible": True,
            "enabled": True,
        },
        headers=headers,
    )

    db = SessionLocal()
    try:
        events = _events_for(db, policy_id)
        assert events == ["policy_created", "policy_updated"]
    finally:
        db.close()


# --- GET /audit endpoint ------------------------------------------------


def test_get_audit_requires_admin(client):
    viewer_token = _login(client, "audit-viewer@example.com", "viewer")
    resp = client.get("/audit", headers={"Authorization": f"Bearer {viewer_token}"})
    assert resp.status_code == 403


def test_get_audit_lists_and_filters_by_event_type(client):
    admin_token = _login(client, "audit-admin4@example.com", "admin")
    headers = {"Authorization": f"Bearer {admin_token}"}

    client.post("/admin/safe-mode", json={"enabled": True}, headers=headers)
    client.post("/admin/safe-mode", json={"enabled": False}, headers=headers)

    resp = client.get("/audit", params={"event_type": "safe_mode_changed"}, headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] >= 2
    assert all(item["event_type"] == "safe_mode_changed" for item in body["items"])
