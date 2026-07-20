from app.auth.security import hash_password
from app.db import SessionLocal
from app.models import User


def _make_user(email: str, role: str, password: str = "Password123!") -> User:
    db = SessionLocal()
    try:
        user = User(email=email, password_hash=hash_password(password), role=role)
        db.add(user)
        db.commit()
        db.refresh(user)
        return user
    finally:
        db.close()


def test_login_success(client):
    _make_user("viewer@example.com", "viewer")
    resp = client.post(
        "/auth/login", json={"email": "viewer@example.com", "password": "Password123!"}
    )
    assert resp.status_code == 200
    body = resp.json()
    assert "access_token" in body
    assert "refresh_token" in body
    assert body["token_type"] == "bearer"


def test_login_wrong_password(client):
    _make_user("wrongpw@example.com", "viewer")
    resp = client.post(
        "/auth/login", json={"email": "wrongpw@example.com", "password": "nope"}
    )
    assert resp.status_code == 401


def test_login_unknown_user(client):
    resp = client.post(
        "/auth/login", json={"email": "nobody@example.com", "password": "x"}
    )
    assert resp.status_code == 401


def test_me_requires_token(client):
    resp = client.get("/auth/me")
    assert resp.status_code == 401


def test_me_with_valid_token(client):
    _make_user("me@example.com", "analyst")
    login_resp = client.post(
        "/auth/login", json={"email": "me@example.com", "password": "Password123!"}
    )
    token = login_resp.json()["access_token"]
    resp = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert resp.json()["email"] == "me@example.com"
    assert resp.json()["role"] == "analyst"


def test_me_rejects_garbage_token(client):
    resp = client.get("/auth/me", headers={"Authorization": "Bearer not-a-real-token"})
    assert resp.status_code == 401


def test_refresh_token_flow(client):
    _make_user("refresh@example.com", "viewer")
    login_resp = client.post(
        "/auth/login", json={"email": "refresh@example.com", "password": "Password123!"}
    )
    refresh_token = login_resp.json()["refresh_token"]
    resp = client.post("/auth/refresh", json={"refresh_token": refresh_token})
    assert resp.status_code == 200
    assert "access_token" in resp.json()


def test_refresh_rejects_access_token(client):
    _make_user("badrefresh@example.com", "viewer")
    login_resp = client.post(
        "/auth/login", json={"email": "badrefresh@example.com", "password": "Password123!"}
    )
    access_token = login_resp.json()["access_token"]
    resp = client.post("/auth/refresh", json={"refresh_token": access_token})
    assert resp.status_code == 401


def test_health_and_version(client):
    health_resp = client.get("/health")
    assert health_resp.status_code == 200
    assert health_resp.json() == {"status": "ok"}

    version_resp = client.get("/version")
    assert version_resp.status_code == 200
    body = version_resp.json()
    assert body["llm_provider"] == "ollama"
    assert body["llm_model"]  # Phase 9 (frontend wiring): real model chip, not a fake label
    assert body["enforcer"] == "simulated"


def test_public_summary_is_unauthenticated_and_real(client):
    """Phase 9 (frontend wiring): the pre-login landing page needs real
    numbers, not fabricated marketing stats — and no JWT to call with."""
    resp = client.get("/public/summary")
    assert resp.status_code == 200
    body = resp.json()
    assert set(body.keys()) == {"total_detections", "avg_efm", "actions_taken"}
    assert isinstance(body["total_detections"], int)
    assert isinstance(body["actions_taken"], int)
    assert 0.0 <= body["avg_efm"] <= 1.0
