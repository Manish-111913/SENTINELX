from datetime import datetime

from pydantic import BaseModel, ConfigDict


class NarrativeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    alert_id: str
    action_id: str | None
    audience: str
    text: str
    claimed_features_json: list[str]
    efm_ana: float | None
    efm_pc: float | None
    efm: float | None
    flagged: bool
    llm_provider: str
    model_name: str
    created_at: datetime
    # v2 W1/W2 additive fields (V2_AI_CONTRACTS.md): absent/None on every
    # narrative the v1 pipeline ever created.
    attack_suspected: bool | None = None
    explainer_mode: str | None = None
    agent_trace_json: dict | None = None


class FeedbackRequest(BaseModel):
    feedback: str  # "faithful" | "unfaithful"


class NarrativeListOut(BaseModel):
    total: int
    items: list[NarrativeOut]
