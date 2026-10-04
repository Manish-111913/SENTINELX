"""Prevention/XPE endpoints (BACKEND.md §4, IPS.md §3)."""
from __future__ import annotations

import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user, require_role
from app.db import SessionLocal, get_db
from app.models import Action, Alert
from app.schemas.actions import ActionListOut, ActionOut, ManualActionRequest, RejectRequest
from app.services import xpe
from app.workers import narration_worker

router = APIRouter(prefix="/actions", tags=["actions"])
logger = logging.getLogger(__name__)

# analyst+ per BACKEND.md §4 (approve/reject/rollback/manual are all "(analyst+)").
_ANALYST_ROLES = ("analyst", "admin")


@router.get("", response_model=ActionListOut)
def list_actions(
    status_filter: str | None = Query(None, alias="status"),
    alert_id: str | None = Query(None),
    incident_id: str | None = Query(None),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
) -> ActionListOut:
    query = db.query(Action)
    if status_filter is not None:
        query = query.filter(Action.status == status_filter)
    if alert_id is not None:
        query = query.filter(Action.alert_id == alert_id)
    if incident_id is not None:
        query = query.filter(Action.incident_id == incident_id)
    total = query.count()
    items = query.order_by(Action.created_at.desc()).offset(offset).limit(limit).all()
    return ActionListOut(total=total, items=items)


def _get_action_or_404(db: Session, action_id: str) -> Action:
    action = db.get(Action, action_id)
    if action is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Action not found")
    return action


@router.get("/{action_id}", response_model=ActionOut)
def get_action(
    action_id: str, db: Session = Depends(get_db), _user=Depends(get_current_user)
) -> Action:
    return _get_action_or_404(db, action_id)


@router.post("/{action_id}/approve", response_model=ActionOut)
def approve_action(
    action_id: str, db: Session = Depends(get_db), user=Depends(require_role(*_ANALYST_ROLES))
) -> Action:
    action = _get_action_or_404(db, action_id)
    try:
        return xpe.approve(db, action, decided_by=user.id)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc


@router.post("/{action_id}/reject", response_model=ActionOut)
def reject_action(
    action_id: str,
    payload: RejectRequest,
    db: Session = Depends(get_db),
    user=Depends(require_role(*_ANALYST_ROLES)),
) -> Action:
    action = _get_action_or_404(db, action_id)
    try:
        return xpe.reject(db, action, decided_by=user.id, reason=payload.reason)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc


@router.post("/{action_id}/rollback", response_model=ActionOut)
def rollback_action(
    action_id: str, db: Session = Depends(get_db), user=Depends(require_role(*_ANALYST_ROLES))
) -> Action:
    action = _get_action_or_404(db, action_id)
    try:
        return xpe.rollback(db, action, executed_by=user.id)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc


def _narrate_manual_action(alert_id: str, action_id: str) -> None:
    # Runs after the response is sent, on its own session (the request's is
    # closed by then). The UI picks up the result via the WS narrative_ready event.
    db = SessionLocal()
    try:
        alert = db.get(Alert, alert_id)
        action = db.get(Action, action_id)
        if alert is not None and action is not None:
            narration_worker.process_alert(db, alert, action=action)
    except Exception:
        logger.exception("Background narration failed for action %s", action_id)
    finally:
        db.close()


@router.post("/manual", response_model=ActionOut)
def manual_action(
    payload: ManualActionRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    user=Depends(require_role(*_ANALYST_ROLES)),
) -> Action:
    alert = db.get(Alert, payload.alert_id)
    if alert is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Alert not found")
    action = xpe.create_manual_action(db, alert, payload.action_type, decided_by=user.id)
    # Narration (RAG + local LLM + EFM) takes minutes on CPU; doing it inline
    # left the dispatch button hanging with no response.
    background_tasks.add_task(_narrate_manual_action, alert.id, action.id)
    return action
