from sqlalchemy.orm import Session

from app.models import AuditLog

# Append-only: no update/delete route exists or should ever be added for this table (SRS NFR-4).


def log_event(
    db: Session,
    *,
    actor_id: str | None,
    event_type: str,
    entity_type: str,
    entity_id: str | None = None,
    detail: dict | None = None,
) -> AuditLog:
    """Flushes (not commits) so the entry gets its id/ts and can be returned
    immediately, but joins whichever transaction the caller is already in
    (every call site here sits inside a state change that commits itself
    right after) — the audit entry and the state change it records land or
    roll back together, never a torn "logged but didn't happen" state."""
    entry = AuditLog(
        actor_id=actor_id,
        event_type=event_type,
        entity_type=entity_type,
        entity_id=entity_id,
        detail_json=detail,
    )
    db.add(entry)
    db.flush()
    return entry
