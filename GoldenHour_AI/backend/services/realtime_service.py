"""Real-time authenticated WebSocket event broadcaster (in-memory pub/sub).

Publishes scoped update pings whenever server state changes so Dispatcher,
Crew (Pilot + EMT), Hospital (SIM-A/B/C), and Admin portals refresh immediately.
Clients retain HTTP polling as an automatic fallback if a socket drops.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

from fastapi import WebSocket


@dataclass
class _ClientConn:
    ws: WebSocket
    role: str
    org_id: str
    unit_id: str | None = None
    facility_id: str | None = None


class EventBroadcaster:
    def __init__(self) -> None:
        self._conns: list[_ClientConn] = []
        self._loop: asyncio.AbstractEventLoop | None = None

    def set_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    async def connect(self, ws: WebSocket, user: dict[str, Any]) -> _ClientConn:
        await ws.accept()
        if self._loop is None:
            self._loop = asyncio.get_running_loop()
        conn = _ClientConn(
            ws=ws,
            role=str(user.get("role", "")),
            org_id=str(user.get("org_id", "")),
            unit_id=user.get("unit_id"),
            facility_id=user.get("facility_id"),
        )
        self._conns.append(conn)
        return conn

    def disconnect(self, conn: _ClientConn) -> None:
        if conn in self._conns:
            self._conns.remove(conn)

    def _allowed(self, conn: _ClientConn, event: dict[str, Any]) -> bool:
        # Strict org/role scoping on WebSocket push too (P0.3)!
        if conn.role in {"dispatcher", "admin"}:
            return True
        if conn.role == "hospital":
            target_fac = event.get("facility_id") or event.get("org_id")
            return target_fac == conn.org_id or event.get("broadcast_scope") == "all_staff"
        if conn.role in {"pilot", "emt"}:
            target_unit = event.get("unit_id")
            return target_unit is None or target_unit == conn.unit_id or event.get("broadcast_scope") == "all_staff"
        return False

    async def _broadcast_async(self, event: dict[str, Any]) -> None:
        dead: list[_ClientConn] = []
        for conn in list(self._conns):
            if not self._allowed(conn, event):
                continue
            try:
                await conn.ws.send_json(event)
            except Exception:
                dead.append(conn)
        for conn in dead:
            self.disconnect(conn)

    def publish_sync(self, event: dict[str, Any]) -> None:
        """Fire-and-forget broadcast callable from sync FastAPI route handlers."""
        if not self._conns or self._loop is None or self._loop.is_closed():
            return
        try:
            running = asyncio.get_running_loop()
        except RuntimeError:
            running = None
        if running is self._loop:
            self._loop.create_task(self._broadcast_async(event))
        else:
            asyncio.run_coroutine_threadsafe(self._broadcast_async(event), self._loop)

    @property
    def active_connections(self) -> int:
        return len(self._conns)


broadcaster = EventBroadcaster()
