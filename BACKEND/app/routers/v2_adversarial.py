"""W1 adversarial/defense endpoints (V2_INTEGRATION.md §5): POST
/v2/adversarial/run, GET /v2/defense/report, GET /v2/adversarial/metrics (E7).
Researcher-gated, same pragmatic role convention as /experiments.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.auth.deps import require_role
from app.db import get_db
from app.schemas.v2_adversarial import AttackConfigIn, AttackResultOut, DefenseReportOut, E7Metrics
from app.v2.adversarial import service

router = APIRouter(prefix="/v2", tags=["v2-adversarial"])

_RESEARCHER_ROLES = ("researcher", "admin")


@router.post("/adversarial/run", response_model=AttackResultOut)
def run_adversarial_attack(
    payload: AttackConfigIn,
    db: Session = Depends(get_db),
    _user=Depends(require_role(*_RESEARCHER_ROLES)),
) -> dict:
    try:
        return service.run_attack(db, payload.model_dump())
    except service.AdversarialServiceError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


@router.get("/defense/report", response_model=DefenseReportOut)
def get_defense_report(
    alert_id: str = Query(...),
    db: Session = Depends(get_db),
    _user=Depends(require_role(*_RESEARCHER_ROLES)),
) -> dict:
    try:
        return service.defense_report(db, alert_id)
    except service.AdversarialServiceError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


@router.get("/adversarial/metrics", response_model=E7Metrics)
def get_e7_metrics(
    sample_size: int = Query(5, ge=1, le=20),
    db: Session = Depends(get_db),
    _user=Depends(require_role(*_RESEARCHER_ROLES)),
) -> dict:
    return service.compute_e7_metrics(db, sample_size=sample_size)
