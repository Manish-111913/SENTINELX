"""Small helpers shared across v2 workstreams (currently W1 and W2) that build
real, non-fabricated input dicts for the LLM layer from an alert's actual
persisted state. Factored out once a second workstream needed the exact same
"build an action dict / retrieve techniques for this alert" logic W1's
adversarial/service.py already had.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import Action, Alert, Flow, IncidentAlert
from app.services import rag
from app.services.threat_map import CLASS_TECHNIQUE_MAP


def action_dict_for(db: Session, alert: Alert, flow: Flow) -> dict:
    """Reuses the alert's real spawned Action if one exists (matches
    production shape exactly); falls back to a documented minimal SUGGEST_ONLY
    placeholder for alerts with none — never a fabricated action_type."""
    action = (
        db.query(Action)
        .filter(Action.alert_id == alert.id)
        .order_by(Action.created_at.desc())
        .first()
    )
    if action is not None:
        return {
            "type": action.action_type,
            "target": action.target,
            "policy": {"autonomy": action.justification_json["policy"]["autonomy"]},
            "risk_band": action.justification_json.get("risk_band", "unknown"),
        }
    return {"type": "SUGGEST_ONLY", "target": flow.src_ip, "policy": {"autonomy": "suggest"}, "risk_band": "unknown"}


def correlated_alert_count(db: Session, alert: Alert) -> int:
    """Real count of OTHER alerts correlated into the same incident as this
    one (IDS.md §5 correlation engine), for the W2 Evidence Agent's
    `correlated_alerts` field."""
    link = db.query(IncidentAlert).filter(IncidentAlert.alert_id == alert.id).first()
    if link is None:
        return 0
    total = db.query(IncidentAlert).filter(IncidentAlert.incident_id == link.incident_id).count()
    return max(0, total - 1)


def techniques_for(db: Session, alert: Alert) -> list[dict]:
    technique_id = CLASS_TECHNIQUE_MAP.get(alert.predicted_class)
    if technique_id is None:
        return []
    try:
        return rag.retrieve(technique_id, alert.predicted_class, db=db)
    except Exception:
        # RAG index may not be built yet (AI_ENV_SETUP.md §5 soft-fail) — the
        # caller's downstream LLM call handles an empty techniques list.
        return []
