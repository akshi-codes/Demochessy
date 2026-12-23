# WorldBoard — WebSocket Protocol Contract (`/ws`)

All frames are UTF-8 JSON objects with a `type` discriminator.

## Connection

```text
GET /ws?client_id=<uuid>&country=<optional_iso2>
```

- `client_id`: Persistent UUID stored in `localStorage`. If omitted or invalid, the server assigns a new UUID and returns it in `state_sync.you.client_id`.
- `country`: Optional ISO-2 override (e.g. `BR`, `US`, `IN`). **Ignored** unless `ALLOW_COUNTRY_OVERRIDE=true`.
- Server resolves country from headers (`CF-IPCountry`, `X-Vercel-IP-Country`, `X-Country-Code`) with edge cases `XX` / `T1` / missing normalized to `UN`.
- Server enforces soft per-IP cap (`MAX_CLIENTS_PER_IP`) on active voting sockets; excess connections receive `can_vote: false` in `state_sync.you` so they can still spectate live without stuffing votes.

---

## Fan-Out Rule

- **`state_sync`** is **per-client** (sent once on connect/reconnect; dev country switching simply reconnects `/ws?country=XX`).
- **`vote_tick`**, **`move_executed`**, **`game_over`**, and **`match_started`** are **broadcast-identical** (serialized once per tick and sent to every socket). Per-user stats (`my_vote`, `your_sync_rate`) are computed on the client.

---

## Server → Client Events

### 1. `state_sync` (on connect / reconnect)
```json
{
  "type": "state_sync",
  "game_id": "WB-001",
  "phase": "VOTING",
  "ply": 0,
  "fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
  "turn": "CHAMPION",
  "champion": {
    "code": "IN",
    "name": "India",
    "reign_wins": 2,
    "best_reign": 5
  },
  "series": {
    "total_matches": 14,
    "champion_defenses": 8,
    "world_wins": 5,
    "draws": 1
  },
  "server_now_ms": 1766490000000,
  "turn_ends_at_ms": 1766490008400,
  "eval_score": 0.2,
  "online_counts": { "CHAMPION": 14, "WORLD": 27 },
  "total_votes": 12,
  "candidates": [
    {
      "uci": "e2e4",
      "san": "e4",
      "count": 7,
      "pct": 58.3,
      "top_countries": ["IN"]
    }
  ],
  "ticker": [
    { "country": "IN", "san": "e4", "ts_ms": 1766489999100 }
  ],
  "last_move": null,
  "move_history": [],
  "pending_receipt": null,
  "dev_sim_enabled": false,
  "you": {
    "client_id": "c7a4f0a8-...",
    "country": "IN",
    "country_name": "India",
    "team": "CHAMPION",
    "can_vote": true,
    "current_vote": null
  }
}
```
- `move_history` entries: `{ "ply": 1, "san": "e4", "uci": "e2e4", "team": "CHAMPION", "eval_score": 0.35, "eval_delta": 0.15, "is_blunder": false, "was_bot_fallback": false, "vote_count": 15, "top_countries": ["IN"] }`
- When connecting during `COOLDOWN`, `pending_receipt` contains the latest `receipt` object and `turn_ends_at_ms` represents cooldown end.

### 2. `vote_tick` (throttled every `250ms` when votes/counts/ticker change, or every `1000ms` heartbeat)
```json
{
  "type": "vote_tick",
  "ply": 0,
  "server_now_ms": 1766490004200,
  "turn_ends_at_ms": 1766490008400,
  "total_votes": 27,
  "online_counts": { "CHAMPION": 14, "WORLD": 27 },
  "is_dead_heat": false,
  "candidates": [
    { "uci": "e2e4", "san": "e4", "count": 15, "pct": 55.6, "top_countries": ["IN"] },
    { "uci": "d2d4", "san": "d4", "count": 8, "pct": 29.6, "top_countries": ["IN"] }
  ],
  "ticker": [
    { "country": "IN", "san": "e4", "ts_ms": 1766490003950 }
  ],
  "dev_sim_enabled": false
}
```
- `candidates` capped at **top 5**, sorted by `count DESC`, deterministic tie-break on `uci`.
- `top_countries` capped at **top 3** ISO-2 country codes contributing to that move.
- `is_dead_heat`: `true` when `len(candidates) >= 2`, `candidates[0].count - candidates[1].count <= 1`, and remaining time `<= 3000ms`.

### 3. `move_executed` (broadcast once when a turn finishes)
```json
{
  "type": "move_executed",
  "game_id": "WB-001",
  "ply": 1,
  "fen": "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1",
  "move_uci": "e2e4",
  "move_san": "e4",
  "by_team": "CHAMPION",
  "was_bot_fallback": false,
  "vote_count": 15,
  "total_votes": 27,
  "top_countries": ["IN"],
  "eval_score": 0.35,
  "eval_delta": 0.15,
  "is_blunder": false,
  "in_check": false,
  "next_turn": "WORLD",
  "server_now_ms": 1766490008405,
  "turn_ends_at_ms": 1766490018405
}
```
- `ply` is the **post-move** ply count (`0 → 1` after White's first move). Clients compare `move_uci` against their local vote for `ply - 1` to update `your_sync_rate` and `your_votes_cast`.
- `eval_delta` is from the **moving team's perspective** (`<= -2.0` sets `is_blunder: true`).

### 4. `game_over` (broadcast once when the match ends)
```json
{
  "type": "game_over",
  "server_now_ms": 1766490300000,
  "turn_ends_at_ms": 1766490315000,
  "receipt": {
    "game_id": "WB-001",
    "winner": "WORLD",
    "termination": "CHECKMATE",
    "total_moves": 38,
    "final_fen": "...",
    "previous_champion": { "code": "IN", "name": "India", "reign_wins": 2 },
    "next_champion": { "code": "BR", "name": "Brazil", "reign_wins": 0, "best_reign": 5, "crowned": true },
    "mvp_country": { "code": "BR", "name": "Brazil", "share_pct": 34 },
    "biggest_blunder": {
      "move_number": 22,
      "san": "Qh5??",
      "team": "CHAMPION",
      "eval_drop": -5.4,
      "votes": 19,
      "top_countries": ["IN"]
    }
  },
  "series": {
    "total_matches": 15,
    "champion_defenses": 8,
    "world_wins": 6,
    "draws": 1
  }
}
```
- `winner`: `"CHAMPION" | "WORLD" | "DRAW"`
- `termination`: `"CHECKMATE" | "STALEMATE" | "INSUFFICIENT_MATERIAL" | "THREEFOLD_REPETITION" | "FIFTY_MOVE_RULE" | "MAX_PLIES"`
- `mvp_country`: `null` on `DRAW` or when zero eligible human votes were cast by the winning side (Auto-Pilot-only win; champion retained with `crowned: false`).
- `biggest_blunder`: `null` if no move had `eval_delta <= -2.0`.

### 5. `match_started` (broadcast when cooldown ends and a fresh game starts)
```json
{
  "type": "match_started",
  "game_id": "WB-002",
  "ply": 0,
  "fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
  "turn": "CHAMPION",
  "champion": { "code": "BR", "name": "Brazil", "reign_wins": 0, "best_reign": 5 },
  "series": { "total_matches": 15, "champion_defenses": 8, "world_wins": 6, "draws": 1 },
  "server_now_ms": 1766490315000,
  "turn_ends_at_ms": 1766490325000,
  "eval_score": 0.2
}
```
- Note: On `match_started`, clients automatically reassign their local team (`country === champion.code ? "CHAMPION" : "WORLD"`), flip board orientation if desired, and reset local per-match sync stats.

---

## Client → Server Events

### 1. `cast_vote`
```json
{
  "type": "cast_vote",
  "ply": 0,
  "uci": "e2e4"
}
```
- Promotions include the 5th character: `"e7e8q"`, `"e7e8n"`, `"e7e8r"`, `"e7e8b"`.
- Server silently drops the frame if:
  - `phase != "VOTING"`
  - `ply != current_ply` (stale click from previous turn)
  - client `can_vote == false`
  - client team != active `turn`
  - `uci` is malformed or not a legal move in current position
  - client exceeded vote-change rate limit (`> 5 / sec`)

### 2. `ping`
```json
{ "type": "ping", "client_ts_ms": 1766490001000 }
```
Server replies with:
```json
{ "type": "pong", "client_ts_ms": 1766490001000, "server_now_ms": 1766490001022 }
```

### 3. `cast_promo_vote` *(advance pawn promotion poll while waiting)*
```json
{ "type": "cast_promo_vote", "piece": "q" }
```
- Valid `piece` values: `"q" | "r" | "b" | "n"`.
- Only honored while `phase == "VOTING"`, `can_vote == true`, the waiting team has at least one pawn on its 7th rank, and the voter belongs to that waiting team.
- Winning choice locks into `default_promotion` on the next `move_executed` (ties favor `q > r > b > n`).

### 4. `dev_sim_toggle` *(ignored unless `ALLOW_DEV_TOOLS=true`)*
```json
{ "type": "dev_sim_toggle", "enabled": true }
```
Spawns simulated multi-country voters casting realistic + occasional blunder moves each turn for solo testing and demo capture.
