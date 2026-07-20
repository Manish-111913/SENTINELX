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


class FeedbackRequest(BaseModel):
    feedback: str  # "faithful" | "unfaithful"


class NarrativeListOut(BaseModel):
    total: int
    items: list[NarrativeOut]
