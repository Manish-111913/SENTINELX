"""Correlation engine (IDS.md §5, SYSTEM_ARCHITECTURE.md §3 stage 6): groups
alerts into Incidents by (src_ip, technique, time-window). Rule-based and
transparent by design — no ML, no black box (graph-based correlation is
named future work in IDS.md §5)."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy.orm import Session

from app.models import Alert, Incident, IncidentAlert
from app.services.threat_map import CLASS_TECHNIQUE_MAP

CORRELATION_WINDOW = timedelta(minutes=5)


def correlate(db: Session, alert: Alert, src_ip: str) -> Incident:
    """Finds an open incident for (src_ip, technique) within the correlation
    window, or opens a new one. Always attaches `alert` to the returned
    incident."""
    technique_id = CLASS_TECHNIQUE_MAP.get(alert.predicted_class, "")
    window_start = alert.ts - CORRELATION_WINDOW

    incident = (
        db.query(Incident)
        .filter(
            Incident.src_ip == src_ip,
            Incident.technique == technique_id,
            Incident.status == "open",
            Incident.ts_start >= window_start,
        )
        .order_by(Incident.ts_start.desc())
        .first()
    )

    if incident is None:
        incident = Incident(
            ts_start=alert.ts,
            ts_end=alert.ts,
            technique=technique_id,
            src_ip=src_ip,
            risk_score=0.0,  # xpe.create_action raises this to the worst alert seen so far
            status="open",
        )
        db.add(incident)
        db.flush()
    else:
        incident.ts_end = alert.ts

    db.add(IncidentAlert(incident_id=incident.id, alert_id=alert.id))
    db.flush()
    return incident


def correlation_weight(db: Session, incident: Incident) -> float:
    """Feeds the risk score's correlation term (IPS.md §3 / EXPLAINABLE_AI.md
    §3.1): a burst of alerts from one host is riskier than an isolated one.
    Normalized to [0,1]; documented, simple mapping — 1 alert (no
    correlation signal yet) -> 0.0, 5+ correlated alerts -> full weight."""
    count = db.query(IncidentAlert).filter(IncidentAlert.incident_id == incident.id).count()
    return min(1.0, max(0.0, (count - 1) / 4))
