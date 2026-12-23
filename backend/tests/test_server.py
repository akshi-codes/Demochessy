from __future__ import annotations

import asyncio
import time
from pathlib import Path
from unittest.mock import AsyncMock, patch

import chess
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.bot_worker import BotExecutor
from app.config import Settings
from app.main import create_app
from app.security import mint_session_token, verify_session_token
from app.store import StateStore
from app.ws_hub import WsHub


def make_app(
    tmp_path: Path,
    turn_seconds: float = 10.0,
    allow_country_override: bool = True,
    allow_dev_tools: bool = True,
    max_clients_per_ip: int = 50,
    max_total_connections: int = 1500,
    turnstile_secret_key: str = "",
    allowed_origins: tuple[str, ...] = ("http://localhost:5173",),
):
    settings = Settings(
        turn_seconds=turn_seconds,
        cooldown_seconds=0.5,
        initial_champion_country="IN",
        tick_interval_ms=80,
        allow_country_override=allow_country_override,
        allow_dev_tools=allow_dev_tools,
        max_clients_per_ip=max_clients_per_ip,
        max_total_connections=max_total_connections,
        turnstile_secret_key=turnstile_secret_key,
        session_secret="test-session-secret-key",
        allowed_origins=allowed_origins,
        data_dir=tmp_path,
    )
    store = StateStore(tmp_path, initial_champion_country="IN")
    return create_app(settings=settings, store=store, use_process_pool=False)


def _receive_until_type(ws, target_type: str, max_frames: int = 20) -> dict:
    for _ in range(max_frames):
        frame = ws.receive_json()
        if frame.get("type") == target_type:
            return frame
    raise AssertionError(f"Did not receive {target_type!r} within {max_frames} frames.")


def test_health_and_api_state(tmp_path: Path) -> None:
    app = make_app(tmp_path)
    with TestClient(app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"
        assert health.json()["champion"] == "IN"

        state = client.get("/api/state")
        assert state.status_code == 200
        body = state.json()
        assert body["game_id"] == "WB-001"
        assert body["turn"] == "CHAMPION"
        assert "you" not in body


def test_ws_country_override_ping_and_vote_tick(tmp_path: Path) -> None:
    app = make_app(tmp_path, allow_country_override=True)
    with TestClient(app) as client:
        with client.websocket_connect("/ws?client_id=client-in-001&country=IN") as ws:
            sync = ws.receive_json()
            assert sync["type"] == "state_sync"
            assert sync["you"]["country"] == "IN"
            assert sync["you"]["team"] == "CHAMPION"
            assert sync["you"]["can_vote"] is True

            ws.send_json({"type": "ping", "client_ts_ms": 12345})
            pong = _receive_until_type(ws, "pong")
            assert pong["client_ts_ms"] == 12345
            assert isinstance(pong["server_now_ms"], int)

            # Stale ply is silently dropped.
            ws.send_json({"type": "cast_vote", "ply": 99, "uci": "e2e4"})
            # Valid vote shows up in next vote_tick.
            ws.send_json({"type": "cast_vote", "ply": 0, "uci": "e2e4"})
            ws.send_json({"type": "not_valid_json_type"})

            tick = _receive_until_type(ws, "vote_tick")
            assert tick["total_votes"] == 1
            assert tick["candidates"][0]["uci"] == "e2e4"
            assert tick["candidates"][0]["san"] == "e4"


def test_ws_country_override_disabled_respects_cf_header(tmp_path: Path) -> None:
    app = make_app(tmp_path, allow_country_override=False)
    with TestClient(app) as client:
        with client.websocket_connect(
            "/ws?client_id=client-br-001&country=IN",
            headers={"CF-IPCountry": "BR"},
        ) as ws:
            sync = ws.receive_json()
            assert sync["you"]["country"] == "BR"
            assert sync["you"]["team"] == "WORLD"


def test_ws_origin_check_rejects_disallowed_origin(tmp_path: Path) -> None:
    app = make_app(tmp_path, allowed_origins=("http://localhost:5173",))
    with TestClient(app) as client:
        try:
            with client.websocket_connect(
                "/ws?client_id=evil-0001",
                headers={"Origin": "https://evil.example"},
            ) as ws:
                ws.receive_json()
            raise AssertionError("Expected disallowed Origin to be rejected.")
        except WebSocketDisconnect as exc:
            assert exc.code == 1008


def test_ws_dev_sim_gate(tmp_path: Path) -> None:
    app_prod = make_app(tmp_path / "prod", allow_dev_tools=False)
    with TestClient(app_prod) as client:
        with client.websocket_connect("/ws?client_id=client-prod-1&country=IN") as ws:
            ws.receive_json()
            ws.send_json({"type": "dev_sim_toggle", "enabled": True})
            tick = _receive_until_type(ws, "vote_tick")
            assert tick["dev_sim_enabled"] is False

    app_dev = make_app(tmp_path / "dev", allow_dev_tools=True)
    with TestClient(app_dev) as client:
        with client.websocket_connect("/ws?client_id=client-dev-1&country=IN") as ws:
            ws.receive_json()
            ws.send_json({"type": "dev_sim_toggle", "enabled": True})
            deadline = time.monotonic() + 2.0
            saw_sim = False
            while time.monotonic() < deadline:
                tick = _receive_until_type(ws, "vote_tick")
                if tick["dev_sim_enabled"] and tick["total_votes"] > 0:
                    saw_sim = True
                    break
            assert saw_sim is True


def test_ws_per_ip_soft_cap_allows_reconnect_and_limits_new_clients(tmp_path: Path) -> None:
    app = make_app(tmp_path, max_clients_per_ip=2)
    with TestClient(app) as client:
        with (
            client.websocket_connect("/ws?client_id=ip-client-01&country=IN") as ws1,
            client.websocket_connect("/ws?client_id=ip-client-02&country=IN") as ws2,
            client.websocket_connect("/ws?client_id=ip-client-03&country=IN") as ws3,
        ):
            assert ws1.receive_json()["you"]["can_vote"] is True
            assert ws2.receive_json()["you"]["can_vote"] is True
            assert ws3.receive_json()["you"]["can_vote"] is False

            # Existing voting client opening a second tab keeps its voting slot.
            with client.websocket_connect("/ws?client_id=ip-client-01&country=IN") as ws1_tab2:
                assert ws1_tab2.receive_json()["you"]["can_vote"] is True


def test_ws_turn_rollover_human_and_bot_fallback(tmp_path: Path) -> None:
    app = make_app(tmp_path, turn_seconds=0.6)
    with TestClient(app) as client:
        with client.websocket_connect("/ws?client_id=client-roll-1&country=IN") as ws:
            sync = ws.receive_json()
            assert sync["ply"] == 0

            # Turn 1: human votes e4.
            ws.send_json({"type": "cast_vote", "ply": 0, "uci": "e2e4"})
            move1 = _receive_until_type(ws, "move_executed", max_frames=40)
            assert move1["ply"] == 1
            assert move1["move_uci"] == "e2e4"
            assert move1["was_bot_fallback"] is False
            assert move1["next_turn"] == "WORLD"

            # Turn 2: zero votes -> Auto-Pilot fallback executes.
            move2 = _receive_until_type(ws, "move_executed", max_frames=40)
            assert move2["ply"] == 2
            assert move2["by_team"] == "WORLD"
            assert move2["was_bot_fallback"] is True
            assert move2["next_turn"] == "CHAMPION"


def test_prod_disables_docs_and_enforces_max_total_connections(tmp_path: Path) -> None:
    app = make_app(tmp_path, allow_dev_tools=False, max_total_connections=1)
    with TestClient(app) as client:
        assert client.get("/docs").status_code == 404
        assert client.get("/redoc").status_code == 404
        assert client.get("/openapi.json").status_code == 404

        with client.websocket_connect("/ws?client_id=cap-client-01&country=IN") as ws1:
            assert ws1.receive_json()["type"] == "state_sync"
            try:
                with client.websocket_connect("/ws?client_id=cap-client-02&country=US") as ws2:
                    ws2.receive_json()
                raise AssertionError("Expected 2nd connection to be rejected with 1013.")
            except WebSocketDisconnect as exc:
                assert exc.code == 1013


def test_turnstile_session_gate_and_hmac_token(tmp_path: Path) -> None:
    token = mint_session_token("my-secret", "cid-abc-123", ttl_seconds=60, now_s=1000)
    assert verify_session_token("my-secret", token, now_s=1020) == "cid-abc-123"
    assert verify_session_token("wrong-secret", token, now_s=1020) is None
    assert verify_session_token("my-secret", token, now_s=1200) is None

    app = make_app(tmp_path, turnstile_secret_key="cf-secret")
    with TestClient(app) as client:
        # Missing/invalid token cannot open /ws.
        try:
            with client.websocket_connect("/ws?client_id=no-token-01") as ws:
                ws.receive_json()
            raise AssertionError("Expected missing token to be rejected.")
        except WebSocketDisconnect as exc:
            assert exc.code == 1008

        # Failed Turnstile verify returns 403.
        with patch("app.main.verify_turnstile_token", new=AsyncMock(return_value=False)):
            bad = client.post("/api/session", json={"turnstile_token": "bad"})
            assert bad.status_code == 403

        # Successful Turnstile verify mints token accepted by /ws.
        with patch("app.main.verify_turnstile_token", new=AsyncMock(return_value=True)):
            good = client.post(
                "/api/session",
                json={"turnstile_token": "ok", "client_id": "verified-user-1"},
            )
            assert good.status_code == 200
            signed = good.json()["token"]

        with client.websocket_connect(f"/ws?token={signed}&country=IN") as ws:
            sync = ws.receive_json()
            assert sync["you"]["client_id"] == "verified-user-1"


async def test_ws_hub_evicts_slow_socket_without_blocking_fast() -> None:
    class FakeWs:
        def __init__(self, delay_s: float) -> None:
            self.delay_s = delay_s
            self.headers: dict[str, str] = {}
            self.sent: list[str] = []

        async def send_text(self, payload: str) -> None:
            await asyncio.sleep(self.delay_s)
            self.sent.append(payload)

    hub = WsHub(max_clients_per_ip=50, max_total_connections=10, send_timeout_s=0.1)
    fast = FakeWs(delay_s=0.0)
    slow = FakeWs(delay_s=0.5)
    hub.register(fast, "fast-1", "IN", "1.2.3.4")  # type: ignore[arg-type]
    hub.register(slow, "slow-1", "US", "1.2.3.5")  # type: ignore[arg-type]

    t0 = time.monotonic()
    await hub.broadcast_text('{"type":"vote_tick"}')
    elapsed = time.monotonic() - t0

    assert elapsed < 0.35
    assert fast.sent == ['{"type":"vote_tick"}']
    assert hub.connection_count == 1


async def test_bot_executor_process_pool_returns_legal_move() -> None:
    board = chess.Board()
    for uci in ("g1f3", "g8f6", "f3g1", "f6g8"):
        board.push(chess.Move.from_uci(uci))

    executor = BotExecutor(use_process_pool=True)
    try:
        move = await executor.pick_move(board, timeout_s=1.2)
        assert move in board.legal_moves
    finally:
        executor.shutdown()
