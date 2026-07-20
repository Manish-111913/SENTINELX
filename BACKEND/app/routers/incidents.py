"""Incident endpoints (BACKEND.md §4)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user
from app.db import get_db
from app.models import Alert, Flow, Incident, IncidentAlert
from app.routers.alerts import _alert_out
from app.schemas.incidents import IncidentDetailOut, IncidentOut

router = APIRouter(prefix="/incidents", tags=["incidents"])


@router.get("", response_model=list[IncidentOut])
def list_incidents(
    db: Session = Depends(get_db), _user=Depends(get_current_user)
) -> list[Incident]:
    return db.query(Incident).order_by(Incident.ts_start.desc()).all()


@router.get("/{incident_id}", response_model=IncidentDetailOut)
def get_incident(
    incident_id: str, db: Session = Depends(get_db), _user=Depends(get_current_user)
) -> dict:
    incident = db.get(Incident, incident_id)
    if incident is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Incident not found")

    alert_ids = [
        row.alert_id
        for row in db.query(IncidentAlert).filter(IncidentAlert.incident_id == incident_id).all()
    ]
    alerts = db.query(Alert).filter(Alert.id.in_(alert_ids)).order_by(Alert.ts).all()
    flow_ids = {a.flow_id for a in alerts}
    flows_by_id = {
        f.id: f for f in db.query(Flow).filter(Flow.id.in_(flow_ids)).all()
    } if flow_ids else {}
    alert_dicts = [_alert_out(a, flows_by_id[a.flow_id]) for a in alerts if a.flow_id in flows_by_id]

    return {
        "id": incident.id,
        "ts_start": incident.ts_start,
        "ts_end": incident.ts_end,
        "technique": incident.technique,
        "src_ip": incident.src_ip,
        "risk_score": incident.risk_score,
        "status": incident.status,
        "alerts": alert_dicts,
    }
