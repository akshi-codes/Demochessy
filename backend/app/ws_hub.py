from __future__ import annotations

import asyncio
import hashlib
import secrets
from dataclasses import dataclass

from fastapi import WebSocket
from pydantic import BaseModel

from app.geo import team_for_country
from app.models import OnlineCounts


@dataclass
class ClientConnection:
    websocket: WebSocket
    client_id: str
    country: str
    ip_hash: str
    can_vote: bool


def extract_client_ip(websocket: WebSocket) -> str:
    """Resolve client IP behind Cloudflare / nginx reverse proxies."""
    headers = {k.lower(): v for k, v in websocket.headers.items()}
    cf_ip = headers.get("cf-connecting-ip")
    if cf_ip and cf_ip.strip():
        return cf_ip.strip()
    forwarded = headers.get("x-forwarded-for")
    if forwarded and forwarded.strip():
        first = forwarded.split(",")[0].strip()
        if first:
            return first
    real_ip = headers.get("x-real-ip")
    if real_ip and real_ip.strip():
        return real_ip.strip()
    if websocket.client is not None and websocket.client.host:
        return websocket.client.host
    return "unknown"


class WsHub:
    """Manages active WebSocket connections, caps, timed broadcasts, and single-payload fan-out."""

    def __init__(
        self,
        max_clients_per_ip: int = 50,
        max_total_connections: int = 1500,
        send_timeout_s: float = 1.0,
    ) -> None:
        self.max_clients_per_ip = max(1, max_clients_per_ip)
        self.max_total_connections = max(1, max_total_connections)
        self.send_timeout_s = max(0.1, send_timeout_s)
        self._ip_salt = secrets.token_hex(16)
        self._connections: dict[WebSocket, ClientConnection] = {}
        self.counts_dirty: bool = False

    def hash_ip(self, raw_ip: str) -> str:
        digest = hashlib.sha256(f"{self._ip_salt}:{raw_ip}".encode("utf-8")).hexdigest()
        return digest[:16]

    def can_accept_connection(self) -> bool:
        return len(self._connections) < self.max_total_connections

    def _active_voting_clients_for_ip(self, ip_hash: str) -> set[str]:
        return {
            conn.client_id
            for conn in self._connections.values()
            if conn.ip_hash == ip_hash and conn.can_vote
        }

    def register(
        self,
        websocket: WebSocket,
        client_id: str,
        country: str,
        raw_ip: str,
    ) -> ClientConnection:
        ip_hash = self.hash_ip(raw_ip)
        voting_ids = self._active_voting_clients_for_ip(ip_hash)
        # Reconnecting clients keep their voting slot; excess distinct clients spectate.
        can_vote = client_id in voting_ids or len(voting_ids) < self.max_clients_per_ip

        conn = ClientConnection(
            websocket=websocket,
            client_id=client_id,
            country=country,
            ip_hash=ip_hash,
            can_vote=can_vote,
        )
        self._connections[websocket] = conn
        self.counts_dirty = True
        return conn

    def unregister(self, websocket: WebSocket) -> None:
        if self._connections.pop(websocket, None) is not None:
            self.counts_dirty = True

    def online_counts(self, champion_code: str) -> OnlineCounts:
        champ_ids: set[str] = set()
        world_ids: set[str] = set()
        for conn in self._connections.values():
            if team_for_country(conn.country, champion_code) == "CHAMPION":
                champ_ids.add(conn.client_id)
            else:
                world_ids.add(conn.client_id)
        return OnlineCounts(CHAMPION=len(champ_ids), WORLD=len(world_ids))

    @property
    def connection_count(self) -> int:
        return len(self._connections)

    async def _send_with_timeout(self, ws: WebSocket, payload: str) -> None:
        await asyncio.wait_for(ws.send_text(payload), timeout=self.send_timeout_s)

    async def send_personal(self, conn: ClientConnection, message: BaseModel) -> bool:
        try:
            await self._send_with_timeout(conn.websocket, message.model_dump_json())
            return True
        except Exception:
            self.unregister(conn.websocket)
            return False

    async def broadcast_model(self, message: BaseModel) -> None:
        # Serialize once for identical fan-out to every connected socket.
        payload = message.model_dump_json()
        await self.broadcast_text(payload)

    async def broadcast_text(self, payload: str) -> None:
        if not self._connections:
            return
        targets = list(self._connections.keys())
        results = await asyncio.gather(
            *(self._send_with_timeout(ws, payload) for ws in targets),
            return_exceptions=True,
        )
        for ws, result in zip(targets, results):
            if isinstance(result, BaseException):
                self.unregister(ws)
