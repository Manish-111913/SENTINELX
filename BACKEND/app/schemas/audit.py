from datetime import datetime

from pydantic import BaseModel, ConfigDict


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    ts: datetime
    actor_id: str | None
    event_type: str
    entity_type: str
    entity_id: str | None
    detail_json: dict | None


class AuditLogListOut(BaseModel):
    total: int
    items: list[AuditLogOut]
