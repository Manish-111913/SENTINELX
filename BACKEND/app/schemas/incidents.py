from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.schemas.alert import AlertOut


class IncidentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    ts_start: datetime
    ts_end: datetime | None
    technique: str
    src_ip: str
    risk_score: float
    status: str


class IncidentDetailOut(IncidentOut):
    alerts: list[AlertOut]
