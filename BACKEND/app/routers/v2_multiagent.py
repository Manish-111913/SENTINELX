"""W2 multi-agent endpoints (V2_INTEGRATION.md §5, W2_MULTIAGENT.md §4):
POST /v2/narratives/{alert_id}/multiagent, GET /v2/narratives/{alert_id}/trace.
Researcher-gated, same convention as /v2/adversarial.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.auth.deps import require_role
from app.db import get_db
from app.schemas.narratives import NarrativeOut
from app.schemas.v2_multiagent import AgentTraceOut, E8Metrics, GenerateMultiagentRequest
from app.v2.agents import service

router = APIRouter(prefix="/v2/narratives", tags=["v2-multiagent"])

_RESEARCHER_ROLES = ("researcher", "admin")


@router.get("/e8-metrics", response_model=E8Metrics)
def get_e8_metrics(
    sample_size: int = Query(5, ge=1, le=20),
    db: Session = Depends(get_db),
    _user=Depends(require_role(*_RESEARCHER_ROLES)),
) -> dict:
    return service.compute_e8_metrics(db, sample_size=sample_size)


@router.post("/{alert_id}/multiagent", response_model=NarrativeOut)
def generate_multiagent_narrative(
    alert_id: str,
    payload: GenerateMultiagentRequest = GenerateMultiagentRequest(),
    db: Session = Depends(get_db),
    _user=Depends(require_role(*_RESEARCHER_ROLES)),
):
    try:
        return service.generate_multiagent_narrative(db, alert_id, audience=payload.audience)
    except service.MultiagentServiceError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


@router.get("/{alert_id}/trace", response_model=AgentTraceOut)
def get_narrative_trace(
    alert_id: str,
    db: Session = Depends(get_db),
    _user=Depends(require_role(*_RESEARCHER_ROLES)),
):
    trace = service.latest_trace(db, alert_id)
    if trace is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No multiagent narrative for this alert yet")
    return trace
