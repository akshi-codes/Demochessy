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

from fastapi import FastAPI, HTTPException, Query, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ValidationError

from app.bot_worker import BotExecutor
from app.config import Settings, load_settings, validate_startup_settings
from app.game_manager import GameManager
from app.geo import resolve_country
from app.models import (
    CastPromoVoteMessage,
    CastVoteMessage,
    DevSimToggleMessage,
    PingMessage,
    PongMessage,
)
from app.security import (
    SlidingWindowLimiter,
    mint_session_token,
    verify_session_token,
    verify_turnstile_token,
)
from app.sim import DevCrowdSimulator
from app.store import StateStore
from app.ws_hub import WsHub, extract_client_ip, extract_ip_from_headers

_CLIENT_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{8,64}$")
_LOOP_SLEEP_S = 0.05
_HEARTBEAT_INTERVAL_MS = 1000
_LOOP_STALE_MS = 10_000
_logger = logging.getLogger("demochessy")


class SessionRequest(BaseModel):
    turnstile_token: str = ""
    client_id: str | None = None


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
    bot: BotExecutor,
    heartbeat_box: dict[str, int],
) -> None:
    last_tick_ms = 0
    while True:
        try:
            now = _now_ms()
            heartbeat_box["last_loop_ms"] = now
            if gm.phase == "VOTING":
                if gm.dev_sim_enabled and settings.allow_dev_tools:
                    sim.maybe_cast_votes(gm, now)

                if now >= gm.turn_ends_at_ms:
                    fallback_move = None
                    if not gm.has_votes:
                        fallback_move = await bot.pick_move(
                            gm.board.copy(stack=True),
                            timeout_s=settings.bot_timeout_s,
                        )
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
            _logger.exception("Unhandled error in Demochessy game loop tick")

        await asyncio.sleep(_LOOP_SLEEP_S)


def create_app(
    settings: Settings | None = None,
    store: StateStore | None = None,
    game_manager: GameManager | None = None,
    use_process_pool: bool = True,
    validate_config: bool = True,
) -> FastAPI:
    cfg = settings if settings is not None else load_settings()

    state_store = store if store is not None else StateStore(
        cfg.data_dir,
        initial_champion_country=cfg.initial_champion_country,
    )
    gm = game_manager if game_manager is not None else GameManager(settings=cfg, store=state_store)
    hub = WsHub(
        max_clients_per_ip=cfg.max_clients_per_ip,
        max_sockets_per_client=cfg.max_sockets_per_client,
        max_sockets_per_ip=cfg.max_sockets_per_ip,
        max_total_connections=cfg.max_total_connections,
        send_timeout_s=cfg.ws_send_timeout_s,
    )
    sim = DevCrowdSimulator()
    bot = BotExecutor(
        use_process_pool=use_process_pool,
        bot_elo=cfg.bot_elo,
        stockfish_path=cfg.stockfish_path,
    )
    session_limiter = SlidingWindowLimiter(limit=cfg.session_rate_limit_per_min, window_s=60.0)
    heartbeat_box: dict[str, int] = {"last_loop_ms": _now_ms()}
    pending_by_ip: dict[str, int] = {}

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        if validate_config:
            validate_startup_settings(cfg)
        heartbeat_box["last_loop_ms"] = _now_ms()
        loop_task = asyncio.create_task(_run_game_loop(cfg, gm, hub, sim, bot, heartbeat_box))
        try:
            yield
        finally:
            loop_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await loop_task
            bot.shutdown()

    app = FastAPI(
        title="Demochessy API",
        version="1.0.0",
        lifespan=lifespan,
        docs_url="/docs" if cfg.allow_dev_tools else None,
        redoc_url="/redoc" if cfg.allow_dev_tools else None,
        openapi_url="/openapi.json" if cfg.allow_dev_tools else None,
    )
    app.state.settings = cfg
    app.state.game_manager = gm
    app.state.ws_hub = hub
    app.state.sim = sim
    app.state.bot = bot

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(cfg.allowed_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )

    @app.get("/health")
    async def health(response: Response) -> dict[str, Any]:
        loop_age_ms = max(0, _now_ms() - heartbeat_box["last_loop_ms"])
        loop_ok = loop_age_ms <= _LOOP_STALE_MS
        if not loop_ok:
            response.status_code = 503
        return {
            "status": "ok" if loop_ok else "degraded",
            "loop_ok": loop_ok,
            "loop_age_ms": loop_age_ms,
            "game_id": gm.game_id,
            "phase": gm.phase,
            "ply": gm.ply,
            "champion": gm.champion_code,
            "connections": hub.connection_count,
            "max_connections": cfg.max_total_connections,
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
            "leaderboard": [entry.model_dump() for entry in gm.get_leaderboard(limit=3)],
            "server_now_ms": now,
            "turn_ends_at_ms": gm.turn_ends_at_ms,
            "eval_score": gm.eval_score,
            "online_counts": counts.model_dump(),
            "is_dead_heat": gm.is_dead_heat(now_ms=now, candidates=candidates),
            "candidates": [c.model_dump() for c in candidates],
            "last_move": gm.last_move.model_dump() if gm.last_move is not None else None,
            "dev_sim_enabled": gm.dev_sim_enabled,
        }

    @app.post("/api/session")
    async def create_session(payload: SessionRequest, request: Request) -> dict[str, Any]:
        fallback = request.client.host if request.client is not None else None
        raw_ip = extract_ip_from_headers(
            request.headers,
            fallback_host=fallback,
            cf_only=cfg.trust_cf_headers_only,
        )
        ip_hash = hub.hash_ip(raw_ip)
        if not session_limiter.allow(ip_hash):
            raise HTTPException(status_code=429, detail="Too many session requests.")

        if cfg.turnstile_enabled:
            ok = await verify_turnstile_token(
                secret_key=cfg.turnstile_secret_key,
                token=payload.turnstile_token,
                remote_ip=raw_ip,
                expected_hostname=cfg.turnstile_expected_hostname,
                expected_action=cfg.turnstile_expected_action,
            )
            if not ok:
                raise HTTPException(status_code=403, detail="Bot verification failed.")

        client_id = _normalize_client_id(payload.client_id)
        token = mint_session_token(
            secret=cfg.session_secret,
            client_id=client_id,
            ttl_seconds=cfg.session_ttl_seconds,
        )
        return {
            "token": token,
            "client_id": client_id,
            "expires_in": cfg.session_ttl_seconds,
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

        raw_ip = extract_client_ip(websocket, cf_only=cfg.trust_cf_headers_only)
        tentative_client_id = _normalize_client_id(client_id)

        # Check global capacity; accept first, send room_full notice, then close 1013 so browsers always see both.
        if not hub.can_accept_connection():
            await websocket.accept()
            with contextlib.suppress(Exception):
                await websocket.send_text(
                    '{"type":"room_full","message":"The room is full, please try again shortly"}'
                )
            await websocket.close(code=1013, reason="room_full")
            return
        ip_hash_pre = hub.hash_ip(raw_ip)
        if hub.sockets_for_ip(ip_hash_pre) + pending_by_ip.get(ip_hash_pre, 0) >= cfg.max_sockets_per_ip:
            await websocket.close(code=1008)
            return

        pending_by_ip[ip_hash_pre] = pending_by_ip.get(ip_hash_pre, 0) + 1
        conn = None
        try:
            await websocket.accept()
            frame_limiter = SlidingWindowLimiter(limit=cfg.ws_frame_rate_limit_per_sec, window_s=1.0)

            # First-message token auth (keeps tokens out of URLs and access logs).
            verified_client_id: str | None = None
            if cfg.turnstile_enabled:
                try:
                    auth_raw = await asyncio.wait_for(
                        websocket.receive_text(),
                        timeout=cfg.ws_auth_timeout_s,
                    )
                except (asyncio.TimeoutError, WebSocketDisconnect):
                    with contextlib.suppress(Exception):
                        await websocket.close(code=1008)
                    return

                if len(auth_raw.encode("utf-8")) > cfg.ws_max_size:
                    await websocket.close(code=1009)
                    return
                try:
                    auth_data = json.loads(auth_raw)
                except ValueError:
                    await websocket.close(code=1008)
                    return
                if not isinstance(auth_data, dict) or auth_data.get("type") != "auth":
                    await websocket.close(code=1008)
                    return
                raw_token = auth_data.get("token")
                verified_client_id = verify_session_token(
                    cfg.session_secret,
                    raw_token if isinstance(raw_token, str) else None,
                )
                if verified_client_id is None:
                    await websocket.close(code=1008)
                    return

            resolved_client_id = verified_client_id or tentative_client_id
            limit_code = hub.check_socket_limits(resolved_client_id, raw_ip)
            if limit_code is not None:
                await websocket.close(code=limit_code)
                return

            resolved_country = resolve_country(
                websocket.headers,
                query_country=country,
                allow_override=cfg.allow_country_override,
                cf_only=cfg.trust_cf_headers_only,
            )
            conn = hub.register(
                websocket=websocket,
                client_id=resolved_client_id,
                country=resolved_country,
                raw_ip=raw_ip,
            )
        finally:
            remaining = pending_by_ip.get(ip_hash_pre, 1) - 1
            if remaining <= 0:
                pending_by_ip.pop(ip_hash_pre, None)
            else:
                pending_by_ip[ip_hash_pre] = remaining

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
                if len(raw_text.encode("utf-8")) > cfg.ws_max_size:
                    await websocket.close(code=1009)
                    return
                if not frame_limiter.allow(conn.client_id):
                    await websocket.close(code=1008)
                    return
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
                        ip_hash=conn.ip_hash,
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
                        ip_hash=conn.ip_hash,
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


def _create_default_app() -> FastAPI:
    return create_app()


app = _create_default_app()
