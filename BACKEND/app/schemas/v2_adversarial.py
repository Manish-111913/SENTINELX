"""W1 adversarial/defense schemas — V2_AI_CONTRACTS.md W1."""
from __future__ import annotations

from pydantic import BaseModel


class TopFeatureOut(BaseModel):
    feature: str
    value: float
    contribution: float


class AttributionOut(BaseModel):
    method: str
    base_value: float
    top_features: list[TopFeatureOut]
    predicted_class: str
    model_version_id: str


class AttackConfigIn(BaseModel):
    attack_type: str  # "scaffolding" | "evasion"
    target_alert_id: str
    target_model_version_id: str | None = None
    params: dict = {}


class AttackResultOut(BaseModel):
    attack_type: str
    success: bool
    clean_attribution: AttributionOut
    attacked_attribution: AttributionOut
    clean_efm: float
    attacked_efm: float
    efm_drop: float
    attack_suspected: bool
    # Additive beyond V2_AI_CONTRACTS.md's literal shape (see service.py) —
    # the real narrative text already computed to derive the EFM scores above.
    clean_narrative: str
    attacked_narrative: str


class DefenseReportOut(BaseModel):
    ensemble_agreement: float
    stability: float
    efm: float
    attack_suspected: bool
    decision: str


class E7Metrics(BaseModel):
    n: int
    attack_success_rate: float
    attack_success_rate_with_defense: float
    avg_efm_drop: float
    efm_auc: float | None
    avg_ensemble_agreement_clean: float
    avg_ensemble_agreement_attacked: float
