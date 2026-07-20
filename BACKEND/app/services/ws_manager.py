"""WebSocket connection manager for `WS /stream` (BACKEND.md §4,
AI_CONTRACTS.md §9). A single process-wide manager; broadcasts are safe to
call from either the event loop thread or a worker thread (FastAPI runs sync
route handlers — where most of the pipeline lives — in a threadpool via
anyio, off the event loop)."""
from __future__ import annotations

import asyncio
import logging

from fastapi import WebSocket

logger = logging.getLogger("sentinelx.ws")


class ConnectionManager:
    def __init__(self) -> None:
        self._connections: set[WebSocket] = set()
        self._loop: asyncio.AbstractEventLoop | None = None

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections.add(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        self._connections.discard(websocket)

    async def _broadcast_async(self, message: dict) -> None:
        dead = []
        for ws in list(self._connections):
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self._connections.discard(ws)

    def broadcast(self, message: dict) -> None:
        """Fire-and-forget. No-op (logged) if no server loop is bound yet —
        e.g. tests that exercise pipeline services directly without starting
        the ASGI app."""
        if self._loop is None or self._loop.is_closed():
            return
        try:
            running_loop = asyncio.get_running_loop()
        except RuntimeError:
            running_loop = None
        try:
            if running_loop is self._loop:
                self._loop.create_task(self._broadcast_async(message))
            else:
                asyncio.run_coroutine_threadsafe(self._broadcast_async(message), self._loop)
        except RuntimeError as exc:
            logger.warning("WS broadcast skipped: %s", exc)


manager = ConnectionManager()
