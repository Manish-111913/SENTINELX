"""Admin endpoints (BACKEND.md §4): safe mode + policy CRUD."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth.deps import require_role
from app.db import get_db
from app.models import Policy
from app.schemas.admin import (
    PolicyIn,
    PolicyOut,
    SafeModeOut,
    SafeModeRequest,
    ThresholdsOut,
    ThresholdsRequest,
)
from app.services import audit, detection, xpe

router = APIRouter(prefix="/admin", tags=["admin"])

_ADMIN_ROLES = ("admin",)


@router.get("/safe-mode", response_model=SafeModeOut)
def get_safe_mode(db: Session = Depends(get_db), _user=Depends(require_role(*_ADMIN_ROLES))) -> SafeModeOut:
    return SafeModeOut(enabled=xpe.is_safe_mode(db))


@router.post("/safe-mode", response_model=SafeModeOut)
def set_safe_mode(
    payload: SafeModeRequest,
    db: Session = Depends(get_db),
    user=Depends(require_role(*_ADMIN_ROLES)),
) -> SafeModeOut:
    enabled = xpe.set_safe_mode(db, payload.enabled, actor_id=user.id)
    return SafeModeOut(enabled=enabled)


@router.get("/thresholds", response_model=ThresholdsOut)
def get_thresholds(
    db: Session = Depends(get_db), _user=Depends(require_role(*_ADMIN_ROLES))
) -> ThresholdsOut:
    """IDS.md §4 / BACKEND.md §4: admin-tunable per-class confidence thresholds
    for raising an alert, to control the FP/FN trade-off explicitly."""
    return ThresholdsOut(thresholds=detection.get_thresholds(db))


@router.post("/thresholds", response_model=ThresholdsOut)
def set_thresholds(
    payload: ThresholdsRequest,
    db: Session = Depends(get_db),
    user=Depends(require_role(*_ADMIN_ROLES)),
) -> ThresholdsOut:
    try:
        merged = detection.set_thresholds(db, payload.thresholds, actor_id=user.id)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return ThresholdsOut(thresholds=merged)


policies_router = APIRouter(prefix="/policies", tags=["policies"])


@policies_router.get("", response_model=list[PolicyOut])
def list_policies(
    db: Session = Depends(get_db), _user=Depends(require_role(*_ADMIN_ROLES))
) -> list[Policy]:
    return db.query(Policy).order_by(Policy.name).all()


@policies_router.post("", response_model=PolicyOut)
def create_policy(
    payload: PolicyIn, db: Session = Depends(get_db), user=Depends(require_role(*_ADMIN_ROLES))
) -> Policy:
    policy = Policy(**payload.model_dump())
    db.add(policy)
    db.flush()
    audit.log_event(
        db,
        actor_id=user.id,
        event_type="policy_created",
        entity_type="policy",
        entity_id=policy.id,
        detail=payload.model_dump(),
    )
    db.commit()
    db.refresh(policy)
    return policy


@policies_router.put("/{policy_id}", response_model=PolicyOut)
def update_policy(
    policy_id: str,
    payload: PolicyIn,
    db: Session = Depends(get_db),
    user=Depends(require_role(*_ADMIN_ROLES)),
) -> Policy:
    policy = db.get(Policy, policy_id)
    if policy is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Policy not found")
    for field, value in payload.model_dump().items():
        setattr(policy, field, value)
    audit.log_event(
        db,
        actor_id=user.id,
        event_type="policy_updated",
        entity_type="policy",
        entity_id=policy.id,
        detail=payload.model_dump(),
    )
    db.commit()
    db.refresh(policy)
    return policy
