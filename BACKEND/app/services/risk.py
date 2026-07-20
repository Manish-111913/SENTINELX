"""Transparent, admin-configurable risk score (IPS.md §3 / EXPLAINABLE_AI.md
§3.1). Deliberately interpretable — the "explainable prevention" decision must
not itself be a black box."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Alert, ThreatTechnique
from app.services.threat_map import CLASS_TECHNIQUE_MAP

# GT-4 risk bands: Low<0.3, 0.3<=Med<0.7, 0.7<=High<0.85, Critical>=0.85.
_BANDS = (
    (0.3, "Low"),
    (0.7, "Medium"),
    (0.85, "High"),
)


def risk_band(score: float) -> str:
    for upper, name in _BANDS:
        if score < upper:
            return name
    return "Critical"


def technique_severity(predicted_class: str, db: Session) -> float:
    technique_id = CLASS_TECHNIQUE_MAP.get(predicted_class)
    if technique_id is None:
        return 0.0
    technique = (
        db.query(ThreatTechnique).filter(ThreatTechnique.technique_id == technique_id).first()
    )
    return technique.severity if technique is not None else 0.0


def compute_risk(alert: Alert, db: Session, correlation_weight: float = 0.0) -> float:
    """risk = w1*confidence + w2*technique_severity + w3*asset_value +
    w4*correlation_weight (IPS.md §3). `correlation_weight` comes from
    services/correlation.py (Roadmap Sprint 5) — how many alerts are already
    grouped into this alert's incident. asset_value still has no data source
    (no asset inventory built) so it stays 0.0 — a documented simplification,
    not a fabricated signal: its weight is kept small in config.py precisely
    so an undefined 0.0 input can't swing the score.
    """
    settings = get_settings()
    confidence = alert.confidence
    severity = technique_severity(alert.predicted_class, db)
    asset_value = 0.0

    score = (
        settings.RISK_WEIGHT_CONFIDENCE * confidence
        + settings.RISK_WEIGHT_SEVERITY * severity
        + settings.RISK_WEIGHT_ASSET * asset_value
        + settings.RISK_WEIGHT_CORRELATION * correlation_weight
    )
    return max(0.0, min(1.0, score))
