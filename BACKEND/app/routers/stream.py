"""`WS /stream` (BACKEND.md §4): pushes new alerts, new pending actions,
applied/rolled-back events, and narrative-ready events (AI_CONTRACTS.md §9).

Browsers' native WebSocket API can't set an Authorization header, so the
access token is passed as a query param instead — same JWT, same validation
(SYSTEM_ARCHITECTURE.md §7: "server-side RBAC on every endpoint").
"""
from __future__ import annotations

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.auth.security import decode_token
from app.db import SessionLocal
from app.models import User
from app.services.ws_manager import manager

router = APIRouter()


def _authenticate(token: str | None) -> User | None:
    if not token:
        return None
    try:
        payload = decode_token(token)
    except ValueError:
        return None
    if payload.get("type") != "access":
        return None
    db = SessionLocal()
    try:
        return db.get(User, payload["sub"])
    finally:
        db.close()


@router.websocket("/stream")
async def stream(websocket: WebSocket, token: str | None = None) -> None:
    user = _authenticate(token)
    if user is None:
        await websocket.close(code=4401)
        return

    await manager.connect(websocket)
    try:
        while True:
            # Clients don't need to send anything; this just detects disconnects.
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)
