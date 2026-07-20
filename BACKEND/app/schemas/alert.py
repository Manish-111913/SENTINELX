from datetime import datetime

from pydantic import BaseModel, ConfigDict


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    flow_id: str
    ts: datetime
    predicted_class: str
    confidence: float
    model_version_id: str
    threshold: float
    status: str
    severity: float
    duplicate_count: int
    # Not columns on Alert itself (DATABASE.md: alerts references the flow
    # that triggered it) — joined in from Flow so the frontend alerts table
    # (FRONTEND_UI.md S3: "src IP (mono)") doesn't need a second round-trip
    # per row.
    src_ip: str
    dst_ip: str


class AlertListOut(BaseModel):
    total: int
    items: list[AlertOut]
