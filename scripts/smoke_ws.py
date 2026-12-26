"""End-to-end WebSocket smoke test for a running WorldBoard backend."""

from __future__ import annotations

import argparse
import asyncio
import json
import urllib.request

import chess
import websockets


async def _recv_until(ws, target_type: str, timeout_s: float = 15.0) -> dict:
    deadline = asyncio.get_running_loop().time() + timeout_s
    while True:
        remaining = deadline - asyncio.get_running_loop().time()
        if remaining <= 0:
            raise TimeoutError(f"Timed out waiting for {target_type!r}")
        raw = await asyncio.wait_for(ws.recv(), timeout=remaining)
        msg = json.loads(raw)
        if msg.get("type") == target_type:
            return msg


async def run_smoke(http_url: str, ws_url: str, token: str | None = None) -> None:
    health = json.loads(urllib.request.urlopen(f"{http_url}/health", timeout=5).read())
    assert health["status"] == "ok", f"Unexpected health: {health}"
    champion = health["champion"]
    world_a = "BR" if champion != "BR" else "US"
    world_b = "JP" if champion != "JP" else "FR"
    print(f"[health] ok game={health['game_id']} champion={champion} ply={health['ply']}")

    async with (
        websockets.connect(f"{ws_url}?client_id=smoke-champ-1&country={champion}") as ws_c,
        websockets.connect(f"{ws_url}?client_id=smoke-world-1&country={world_a}") as ws_w1,
        websockets.connect(f"{ws_url}?client_id=smoke-world-2&country={world_b}") as ws_w2,
    ):
        if token:
            auth_frame = json.dumps({"type": "auth", "token": token})
            await asyncio.gather(ws_c.send(auth_frame), ws_w1.send(auth_frame), ws_w2.send(auth_frame))
        sync_c = json.loads(await ws_c.recv())
        sync_w1 = json.loads(await ws_w1.recv())
        sync_w2 = json.loads(await ws_w2.recv())
        assert sync_c["type"] == "state_sync" and sync_c["you"]["team"] == "CHAMPION"
        assert sync_w1["you"]["team"] == "WORLD"
        assert sync_w2["you"]["team"] == "WORLD"

        # If a turn is about to expire or we're in cooldown, wait for a fresh turn rollover.
        if sync_c["phase"] != "VOTING" or (sync_c["turn_ends_at_ms"] - sync_c["server_now_ms"]) < 1500:
            nxt = await _recv_until(
                ws_c,
                "match_started" if sync_c["phase"] == "COOLDOWN" else "move_executed",
                timeout_s=20.0,
            )
            ply = nxt["ply"]
            fen = nxt["fen"]
            turn = nxt["turn"] if nxt["type"] == "match_started" else nxt["next_turn"]
        else:
            ply = sync_c["ply"]
            fen = sync_c["fen"]
            turn = sync_c["turn"]

        board = chess.Board(fen)
        legal = [m.uci() for m in board.legal_moves]
        assert len(legal) >= 1, f"Expected legal moves in FEN: {fen}"
        move_a = legal[0]
        move_b = legal[1] if len(legal) > 1 else legal[0]
        print(f"[sync] ok ply={ply} turn={turn} champion={champion} legal={len(legal)}")

        if turn == "CHAMPION":
            # Wrong team + stale ply should be silently ignored.
            await ws_w1.send(json.dumps({"type": "cast_vote", "ply": ply, "uci": move_a}))
            await ws_c.send(json.dumps({"type": "cast_vote", "ply": ply + 5, "uci": move_b}))
            await ws_c.send(json.dumps({"type": "cast_vote", "ply": ply, "uci": move_a}))
            await ws_c.send(json.dumps({"type": "cast_vote", "ply": ply, "uci": move_b}))
            expected_uci = move_b
            expected_votes = 1
        else:
            await ws_c.send(json.dumps({"type": "cast_vote", "ply": ply, "uci": move_a}))
            await ws_w1.send(json.dumps({"type": "cast_vote", "ply": ply, "uci": move_a}))
            await ws_w2.send(json.dumps({"type": "cast_vote", "ply": ply, "uci": move_a}))
            expected_uci = move_a
            expected_votes = 2

        tick = None
        for _ in range(12):
            candidate_tick = await _recv_until(ws_w1, "vote_tick")
            if candidate_tick["ply"] == ply and candidate_tick["total_votes"] == expected_votes:
                tick = candidate_tick
                break
        assert tick is not None, f"Did not see expected vote_tick with {expected_votes} votes"
        assert tick["candidates"][0]["uci"] == expected_uci, f"Unexpected leader: {tick['candidates']}"
        print(f"[tick] ok total_votes={tick['total_votes']} leader={tick['candidates'][0]['san']}")

        move_c, move_w1 = await asyncio.gather(
            _recv_until(ws_c, "move_executed"),
            _recv_until(ws_w1, "move_executed"),
        )
        assert move_c == move_w1, "Broadcast payload mismatch across clients!"
        assert move_c["move_uci"] == expected_uci
        assert move_c["ply"] == ply + 1
        print(
            f"[move] ok ply={move_c['ply']} san={move_c['move_san']} "
            f"next={move_c['next_turn']} eval={move_c['eval_score']}"
        )

    print("SMOKE_WS_PASSED")


def main() -> None:
    parser = argparse.ArgumentParser(description="Smoke-test a running WorldBoard WebSocket server.")
    parser.add_argument("--http", default="http://127.0.0.1:8000", help="Base HTTP URL")
    parser.add_argument("--ws", default="ws://127.0.0.1:8000/ws", help="WebSocket URL")
    parser.add_argument("--token", default=None, help="Optional session token sent as first auth frame")
    args = parser.parse_args()
    asyncio.run(run_smoke(args.http.rstrip("/"), args.ws, token=args.token))


if __name__ == "__main__":
    main()
