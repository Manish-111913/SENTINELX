"""Event emission hub — broadcasts over `WS /stream` (BACKEND.md §4)."""
from __future__ import annotations

import logging

from app.services.ws_manager import manager

logger = logging.getLogger("sentinelx.events")


def emit(event_type: str, payload: dict) -> None:
    """AI_CONTRACTS.md §9 WSEvent shape: {"type": str, "payload": dict}."""
    logger.info("event type=%s payload_keys=%s", event_type, sorted(payload.keys()))
    manager.broadcast({"type": event_type, "payload": payload})
