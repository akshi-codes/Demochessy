# WorldBoard — Phased Implementation Plan

> Scaffold is complete. Start at **Phase 1** when ready. Do not skip verification gates between phases.

---

## Phase 1 — Backend Engine, Persistence & Unit Tests
**Target files:**
- `backend/app/config.py` — Typed env configuration (`Settings`)
- `backend/app/geo.py` — ISO-2 country lookup (`code -> name`), header/query resolution, `XX`/`T1`/`UN` handling
- `backend/app/chess_eval.py` — Material + piece-square + mobility evaluator (`evaluate_board`) & depth-2 alpha-beta fallback bot (`pick_fallback_move`, `< 30ms` target)
- `backend/app/models.py` — Pydantic schemas matching `docs/WS_PROTOCOL.md`
- `backend/app/store.py` — Atomic JSON persistence (`match_counter`, `champion`, `reign_wins`, `best_reign`, `series`, recent receipts)
- `backend/app/game_manager.py` — Authoritative King of the Hill state machine (voting, dedup/switch, `ply` guard, tie-breaking, bot fallback, blunder sign, draw/repetition/max-ply rules, crown transfer & MVP country receipt)
- `backend/tests/test_game_manager.py` — Comprehensive pytest suite

**Verification gate:**
- `pytest` passes in `backend/` covering:
  - legal/illegal moves & pawn promotion UCI (`e7e8q`)
  - single vote per client + free vote switching + `ply` stale-vote rejection
  - rate limit enforcement & `can_vote` flag
  - tie-breaking among top moves
  - 0-vote bot fallback (`was_bot_fallback=True`)
  - moving-side `eval_delta` blunder detection for both `CHAMPION` (White) and `WORLD` (Black)
  - checkmate, stalemate, insufficient material, threefold repetition, 50-move rule, `MAX_PLIES` draw
  - crown retention on win/draw/Auto-Pilot-only win and crown transfer to top-contributing eligible `WORLD` country (excluding `UN`) on loss
  - atomic JSON snapshot save/reload
  - Python 3.11-compatible syntax across all `backend/app/` modules

---

## Phase 2 — FastAPI WebSocket Server & Dev Chaos Simulator
**Target files:**
- `backend/app/sim.py` — Multi-country simulated crowd voter (gated by `ALLOW_DEV_TOOLS`)
- `backend/app/ws_hub.py` — Connection manager, hashed-IP soft cap, single-serialization broadcast fan-out, dead-socket cleanup
- `backend/app/main.py` — FastAPI app, `/health`, `/api/state` (optional read-only snapshot), `/ws`, CORS & Origin checks, `250ms` throttled tick loop, `asyncio.to_thread()` fallback bot invocation

**Verification gate:**
- Server boots cleanly via `uvicorn app.main:app --reload --port 8000`
- `/health` returns `200 OK`
- Live WS connection receives `state_sync`, `vote_tick`, `move_executed`

---

## Phase 3 — Frontend Core & Live Visuals
**Target files:**
- `frontend/src/types.ts` — Shared TS types matching `docs/WS_PROTOCOL.md`
- `frontend/src/utils/boardCoords.ts` — Square → `800x800` SVG coordinate math (flip-aware)
- `frontend/src/utils/sounds.ts` — Synthesized Web Audio API chess/blunder/crown/tick sounds + mute toggle
- `frontend/src/hooks/useWorldBoardWS.ts` — Reconnecting WS client, `client_id` persistence, epoch clock offset sync, `visibilitychange` resync, client-side `my_vote` / `your_sync_rate` tracking
- `frontend/src/components/CountryFlag.tsx` — Inline SVG flag renderer (`country-flag-icons/react/3x2`) with `Globe` fallback for `UN`
- `frontend/src/components/HeaderHUD.tsx` — Crown champion badge + reign streak, `vs. 🌍 The World`, live online counts, all-time series score, countdown ring, mute toggle, and **"1v1 Country Derbies — Coming Soon"** banner
- `frontend/src/components/LiveBoard.tsx` — `react-chessboard` with local SVG pieces, tap-to-move + drag, `touch-action: none`, promotion picker (default Queen), last-move/check highlights, dynamic-thickness SVG tug-of-war arrow overlay, winning-arrow flash
- `frontend/src/components/EvalBar.tsx` — Horizontal (mobile-first) / vertical (`lg+` laptop) animated eval bar + Blunder toast (with mate-score formatting)
- `frontend/src/components/VoteLeaderboard.tsx` — Top 5 candidate moves, % bars, top country SVG flags, `DEAD HEAT` badge, micro-ticker
- `frontend/src/components/DevChaosToolbar.tsx` — Collapsible local-only toolbar (reconnect with `?country=` & toggle 30-bot chaos simulator, gated by `VITE_ALLOW_DEV_TOOLS`)
- `frontend/src/App.tsx`, `frontend/src/main.tsx`, `frontend/src/index.css` (`100dvh`, safe-area insets, `overscroll-behavior-y: contain`)

**Verification gate:**
- `npm run build` completes with zero TypeScript (`tsconfig.json` + `tsconfig.node.json`) or Vite errors
- Mobile-first layout (`390x844` portrait: board + timer above the fold, `44px+` tap targets, tap-to-move) and laptop broadcast layout (`1280x720` / `1440x900`) both verified

---

## Phase 4 — Viral Receipt, Docker & End-to-End Verification
**Target files:**
- `frontend/src/components/MatchReceiptModal.tsx` — Mobile-first screenshot-ready receipt card, mini-board snapshot, Web Share API PNG (`navigator.share` on phones), Copy PNG to Clipboard (`ClipboardItem`), Download PNG (`html-to-image` @ `pixelRatio: 2` after `document.fonts.ready`), Share on X intent
- `frontend/public/og-card.png` — Static 1200x630 Open Graph / X preview card
- `scripts/smoke_ws.py` — Automated E2E WebSocket smoke test (multiple clients across `CHAMPION` & `WORLD` voting, switching votes, stale-`ply` check, timer rollover → `move_executed`)
- Final polish of `README.md` and `docker-compose.yml` (`frontend/nginx.conf` already scaffolded)

**Verification gate:**
- `pytest` green
- `npm run build` green
- Backend + Frontend booted and `scripts/smoke_ws.py` passing live
- Visual & interactive verification of board arrows, move execution, country switch, and Match Receipt export
