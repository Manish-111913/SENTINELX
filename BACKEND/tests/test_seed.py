from app import seed
from app.auth.security import hash_password
from app.db import SessionLocal
from app.models import Policy, ThreatTechnique, User

# NOTE: tests run against a shared session-scoped DB (tests/conftest.py), and
# other test modules (e.g. test_xpe.py, test_narration_worker.py) create their
# own ad-hoc Policy rows. So these assertions check that seed.run()'s rows are
# PRESENT (subset) and that a second run doesn't add MORE of them — never an
# exact/total count, which would be fragile to whatever else is in the DB by
# the time this module happens to run alphabetically.


def test_seed_creates_admin_policies_and_techniques():
    seed.run()
    db = SessionLocal()
    try:
        admin = db.query(User).filter(User.email == seed.DEFAULT_ADMIN_EMAIL).first()
        assert admin is not None
        assert admin.role == "admin"

        seeded_names = {p.name for p in db.query(Policy).all()}
        expected_names = {p["name"] for p in seed.DEFAULT_POLICIES}
        assert expected_names.issubset(seeded_names)

        technique_ids = {t.technique_id for t in db.query(ThreatTechnique).all()}
        assert {"T1498", "T1110", "T1046"}.issubset(technique_ids)
    finally:
        db.close()


def test_seed_is_idempotent():
    seed.run()
    db = SessionLocal()
    try:
        policy_count_after_first = db.query(Policy).count()
        technique_count_after_first = db.query(ThreatTechnique).count()
    finally:
        db.close()

    seed.run()
    db = SessionLocal()
    try:
        admins = db.query(User).filter(User.email == seed.DEFAULT_ADMIN_EMAIL).count()
        assert admins == 1
        assert db.query(Policy).count() == policy_count_after_first
        assert db.query(ThreatTechnique).count() == technique_count_after_first
    finally:
        db.close()


def test_get_threat_techniques_endpoint(client):
    """Phase 9 (frontend wiring): FRONTEND_UI.md S4 needs full technique
    id/name/tactic/mitigation, which no other endpoint exposes."""
    seed.run()
    db = SessionLocal()
    try:
        db.add(User(email="techniques-viewer@example.com", password_hash=hash_password("Password123!"), role="viewer"))
        db.commit()
    finally:
        db.close()

    login_resp = client.post(
        "/auth/login", json={"email": "techniques-viewer@example.com", "password": "Password123!"}
    )
    token = login_resp.json()["access_token"]

    resp = client.get("/threat-techniques", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    body = resp.json()
    ids = {t["technique_id"] for t in body}
    assert {"T1498", "T1110", "T1046"}.issubset(ids)
    for t in body:
        assert set(t.keys()) == {"technique_id", "name", "tactic", "severity", "description", "mitigation"}
