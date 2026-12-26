"""Concurrent WebSocket load test for Demochessy (default: 1,000 clients incl. bot turn)."""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import time
import urllib.request

import chess
import websockets

_COUNTRIES = (
    "IN", "US", "BR", "GB", "DE", "FR", "JP", "KR", "AU", "CA",
    "MX", "AR", "ES", "IT", "NL", "PL", "TR", "EG", "NG", "ZA",
)


class LoadMetrics:
    def __init__(self) -> None:
        self.connected = 0
        self.connect_errors = 0
        self.disconnects = 0
        self.ticks_received = 0
        self.moves_received = 0
        self.bot_moves_seen = 0
        self.tick_gaps_ms: list[float] = []
        self.connect_times_ms: list[float] = []
        self.errors: list[str] = []


async def _client_worker(
    idx: int,
    ws_url: str,
    duration_s: float,
    voters_count: int,
    start_gate: asyncio.Event,
    metrics: LoadMetrics,
    sem: asyncio.Semaphore,
    is_probe: bool,
    token: str | None = None,
) -> None:
    country = _COUNTRIES[idx % len(_COUNTRIES)]
    client_id = f"load-{idx:04d}-test"
    url = f"{ws_url}?client_id={client_id}&country={country}"

    async with sem:
        t0 = time.perf_counter()
        try:
            ws = await websockets.connect(url, open_timeout=10, ping_interval=None)
        except Exception as exc:
            metrics.connect_errors += 1
            if len(metrics.errors) < 5:
                metrics.errors.append(f"connect[{idx}]: {exc}")
            return
        metrics.connect_times_ms.append((time.perf_counter() - t0) * 1000)

    try:
        if token:
            await ws.send(json.dumps({"type": "auth", "token": token}))
        raw_sync = await asyncio.wait_for(ws.recv(), timeout=10)
        sync = json.loads(raw_sync)
        if sync.get("type") != "state_sync":
            metrics.connect_errors += 1
            return
        metrics.connected += 1
        my_team = sync["you"]["team"]
        current_ply = sync["ply"]
        current_turn = sync["turn"]
        current_fen = sync["fen"]

        await start_gate.wait()
        deadline = time.monotonic() + duration_s
        last_tick_at: float | None = None
        voted_ply = -1

        # Wait for at least one full bot turn first before optional voting burst.
        vote_enable_at = time.monotonic() + (duration_s * 0.5)

        while time.monotonic() < deadline:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            try:
                raw = await asyncio.wait_for(ws.recv(), timeout=min(2.0, remaining))
            except asyncio.TimeoutError:
                continue

            msg = json.loads(raw)
            mtype = msg.get("type")
            now_mono = time.monotonic()

            if mtype == "vote_tick":
                metrics.ticks_received += 1
                if is_probe:
                    if last_tick_at is not None:
                        metrics.tick_gaps_ms.append((now_mono - last_tick_at) * 1000)
                    last_tick_at = now_mono
            elif mtype == "move_executed":
                metrics.moves_received += 1
                current_ply = msg["ply"]
                current_turn = msg["next_turn"]
                current_fen = msg["fen"]
                if msg.get("was_bot_fallback"):
                    metrics.bot_moves_seen += 1

            # In second half of test, let a subset of active-side clients vote.
            if (
                idx < voters_count
                and now_mono >= vote_enable_at
                and current_turn == my_team
                and voted_ply != current_ply
            ):
                board = chess.Board(current_fen)
                legal = list(board.legal_moves)
                if legal:
                    uci = legal[idx % len(legal)].uci()
                    await ws.send(json.dumps({"type": "cast_vote", "ply": current_ply, "uci": uci}))
                    voted_ply = current_ply
    except Exception as exc:
        metrics.disconnects += 1
        if len(metrics.errors) < 5:
            metrics.errors.append(f"worker[{idx}]: {type(exc).__name__}: {exc}")
    finally:
        try:
            await ws.close()
        except Exception:
            pass


def _percentile(samples: list[float], pct: float) -> float:
    if not samples:
        return 0.0
    ordered = sorted(samples)
    rank = (len(ordered) - 1) * (pct / 100.0)
    lo = int(rank)
    hi = min(lo + 1, len(ordered) - 1)
    frac = rank - lo
    return ordered[lo] + (ordered[hi] - ordered[lo]) * frac


async def run_load_test(
    http_url: str,
    ws_url: str,
    clients: int,
    duration_s: float,
    voters: int,
    token: str | None = None,
) -> None:
    health = json.loads(urllib.request.urlopen(f"{http_url}/health", timeout=5).read())
    print(f"[start] health={health}")

    metrics = LoadMetrics()
    start_gate = asyncio.Event()
    # Stagger handshakes slightly so OS loopback backlog never saturates artificially.
    sem = asyncio.Semaphore(100)

    tasks = [
        asyncio.create_task(
            _client_worker(
                idx=i,
                ws_url=ws_url,
                duration_s=duration_s,
                voters_count=voters,
                start_gate=start_gate,
                metrics=metrics,
                sem=sem,
                is_probe=(i < 10),
                token=token,
            )
        )
        for i in range(clients)
    ]

    # Wait until most clients finish handshaking (up to 25s).
    wait_deadline = time.monotonic() + 25.0
    while (
        metrics.connected + metrics.connect_errors < clients
        and time.monotonic() < wait_deadline
    ):
        await asyncio.sleep(0.1)

    print(
        f"[ramp] connected={metrics.connected}/{clients} "
        f"connect_errors={metrics.connect_errors}"
    )
    start_gate.set()
    await asyncio.gather(*tasks)

    p95_conn = _percentile(metrics.connect_times_ms, 95)
    avg_gap = statistics.mean(metrics.tick_gaps_ms) if metrics.tick_gaps_ms else 0.0
    p95_gap = _percentile(metrics.tick_gaps_ms, 95)
    p99_gap = _percentile(metrics.tick_gaps_ms, 99)
    max_gap = max(metrics.tick_gaps_ms) if metrics.tick_gaps_ms else 0.0

    print(
        f"[summary] clients={clients} connected={metrics.connected} "
        f"connect_errors={metrics.connect_errors} disconnects={metrics.disconnects}"
    )
    print(
        f"[latency] connect_p95={p95_conn:.1f}ms "
        f"tick_avg={avg_gap:.1f}ms tick_p95={p95_gap:.1f}ms "
        f"tick_p99={p99_gap:.1f}ms tick_max={max_gap:.1f}ms "
        f"tick_samples={len(metrics.tick_gaps_ms)}"
    )
    print(
        f"[events] ticks={metrics.ticks_received} moves={metrics.moves_received} "
        f"bot_move_deliveries={metrics.bot_moves_seen}"
    )
    if metrics.errors:
        print(f"[sample_errors] {metrics.errors}")

    success_ratio = metrics.connected / max(1, clients)
    assert success_ratio >= 0.98, f"Low connection success ratio: {success_ratio:.2%}"
    assert metrics.disconnects == 0, f"Unexpected disconnects: {metrics.disconnects}"
    assert metrics.moves_received > 0, "No move_executed broadcasts received!"
    print("LOAD_TEST_PASSED")


def main() -> None:
    parser = argparse.ArgumentParser(description="Load-test Demochessy WebSockets.")
    parser.add_argument("--http", default="http://127.0.0.1:8000")
    parser.add_argument("--ws", default="ws://127.0.0.1:8000/ws")
    parser.add_argument("--clients", type=int, default=1000)
    parser.add_argument("--duration", type=float, default=10.0)
    parser.add_argument("--voters", type=int, default=120)
    parser.add_argument("--token", default=None, help="Optional session token sent as first auth frame")
    args = parser.parse_args()
    asyncio.run(
        run_load_test(
            args.http.rstrip("/"),
            args.ws,
            args.clients,
            args.duration,
            args.voters,
            token=args.token,
        )
    )


if __name__ == "__main__":
    main()
