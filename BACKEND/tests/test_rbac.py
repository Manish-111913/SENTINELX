import pytest
from fastapi import HTTPException

from app.auth.deps import require_role
from app.models import User


def _user(role: str) -> User:
    return User(id="u1", email="u@example.com", password_hash="x", role=role)


@pytest.mark.parametrize("role", ["admin", "analyst"])
def test_require_role_allows_matching_role(role):
    dependency = require_role("admin", "analyst")
    result = dependency(user=_user(role))
    assert result.role == role


@pytest.mark.parametrize("role", ["viewer", "researcher"])
def test_require_role_rejects_non_matching_role(role):
    dependency = require_role("admin", "analyst")
    with pytest.raises(HTTPException) as exc_info:
        dependency(user=_user(role))
    assert exc_info.value.status_code == 403


def test_require_role_single_role():
    dependency = require_role("admin")
    with pytest.raises(HTTPException):
        dependency(user=_user("analyst"))
    assert dependency(user=_user("admin")).role == "admin"
