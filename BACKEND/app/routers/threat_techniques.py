"""Read-only ATT&CK technique reference (THREAT_INTEL.md §3). No route for
this existed anywhere in BACKEND.md's API surface, but FRONTEND_UI.md S4
requires showing full technique id/name/tactic/mitigation on the alert
detail view — the Justification Object's evidence.attack_technique is only
a combined "T1498 Network Denial of Service" string, not structured fields,
and Alerts (no action yet) have no Justification Object at all.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user
from app.db import get_db
from app.models import ThreatTechnique
from app.schemas.threat_technique import ThreatTechniqueOut

router = APIRouter(prefix="/threat-techniques", tags=["threat-intel"])


@router.get("", response_model=list[ThreatTechniqueOut])
def list_threat_techniques(
    db: Session = Depends(get_db), _user=Depends(get_current_user)
) -> list[ThreatTechnique]:
    return db.query(ThreatTechnique).order_by(ThreatTechnique.technique_id).all()
