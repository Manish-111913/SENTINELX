"""W4 EFM-validation study schemas — V2_AI_CONTRACTS.md W4."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class BuildStimuliRequest(BaseModel):
    n: int = 6
    planted_fraction: float = 0.5
    seed: int | None = None


class StimulusOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    alert_id: str
    attribution_json: dict
    narrative: str
    claimed_features_json: list[str]
    efm: float
    ana: float
    pc: float
    hallucination_rate: float
    planted_low_faithfulness: bool
    created_at: datetime


class ExportStimulusOut(BaseModel):
    """The blind survey pack item — no efm/ana/pc/planted flag."""

    stimulus_id: str
    attribution: dict
    narrative: str


class SubmitResponseRequest(BaseModel):
    stimulus_id: str
    participant_hash: str
    faithfulness_rating: int
    trust_rating: int


class StudyResultOut(BaseModel):
    n_stimuli: int
    n_responses: int
    spearman_rho: float | None
    p_value: float | None
    fleiss_kappa: float | None
    sensitivity: dict
    ablation_auc: dict
    points: list[dict]
