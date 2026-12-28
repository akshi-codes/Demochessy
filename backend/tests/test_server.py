from __future__ import annotations

import asyncio
import logging
import time
from pathlib import Path
from unittest.mock import AsyncMock, patch

import chess
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.bot_worker import BotExecutor, _StockfishRunner, _instant_safe_move
from app.config import Settings, load_settings, validate_startup_settings
from app.geo import resolve_country
from app.main import create_app
from app.security import (
    mint_session_token,
    normalize_ip_bucket,
    verify_session_token,
    verify_turnstile_token,
)
from app.store import StateStore
from app.ws_hub import WsHub, extract_ip_from_headers


def make_app(
    tmp_path: Path,
    turn_seconds: float = 10.0,
    allow_country_override: bool = True,
    allow_dev_tools: bool = True,
    trust_cf_headers_only: bool = False,
    max_clients_per_ip: int = 50,
    max_sockets_per_client: int = 5,
    max_sockets_per_ip: int = 200,
    max_total_connections: int = 1500,
    ws_max_size: int = 4096,
    ws_frame_rate_limit_per_sec: int = 20,
    ws_auth_timeout_s: float = 5.0,
    turnstile_secret_key: str = "",
    allowed_origins: tuple[str, ...] = ("http://localhost:5173",),
):
    settings = Settings(
        app_env="test",
        turn_seconds=turn_seconds,
        cooldown_seconds=0.5,
        initial_champion_country="IN",
        tick_interval_ms=80,
        allow_country_override=allow_country_override,
        allow_dev_tools=allow_dev_tools,
        trust_cf_headers_only=trust_cf_headers_only,
        max_clients_per_ip=max_clients_per_ip,
        max_sockets_per_client=max_sockets_per_client,
        max_sockets_per_ip=max_sockets_per_ip,
        max_total_connections=max_total_connections,
        ws_max_size=ws_max_size,
        ws_frame_rate_limit_per_sec=ws_frame_rate_limit_per_sec,
        ws_auth_timeout_s=ws_auth_timeout_s,
        turnstile_secret_key=turnstile_secret_key,
        session_secret="test-session-secret-key-at-least-32-chars",
        session_secret_configured=True,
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
        assert health.json()["loop_ok"] is True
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
            # Server accepts first, sends room_full notice, then closes 1013 so browsers always see both.
            with client.websocket_connect("/ws?client_id=cap-client-02&country=US") as ws2:
                notice = ws2.receive_json()
                assert notice["type"] == "room_full"
                assert "full" in notice["message"].lower()
                with pytest.raises(WebSocketDisconnect) as exc_info:
                    ws2.receive_json()
                assert exc_info.value.code == 1013


def test_turnstile_session_gate_and_first_message_auth(tmp_path: Path, caplog) -> None:
    caplog.set_level(logging.INFO)
    token = mint_session_token("my-secret", "cid-abc-123", ttl_seconds=60, now_s=1000)
    assert verify_session_token("my-secret", token, now_s=1020) == "cid-abc-123"
    assert verify_session_token("wrong-secret", token, now_s=1020) is None
    assert verify_session_token("my-secret", token, now_s=1200) is None

    app = make_app(tmp_path, turnstile_secret_key="cf-secret", ws_auth_timeout_s=0.5)
    with TestClient(app) as client:
        # Wrong first message is rejected.
        with client.websocket_connect("/ws?client_id=no-token-01") as ws:
            ws.send_json({"type": "cast_vote", "ply": 0, "uci": "e2e4"})
            with pytest.raises(WebSocketDisconnect) as exc_info:
                ws.receive_json()
            assert exc_info.value.code == 1008

        # Failed Turnstile verify returns 403.
        with patch("app.main.verify_turnstile_token", new=AsyncMock(return_value=False)):
            bad = client.post("/api/session", json={"turnstile_token": "bad"})
            assert bad.status_code == 403

        # Successful Turnstile verify mints token accepted as first WS message (never in URL).
        with patch("app.main.verify_turnstile_token", new=AsyncMock(return_value=True)):
            good = client.post(
                "/api/session",
                json={"turnstile_token": "ok", "client_id": "verified-user-1"},
            )
            assert good.status_code == 200
            signed = good.json()["token"]

        with client.websocket_connect("/ws?country=IN") as ws:
            ws.send_json({"type": "auth", "token": signed})
            sync = ws.receive_json()
            assert sync["you"]["client_id"] == "verified-user-1"

        # Ensure the signed token never appeared in any captured log record.
        assert signed not in caplog.text


async def test_turnstile_verify_checks_hostname_and_action() -> None:
    class FakeResp:
        def __init__(self, body: dict) -> None:
            self._body = body

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return self._body

    class FakeClient:
        def __init__(self, body: dict) -> None:
            self._body = body

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, *args, **kwargs):
            return FakeResp(self._body)

    with patch(
        "app.security.httpx.AsyncClient",
        return_value=FakeClient({"success": True, "hostname": "demochessy.akshayshet.in", "action": "session"}),
    ):
        assert await verify_turnstile_token(
            "real-secret",
            "tok",
            expected_hostname="demochessy.akshayshet.in",
            expected_action="session",
        ) is True
        assert await verify_turnstile_token(
            "real-secret",
            "tok",
            expected_hostname="evil.example",
        ) is False
        assert await verify_turnstile_token(
            "real-secret",
            "tok",
            expected_action="other",
        ) is False


def test_ipv6_slash64_bucket_and_cf_only_headers() -> None:
    assert normalize_ip_bucket("2001:db8:abcd:0012::1") == normalize_ip_bucket("2001:db8:abcd:0012:ffff::99")
    assert normalize_ip_bucket("2001:db8:abcd:0012::1") != normalize_ip_bucket("2001:db8:abcd:0013::1")
    assert normalize_ip_bucket("::ffff:203.0.113.5") == "203.0.113.5"

    spoofed = {
        "X-Forwarded-For": "1.1.1.1",
        "X-Real-IP": "2.2.2.2",
        "X-Country-Code": "US",
        "X-Vercel-IP-Country": "BR",
    }
    assert extract_ip_from_headers(spoofed, fallback_host="3.3.3.3", cf_only=True) == "unknown"
    assert extract_ip_from_headers({**spoofed, "CF-Connecting-IP": "4.4.4.4"}, cf_only=True) == "4.4.4.4"
    assert resolve_country(spoofed, cf_only=True) == "UN"
    assert resolve_country({**spoofed, "CF-IPCountry": "JP"}, cf_only=True) == "JP"


def test_ws_socket_caps_frame_rate_limit_and_oversized_message(tmp_path: Path) -> None:
    app = make_app(
        tmp_path,
        max_sockets_per_client=2,
        max_sockets_per_ip=3,
        ws_max_size=128,
        ws_frame_rate_limit_per_sec=3,
    )
    with TestClient(app) as client:
        with (
            client.websocket_connect("/ws?client_id=same-cid-01&country=IN") as ws1,
            client.websocket_connect("/ws?client_id=same-cid-01&country=IN") as ws2,
        ):
            ws1.receive_json()
            ws2.receive_json()
            # 3rd socket for same client_id rejected.
            with client.websocket_connect("/ws?client_id=same-cid-01&country=IN") as ws3:
                with pytest.raises(WebSocketDisconnect) as exc_info:
                    ws3.receive_json()
                assert exc_info.value.code == 1008

            # 3rd socket from same IP (different client_id) succeeds; 4th is rejected pre-accept.
            with client.websocket_connect("/ws?client_id=other-cid-02&country=US") as ws_other:
                ws_other.receive_json()
                with pytest.raises(WebSocketDisconnect) as exc_info:
                    with client.websocket_connect("/ws?client_id=other-cid-03&country=US") as ws_ip_cap:
                        ws_ip_cap.receive_json()
                assert exc_info.value.code == 1008

        # Oversized frame rejected with 1009.
        with client.websocket_connect("/ws?client_id=big-frame-01&country=IN") as ws_big:
            ws_big.receive_json()
            ws_big.send_text("x" * 200)
            with pytest.raises(WebSocketDisconnect) as exc_info:
                ws_big.receive_json()
            assert exc_info.value.code == 1009

        # Frame flood (> 3 frames/sec) rejected with 1008.
        with client.websocket_connect("/ws?client_id=flood-0001&country=IN") as ws_flood:
            ws_flood.receive_json()
            for _ in range(5):
                ws_flood.send_text("{bad json")
            with pytest.raises(WebSocketDisconnect) as exc_info:
                for _ in range(5):
                    ws_flood.receive_json()
            assert exc_info.value.code == 1008


def test_safe_startup_defaults_and_production_validation(monkeypatch) -> None:
    for key in (
        "APP_ENV",
        "ALLOW_DEV_TOOLS",
        "ALLOW_COUNTRY_OVERRIDE",
        "SESSION_SECRET",
        "TURNSTILE_SECRET_KEY",
        "ALLOWED_ORIGINS",
    ):
        monkeypatch.delenv(key, raising=False)

    defaults = load_settings()
    assert defaults.is_production is True
    assert defaults.allow_dev_tools is False
    assert defaults.allow_country_override is False
    assert defaults.trust_cf_headers_only is True
    assert defaults.max_clients_per_ip == 50
    assert defaults.max_sockets_per_ip == 200
    assert defaults.session_rate_limit_per_min == 120
    assert defaults.bot_elo == 1600

    with pytest.raises(RuntimeError, match="SESSION_SECRET"):
        validate_startup_settings(defaults)

    test_key_cfg = Settings(
        app_env="production",
        session_secret="s" * 40,
        session_secret_configured=True,
        turnstile_secret_key="1x0000000000000000000000000000000AA",
        allowed_origins=("https://demochessy.akshayshet.in",),
    )
    with pytest.raises(RuntimeError, match="test key"):
        validate_startup_settings(test_key_cfg)

    wildcard_cfg = Settings(
        app_env="production",
        session_secret="s" * 40,
        session_secret_configured=True,
        turnstile_secret_key="0x4AAAAAAreal_secret_key",
        allowed_origins=("*",),
    )
    with pytest.raises(RuntimeError, match="wildcard"):
        validate_startup_settings(wildcard_cfg)


def test_cors_preflight_options_api_session(tmp_path: Path) -> None:
    app = make_app(
        tmp_path,
        allowed_origins=("https://demochessy.akshayshet.in",),
    )
    with TestClient(app) as client:
        resp = client.options(
            "/api/session",
            headers={
                "Origin": "https://demochessy.akshayshet.in",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )
        assert resp.status_code == 200
        assert resp.headers.get("access-control-allow-origin") == "https://demochessy.akshayshet.in"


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

    executor = BotExecutor(use_process_pool=True, use_stockfish=False)
    try:
        move = await executor.pick_move(board, timeout_s=1.2)
        assert move in board.legal_moves
    finally:
        executor.shutdown()


async def test_stockfish_runner_configures_elo_and_falls_back_on_error() -> None:
    configured: dict[str, object] = {}

    class FakeOpt:
        def __init__(self, lo: int, hi: int) -> None:
            self.min = lo
            self.max = hi

    class FakePlayResult:
        def __init__(self, move: chess.Move) -> None:
            self.move = move

    class FakeEngine:
        options = {
            "Threads": FakeOpt(1, 64),
            "Hash": FakeOpt(1, 1024),
            "UCI_LimitStrength": FakeOpt(0, 1),
            "UCI_Elo": FakeOpt(1320, 3190),
        }

        def configure(self, opts: dict[str, object]) -> None:
            configured.update(opts)

        def play(self, board: chess.Board, limit) -> FakePlayResult:
            return FakePlayResult(chess.Move.from_uci("e2e4"))

        def quit(self) -> None:
            return None

    runner = _StockfishRunner("/usr/games/stockfish", elo=1600)
    with patch("app.bot_worker.chess.engine.SimpleEngine.popen_uci", return_value=FakeEngine()):
        move = runner.pick_move_sync(chess.Board(), 0.2)
    assert move == chess.Move.from_uci("e2e4")
    assert configured == {
        "Threads": 1,
        "Hash": 16,
        "UCI_LimitStrength": True,
        "UCI_Elo": 1600,
    }
    runner.close()

    # Fallback: if Stockfish crashes, BotExecutor still returns a legal move via Python bot.
    executor = BotExecutor(use_process_pool=False, use_stockfish=False)
    broken = _StockfishRunner("/usr/games/stockfish", elo=1600)
    executor._stockfish = broken
    with patch.object(broken, "pick_move_sync", side_effect=RuntimeError("boom")):
        fallback = await executor.pick_move(chess.Board(), timeout_s=1.2)
    assert fallback in chess.Board().legal_moves
    executor.shutdown()

    # Instant safe fallback avoids hanging the Queen on a capture square.
    hang_board = chess.Board("4k3/3p4/8/4Q3/8/8/8/4K3 w - - 0 1")
    # Qd5? No pawn defends d7? Wait: pawn e7 defends d6, f6; here d7 attacks e6/c6. Use pawn c6 defending d5!
    hang_board = chess.Board("4k3/8/2p5/3p4/8/8/8/3QK2R w - - 0 1")
    safe = _instant_safe_move(hang_board)
    hang_board.push(safe)
    assert not (safe.from_square == chess.D1 and safe.to_square == chess.D5)
