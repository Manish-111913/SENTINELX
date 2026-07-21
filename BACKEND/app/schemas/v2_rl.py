"""W5 explainable-RL schemas — V2_AI_CONTRACTS.md W5."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class TrainRequest(BaseModel):
    seeds: list[int] | None = None
    total_timesteps: int | None = None
    w_c: float = 1.0
    w_d: float = 0.6
    w_f: float = 1.0
    w_l: float = 0.2


class RLCheckpointOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    version: str
    reward_config_json: dict
    metrics_json: dict
    created_at: datetime


class PolicyComparisonOut(BaseModel):
    alert_id: str
    risk_score: float
    risk_band: str
    static_action_type: str
    rl_action_type: str
    rl_reason: dict
    uncertainty: float
    deferred_to_human: bool
    safe_mode_overrode_rl: bool
    checkpoint_version: str
