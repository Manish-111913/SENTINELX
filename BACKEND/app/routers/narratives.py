"""Narrative endpoints (BACKEND.md §4)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user, require_role
from app.config import get_settings
from app.db import get_db
from app.models import Narrative
from app.schemas.narratives import FeedbackRequest, NarrativeListOut, NarrativeOut
from app.services.audit import log_event

router = APIRouter(prefix="/narratives", tags=["narratives"])

_VALID_FEEDBACK = ("faithful", "unfaithful")

# FRONTEND_UI.md S7 ("Explanations explorer (research/analyst)") — same
# pragmatic superuser allowance already used for /experiments.
_EXPLANATIONS_ROLES = ("analyst", "admin", "researcher")


@router.get("", response_model=NarrativeListOut)
def list_narratives(
    flagged_only: bool = Query(False),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    _user=Depends(require_role(*_EXPLANATIONS_ROLES)),
) -> NarrativeListOut:
    """Not in BACKEND.md's original route list — added for FRONTEND_UI.md S7
    ("Table of narratives with EFM, ANA, PC columns; filter 'flagged only'"),
    which has no other way to enumerate narratives (GET /narratives/{alert_id}
    only ever returns one)."""
    query = db.query(Narrative)
    if flagged_only:
        query = query.filter(Narrative.flagged.is_(True))
    total = query.count()
    items = query.order_by(Narrative.created_at.desc()).offset(offset).limit(limit).all()
    return NarrativeListOut(total=total, items=items)


@router.get("/{alert_id}", response_model=NarrativeOut | None)
def get_narrative(
    alert_id: str,
    audience: str = Query("analyst", pattern="^(analyst|exec)$"),
    # v2 W2 (W2_MULTIAGENT.md §4: "config flag ... so v1 and v2 explainers
    # are directly swappable"): omitting `mode` now genuinely follows
    # settings.EXPLAINER_MODE (default "single") rather than a hardcoded
    # literal — old callers still get byte-identical behavior since the
    # config default is unchanged, but this deployment's own default becomes
    # a real, flippable A/B lever instead of decorative config.
    mode: str | None = Query(None, pattern="^(single|multiagent)$"),
    # Opt-in for the dashboard, which polls alerts that may not have a
    # narrative yet: return 200 null instead of 404. Default stays 404.
    missing_ok: bool = Query(False),
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
) -> Narrative | None:
    mode = mode or get_settings().EXPLAINER_MODE
    query = db.query(Narrative).filter(Narrative.alert_id == alert_id, Narrative.audience == audience)
    if mode == "single":
        query = query.filter(
            (Narrative.explainer_mode == "single") | (Narrative.explainer_mode.is_(None))
        )
    else:
        query = query.filter(Narrative.explainer_mode == mode)
    narrative = query.order_by(Narrative.created_at.desc()).first()
    if narrative is None:
        if missing_ok:
            return None
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            f"No {mode} {audience} narrative for this alert yet",
        )
    return narrative


@router.post("/{narrative_id}/feedback")
def submit_feedback(
    narrative_id: str,
    payload: FeedbackRequest,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
) -> dict:
    if payload.feedback not in _VALID_FEEDBACK:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, f"feedback must be one of {_VALID_FEEDBACK}"
        )
    narrative = db.get(Narrative, narrative_id)
    if narrative is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Narrative not found")

    # AI_MODELS.md §4: stored as an experiment signal (E5), not a schema field
    # on narratives — the append-only audit log already models "an event
    # happened," so it's reused here rather than adding a dedicated table.
    log_event(
        db,
        actor_id=user.id,
        event_type="narrative_feedback",
        entity_type="narrative",
        entity_id=narrative_id,
        detail={"feedback": payload.feedback},
    )
    return {"status": "recorded"}
