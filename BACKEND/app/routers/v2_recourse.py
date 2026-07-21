"""W3 recourse endpoint (V2_INTEGRATION.md §5): GET /v2/recourse/{alert_id}.
Cheap and fast (pure ML inference, no LLM) — open to any authenticated role
that can already view the alert, unlike W1/W2's researcher-gated endpoints.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user
from app.config import get_settings
from app.db import get_db
from app.schemas.v2_recourse import RecourseOut
from app.v2.explain import service

router = APIRouter(prefix="/v2/recourse", tags=["v2-recourse"])


@router.get("/{alert_id}", response_model=RecourseOut)
def get_recourse(
    alert_id: str,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
) -> dict:
    # W3_COUNTERFACTUAL.md: "gate behind ENABLE_COUNTERFACTUALS" — a real
    # runtime kill-switch, not just documentation (config.py defaults it to
    # False = v1 behavior; this deployment's docker-compose.yml/.env turn it
    # on since the feature is built and verified).
    if not get_settings().ENABLE_COUNTERFACTUALS:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Counterfactual recourse is disabled (ENABLE_COUNTERFACTUALS=false).",
        )
    try:
        return service.generate_recourse(db, alert_id)
    except service.RecourseServiceError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
