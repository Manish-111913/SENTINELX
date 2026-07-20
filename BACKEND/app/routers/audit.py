"""Read-only audit trail (BACKEND.md §4 `GET /audit?filters`, SRS FR-A3:
"Immutable audit log of all actions, approvals, rollbacks, config changes.").
No write/update/delete route exists here or anywhere else for this table —
audit_logs is append-only (SRS NFR-4), written only via app.services.audit.
"""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth.deps import require_role
from app.db import get_db
from app.models import AuditLog
from app.schemas.audit import AuditLogListOut

router = APIRouter(prefix="/audit", tags=["audit"])

# SRS §4's RBAC table defines only viewer/analyst/admin/researcher — "Auditor"
# is named as a persona (§3) but never given a distinct role, so admin (the
# nearest oversight role, same pragmatic-superuser pattern as /experiments)
# is what actually gates this route today.
_AUDIT_ROLES = ("admin",)


@router.get("", response_model=AuditLogListOut)
def list_audit_logs(
    event_type: str | None = Query(None),
    entity_type: str | None = Query(None),
    entity_id: str | None = Query(None),
    actor_id: str | None = Query(None),
    from_ts: datetime | None = Query(None, alias="from"),
    to_ts: datetime | None = Query(None, alias="to"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    _user=Depends(require_role(*_AUDIT_ROLES)),
) -> AuditLogListOut:
    query = db.query(AuditLog)
    if event_type is not None:
        query = query.filter(AuditLog.event_type == event_type)
    if entity_type is not None:
        query = query.filter(AuditLog.entity_type == entity_type)
    if entity_id is not None:
        query = query.filter(AuditLog.entity_id == entity_id)
    if actor_id is not None:
        query = query.filter(AuditLog.actor_id == actor_id)
    if from_ts is not None:
        query = query.filter(AuditLog.ts >= from_ts)
    if to_ts is not None:
        query = query.filter(AuditLog.ts <= to_ts)

    total = query.count()
    items = query.order_by(AuditLog.ts.desc()).offset(offset).limit(limit).all()
    return AuditLogListOut(total=total, items=items)
