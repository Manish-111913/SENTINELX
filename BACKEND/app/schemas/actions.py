from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ActionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    alert_id: str
    incident_id: str | None
    policy_id: str | None
    action_type: str
    target: str
    risk_score: float
    status: str
    justification_json: dict
    created_at: datetime
    applied_at: datetime | None


class ActionListOut(BaseModel):
    total: int
    items: list[ActionOut]


class ManualActionRequest(BaseModel):
    alert_id: str
    action_type: str


class RejectRequest(BaseModel):
    reason: str | None = None
