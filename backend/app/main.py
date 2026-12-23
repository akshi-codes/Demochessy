from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import re
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import ValidationError

from app.chess_eval import pick_fallback_move
from app.config import Settings, load_settings
from app.game_manager import GameManager
from app.geo import resolve_country
from app.models import (
    CastPromoVoteMessage,
    CastVoteMessage,
    DevSimToggleMessage,
    PingMessage,
    PongMessage,
)
from app.sim import DevCrowdSimulator
from app.store import StateStore
from app.ws_hub import WsHub, extract_client_ip

_CLIENT_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{8,64}$")
_LOOP_SLEEP_S = 0.05
_HEARTBEAT_INTERVAL_MS = 1000
_logger = logging.getLogger("worldboard")


def _now_ms() -> int:
    return int(time.time() * 1000)


def _normalize_client_id(raw: str | None) -> str:
    if raw and _CLIENT_ID_PATTERN.match(raw.strip()):
        return raw.strip()
    return str(uuid.uuid4())


def _is_origin_allowed(origin: str | None, allowed_origins: tuple[str, ...]) -> bool:
    if not origin:
        # Allow non-browser CLI/smoke-test clients without an Origin header.
        return True
    if "*" in allowed_origins:
        return True
    normalized = origin.rstrip("/").lower()
    return any(item.rstrip("/").lower() == normalized for item in allowed_origins)


async def _run_game_loop(
    settings: Settings,
    gm: GameManager,
    hub: WsHub,
    sim: DevCrowdSimulator,
) -> None:
    last_tick_ms = 0
    while True:
        try:
            now = _now_ms()
            if gm.phase == "VOTING":
                if gm.dev_sim_enabled and settings.allow_dev_tools:
                    sim.maybe_cast_votes(gm, now)

                if now >= gm.turn_ends_at_ms:
                    fallback_move = None
                    if not gm.has_votes:
                        board_copy = gm.board.copy(stack=True)
                        fallback_move = await asyncio.to_thread(pick_fallback_move, board_copy)
                    resolution = gm.execute_turn(now_ms=now, fallback_move=fallback_move)
                    sim.reset_turn()
                    await hub.broadcast_model(resolution.move_executed)
                    if resolution.game_over is not None:
                        await hub.broadcast_model(resolution.game_over)
                    last_tick_ms = now
                    hub.counts_dirty = False
                    await asyncio.sleep(_LOOP_SLEEP_S)
                    continue

                dirty = gm.votes_dirty or hub.counts_dirty
                elapsed = now - last_tick_ms
                if (dirty and elapsed >= settings.tick_interval_ms) or elapsed >= _HEARTBEAT_INTERVAL_MS:
                    counts = hub.online_counts(gm.champion_code)
                    hub.counts_dirty = False
                    tick = gm.build_vote_tick(online_counts=counts, now_ms=now)
                    await hub.broadcast_model(tick)
                    last_tick_ms = now

            elif gm.phase == "COOLDOWN":
                if now >= gm.turn_ends_at_ms:
                    started = gm.start_next_match(now_ms=now)
                    sim.reset_turn()
                    await hub.broadcast_model(started)
                    last_tick_ms = now
                    hub.counts_dirty = False

        except asyncio.CancelledError:
            raise
        except Exception:
            # Keep the authoritative loop alive even if an unexpected error occurs on one tick.
            _logger.exception("Unhandled error in WorldBoard game loop tick")

        await asyncio.sleep(_LOOP_SLEEP_S)


def create_app(
    settings: Settings | None = None,
    store: StateStore | None = None,
    game_manager: GameManager | None = None,
) -> FastAPI:
    cfg = settings if settings is not None else load_settings()
    state_store = store if store is not None else StateStore(
        cfg.data_dir,
        initial_champion_country=cfg.initial_champion_country,
    )
    gm = game_manager if game_manager is not None else GameManager(settings=cfg, store=state_store)
    hub = WsHub(max_clients_per_ip=cfg.max_clients_per_ip)
    sim = DevCrowdSimulator()

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        loop_task = asyncio.create_task(_run_game_loop(cfg, gm, hub, sim))
        try:
            yield
        finally:
            loop_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await loop_task

    app = FastAPI(
        title="WorldBoard API",
        version="0.2.0",
        lifespan=lifespan,
    )
    app.state.settings = cfg
    app.state.game_manager = gm
    app.state.ws_hub = hub
    app.state.sim = sim

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(cfg.allowed_origins),
        allow_credentials=True,
        allow_methods=["GET", "OPTIONS"],
        allow_headers=["*"],
    )

    @app.get("/health")
    async def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "game_id": gm.game_id,
            "phase": gm.phase,
            "ply": gm.ply,
            "champion": gm.champion_code,
            "connections": hub.connection_count,
        }

    @app.get("/api/state")
    async def api_state() -> dict[str, Any]:
        now = _now_ms()
        counts = hub.online_counts(gm.champion_code)
        candidates = gm.get_candidates()
        return {
            "game_id": gm.game_id,
            "phase": gm.phase,
            "ply": gm.ply,
            "fen": gm.board.fen(),
            "turn": gm.active_team(),
            "champion": gm.champion_info().model_dump(),
            "series": gm.state.series.model_dump(),
            "server_now_ms": now,
            "turn_ends_at_ms": gm.turn_ends_at_ms,
            "eval_score": gm.eval_score,
            "online_counts": counts.model_dump(),
            "is_dead_heat": gm.is_dead_heat(now_ms=now, candidates=candidates),
            "candidates": [c.model_dump() for c in candidates],
            "last_move": gm.last_move.model_dump() if gm.last_move is not None else None,
            "dev_sim_enabled": gm.dev_sim_enabled,
        }

    @app.websocket("/ws")
    async def websocket_endpoint(
        websocket: WebSocket,
        client_id: str | None = Query(default=None),
        country: str | None = Query(default=None),
    ) -> None:
        origin = websocket.headers.get("origin")
        if not _is_origin_allowed(origin, cfg.allowed_origins):
            await websocket.close(code=1008)
            return

        await websocket.accept()
        resolved_client_id = _normalize_client_id(client_id)
        resolved_country = resolve_country(
            websocket.headers,
            query_country=country,
            allow_override=cfg.allow_country_override,
        )
        raw_ip = extract_client_ip(websocket)
        conn = hub.register(
            websocket=websocket,
            client_id=resolved_client_id,
            country=resolved_country,
            raw_ip=raw_ip,
        )

        sync = gm.build_state_sync(
            client_id=conn.client_id,
            country=conn.country,
            can_vote=conn.can_vote,
            online_counts=hub.online_counts(gm.champion_code),
            now_ms=_now_ms(),
        )
        await hub.send_personal(conn, sync)

        try:
            while True:
                raw_text = await websocket.receive_text()
                try:
                    data = json.loads(raw_text)
                except ValueError:
                    continue
                if not isinstance(data, dict):
                    continue
                msg_type = data.get("type")

                if msg_type == "cast_vote":
                    try:
                        msg = CastVoteMessage.model_validate(data)
                    except ValidationError:
                        continue
                    gm.cast_vote(
                        client_id=conn.client_id,
                        country=conn.country,
                        ply=msg.ply,
                        uci=msg.uci,
                        can_vote=conn.can_vote,
                        now_ms=_now_ms(),
                    )
                elif msg_type == "cast_promo_vote":
                    try:
                        msg = CastPromoVoteMessage.model_validate(data)
                    except ValidationError:
                        continue
                    gm.cast_promo_vote(
                        client_id=conn.client_id,
                        country=conn.country,
                        piece=msg.piece,
                        can_vote=conn.can_vote,
                        now_ms=_now_ms(),
                    )
                elif msg_type == "ping":
                    try:
                        msg = PingMessage.model_validate(data)
                    except ValidationError:
                        continue
                    await hub.send_personal(
                        conn,
                        PongMessage(client_ts_ms=msg.client_ts_ms, server_now_ms=_now_ms()),
                    )
                elif msg_type == "dev_sim_toggle":
                    if not cfg.allow_dev_tools:
                        continue
                    try:
                        msg = DevSimToggleMessage.model_validate(data)
                    except ValidationError:
                        continue
                    gm.set_dev_sim(msg.enabled)
                    if not msg.enabled:
                        sim.reset_turn()
        except WebSocketDisconnect:
            pass
        finally:
            hub.unregister(websocket)

    return app


app = create_app()
