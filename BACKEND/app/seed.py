"""Seed default admin user, default policies, and the ATT&CK subset.

Run with: python -m app.seed
"""
import json
from pathlib import Path

from sqlalchemy.orm import Session

from app.auth.security import hash_password
from app.db import Base, SessionLocal, engine
from app.models import Policy, ThreatTechnique, User

ATTACK_SUBSET_PATH = Path(__file__).parent / "data" / "attack_subset.json"

DEFAULT_ADMIN_EMAIL = "admin@sentinelx.local"
DEFAULT_ADMIN_PASSWORD = "ChangeMe123!"

DEFAULT_POLICIES = [
    {
        "name": "DoS flood -> block IP",
        "match_class": "DoS-Hulk",
        "min_risk": 0.6,
        "action_type": "block_ip",
        "autonomy": "approval_required",
        "reversible": True,
        "enabled": True,
    },
    {
        "name": "Brute force -> lock account",
        "match_class": "SSH-Patator",
        "min_risk": 0.5,
        "action_type": "lock_account",
        "autonomy": "approval_required",
        "reversible": True,
        "enabled": True,
    },
    {
        "name": "Port scan -> block IP",
        "match_class": "PortScan",
        "min_risk": 0.3,
        "action_type": "block_ip",
        "autonomy": "suggest",
        "reversible": True,
        "enabled": True,
    },
]


def seed_admin(db: Session) -> None:
    if db.query(User).filter(User.email == DEFAULT_ADMIN_EMAIL).first():
        return
    db.add(
        User(
            email=DEFAULT_ADMIN_EMAIL,
            password_hash=hash_password(DEFAULT_ADMIN_PASSWORD),
            role="admin",
        )
    )
    db.commit()


def seed_policies(db: Session) -> None:
    # Idempotent per-policy (by name), not "skip if the table has anything in
    # it" — a table-non-empty check breaks the moment anything else (e.g. an
    # admin-created policy) has already inserted an unrelated row.
    for policy in DEFAULT_POLICIES:
        exists = db.query(Policy).filter(Policy.name == policy["name"]).first()
        if exists is None:
            db.add(Policy(**policy))
    db.commit()


def seed_threat_techniques(db: Session) -> None:
    techniques = json.loads(ATTACK_SUBSET_PATH.read_text(encoding="utf-8"))
    for technique in techniques:
        exists = (
            db.query(ThreatTechnique)
            .filter(ThreatTechnique.technique_id == technique["technique_id"])
            .first()
        )
        if exists is None:
            db.add(ThreatTechnique(**technique))
    db.commit()


def run() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_admin(db)
        seed_policies(db)
        seed_threat_techniques(db)
    finally:
        db.close()
    print(f"Seed complete. Admin login: {DEFAULT_ADMIN_EMAIL} / {DEFAULT_ADMIN_PASSWORD}")


if __name__ == "__main__":
    run()
