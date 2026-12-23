from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.config import Settings
from app.main import create_app
from app.store import StateStore


def make_app(
    tmp_path: Path,
    turn_seconds: float = 10.0,
    allow_country_override: bool = True,
    allow_dev_tools: bool = True,
    max_clients_per_ip: int = 8,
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
        allowed_origins=allowed_origins,
        data_dir=tmp_path,
    )
    store = StateStore(tmp_path, initial_champion_country="IN")
    return create_app(settings=settings, store=store)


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
