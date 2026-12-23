# WorldBoard — Product & Engineering Specification

> **Tagline:** Live Democracy Chess — **King of the Hill** (`Defending Country vs. 🌍 The World`)  
> **Status:** Spec locked, scaffolded — ready for Phase 1 implementation  
> **Coming Soon Mode:** 1v1 Country Derbies (e.g., `🇮🇳 vs 🇺🇸`, `🇧🇷 vs 🇦🇷`), surfaced via a non-intrusive "Coming Soon" banner until traffic crosses threshold.

---

## 1. Product Concept & Core Loop

Every visitor who opens **WorldBoard** drops immediately onto a **single global live chessboard**—no login, no onboarding modal, zero friction.

### Game Mode: King of the Hill (Country vs. The World)
- Every match pits one **Defending Country (`CHAMPION`, plays White)** against **`🌍 The World` (`WORLD`, plays Black)**.
- **Zero bystanders:** Visitors are automatically assigned on connect using their ISO-2 country code:
  - If `visitor.country == champion.code` → **Team `CHAMPION` (White)**
  - Otherwise → **Team `WORLD` (Black)**
- **Initial Champion:** Configurable via `INITIAL_CHAMPION_COUNTRY` (default: `IN`). `UN` is never permitted to hold the crown.
- **Crown Transfer Rules:**
  - **If `CHAMPION` wins:** The champion keeps the crown and increments their **reign streak** (`reign_wins += 1`, tracked alongside `best_reign`).
  - **If `WORLD` wins:** The country on Team `WORLD` (excluding `UN`) with the highest share of **winning-move votes** (ties broken by total votes cast, then randomly) becomes the **new Defending Champion** (`reign_wins = 0`). If zero eligible human votes were cast by `WORLD` (e.g. an Auto-Pilot-only win), the current champion retains the crown (`crowned: false`, `mvp_country: null`).
  - **If Draw** (stalemate, insufficient material, threefold repetition, 50-move rule, or max-ply cap): Champion retains the crown (reign streak holds, `draws += 1`, `mvp_country: null`).
- **Coming Soon Banner (1v1 Country Derbies):**
  - Subtle, dismissible pill/banner in the header/sidebar: `🏁 1v1 Country Derbies (🇧🇷 vs 🇦🇷, 🇮🇳 vs 🇺🇸) — Coming Soon when traffic unlocks`.
  - No fake buttons, no dead tabs, no modal bloat. Clicking/expanding shows a crisp 1-line explainer (not a form or placeholder).

### The 10-Second Turn Clock
- Only the **active side** (`CHAMPION` or `WORLD`) can cast votes during their turn (`TURN_SECONDS=10.0`, configurable).
- Players **tap-to-select + tap-to-move** OR **drag** a legal piece to vote. They can switch their vote freely until the timer hits `0.0s`, capped at **1 active vote per client per turn**.
- Pawn promotions auto-default to **Queen** (`q`) with an optional compact inline picker (`Q / R / B / N`) that never blocks the timer if ignored.
- Waiting team members watch the live voting chaos unfold in real time with a clear `Next up in Xs` indicator.

### Tug-of-War Visuals
- An `800x800` SVG overlay (`pointer-events-none`) sits flush over the board and renders the **top 5 candidate moves**:
  - Stroke width scales linearly from `6px` to `22px` by vote share.
  - Opacity scales from `0.25` to `0.90`.
  - `#1` leading move gets a subtle glow filter.
  - The user's **own active vote** is visually distinct (crisp inner ring/dash marker) so they immediately see their arrow inside the crowd.
  - On `move_executed`, briefly flash the winning move arrow (`~800ms`) before clearing for the next turn.
- If the top 2 moves are tied (or within 1 vote) with `<= 3.0s` remaining, surface a pulsing **`DEAD HEAT`** badge.

### 3 AM Cold-Start Bot Fallback
- If `0` human votes exist when a turn ends, a pure-Python built-in chess engine (`python-chess` material + piece-square tables + depth-2 alpha-beta with top-3 slight randomness, **no external Stockfish binary**) plays immediately, tagged `🤖 Auto-Pilot`.
- Always executed via `asyncio.to_thread()` so dense middlegames never stall the WebSocket tick loop.
- The instant **any** human votes, human votes take 100% priority.

### Chaos, Blunder Alerts & Micro-Ticker
- Evaluation delta is always measured from the **moving team's perspective**:
  - White moves: `eval_delta = eval_after - eval_before`
  - Black moves: `eval_delta = eval_before - eval_after`
- If `eval_delta <= -2.0` pawns, mark `is_blunder = true` and trigger an animated toast:  
  `💀 MASSIVE BLUNDER: Qh5?? (-4.2) — 38 votes` (with SVG flags of top contributing countries).
- When a move enters or swings across forced checkmate (`±99.0`), display a readable label (e.g. `→ Mate` / `Blundered Mate`) rather than raw `-101.2`.
- **Live Micro-Ticker:** A subtle, throttled feed (capped at latest 4 entries) showing recent votes/switches (e.g. `[flag] → Nf3`) so even small rooms feel alive.

### Game Over & Viral X Receipt
- Game terminates on:
  - Checkmate
  - Stalemate
  - Insufficient material
  - Threefold repetition (`board.can_claim_threefold_repetition()` / `board.is_repetition(3)`)
  - 50-move rule (`board.can_claim_fifty_moves()` / `board.is_fifty_moves()`)
  - Max-ply safety cap (`MAX_PLIES=240`) → adjudicated as `DRAW`
- Shows a `15s` cooldown overlay with a screenshot-ready **Match Receipt Card**:
  - Header: `WORLDBOARD • MATCH #WB-042`
  - Headline: e.g. `🌍 THE WORLD DETHRONED 🇮🇳 INDIA IN 38 MOVES` or `🇮🇳 INDIA DEFENDS THE CROWN (STREAK: 4)`
  - Final mini-board snapshot
  - Stat tiles:
    - **Next Champion / Crown Status** (with SVG flag & reign streak)
    - **MVP Country** (highest winning-move share on the winning side, SVG flag + %)
    - **Biggest Blunder** (move #, SAN, eval drop, vote count, top contributor SVG flags)
    - **Your Hive-Mind Sync** (computed client-side: `agreed_with_winner / votes_cast`)
  - Actions:
    - **Share Card (Mobile Native)** via `navigator.share({ files: [pngFile], text, url })` when supported on phones
    - **Copy Card (PNG)** via `ClipboardItem` (`image/png`) for instant `Ctrl/Cmd+V` into X
    - **Download Card (PNG)** via `html-to-image` (`pixelRatio: 2`, awaiting `document.fonts.ready`) with helper hint: *"Saved! Attach it to your post."*
    - **Share on X** (`https://twitter.com/intent/tweet?text=...`) with punchy pre-filled match summary + URL

---

## 2. Geolocation Rules (`geo.py`)

Priority order for resolving a client's ISO-2 country code:
1. Query param `?country=XX` — **only honored** when `ALLOW_COUNTRY_OVERRIDE=true` (default `true` in dev, `false` in prod).
2. `CF-IPCountry` header (Cloudflare).
3. `X-Vercel-IP-Country` / `X-Country-Code` fallback headers.
4. Fallback when missing, invalid, `XX` (unknown), or `T1` (Tor): always resolve deterministically to `UN` (`"International"` / globe icon), assigned to `WORLD`. `UN` can never become `CHAMPION` or `mvp_country`.

**Flag Rendering Rule:** Never rely on raw Unicode emoji flags (Windows Chrome/Edge renders them as plain text codes like `IN`, `US`, and breaks PNG exports). Always send ISO-2 country codes in the protocol and render crisp inline SVG flags on the frontend via `country-flag-icons/react/3x2` (with a Lucide `Globe` icon fallback for `UN`).

---

## 3. Security, Fairness & Scaling Guarantees

1. **Single-Payload Broadcast Fan-Out:**
   - `vote_tick`, `move_executed`, `game_over`, and `match_started` must be **identical JSON payloads** for every connected client (serialize once, send to all sockets).
   - Only `state_sync` (sent on connect/reconnect) includes the `you` block.
   - `my_vote`, `your_sync_rate`, and `your_votes_cast` are tracked/computed client-side using `ply` and `move_executed`.
2. **Stale Vote Prevention (`ply`):**
   - Every `cast_vote` carries `ply`. Votes whose `ply` does not match the server's active turn are silently dropped (no error spam, no mis-routed votes).
3. **Authoritative Clock Sync:**
   - Server broadcasts `turn_ends_at_ms` (Unix epoch ms) and `server_now_ms`. Clients compute `offset = server_now_ms - Date.now()` and tick smoothly locally, re-syncing on `visibilitychange`.
4. **Dev Mode Separation:**
   - `ALLOW_DEV_TOOLS=true` (default `false` in production) strictly gates `dev_sim_toggle` and `DevChaosToolbar`.
   - `ALLOW_COUNTRY_OVERRIDE=true` independently gates `?country=XX`.
5. **Anti-Ballot-Stuffing (Light & Practical):**
   - Per-client vote-change rate limit (e.g., max `5` changes/sec; drop excess).
   - Soft per-IP active-client cap (hashed in memory with ephemeral salt, default `MAX_CLIENTS_PER_IP=8`) so a quick script can't hijack votes while offices/schools/CGNAT keep working.
   - WebSocket `Origin` check configurable via `ALLOWED_ORIGINS`.
6. **Lightweight Persistence (`store.py`):**
   - Atomically persist a small JSON snapshot (`DATA_DIR/state.json`) on each match start/end: `match_counter`, `champion_code`, `reign_wins`, `best_reign`, `all_time` (`champion_defenses`, `world_wins`, `draws`, `country_titles`), and optional recent `match_history` (last 20 receipts).
   - Survives deploys/restarts without needing a database server.
7. **Python Runtime Compatibility:**
   - Keep all backend code **Python 3.11-compatible** (Docker image runs `python:3.11-slim`, while local dev may run Python 3.12+; avoid 3.12-only syntax).

---

## 4. Aesthetic & UX Direction (Mobile-First + Laptop Broadcast)

Most X traffic arrives on **phones**, so design **mobile-first** (`360px–430px` portrait) and scale cleanly up to **laptop/desktop** (`1280px+`):

- **Theme:** Deep obsidian broadcast esports (`#0B0E14` canvas, `#131823` cards, `#1F2737` crisp 1px borders).
- **Team Colors:**
  - `CHAMPION` (White): Electric Gold/Cyan accent (`#38BDF8` primary board arrow/UI, `#FBBF24` crown badge).
  - `WORLD` (Black): Vibrant Coral/Amber (`#FB923C`).
  - Urgent timer (`<= 2.5s`): Pulse Red (`#EF4444`).
- **Typography:** `Space Grotesk` / `Inter` for UI, `JetBrains Mono` for timers, SAN notation, and eval scores. Load Google Fonts with `crossorigin="anonymous"` so `html-to-image` PNG exports never fail CORS checks.
- **Mobile-First Layout (`< lg`, default):**
  - Use `min-h-[100dvh]` (not `100vh`) and respect safe-area insets (`env(safe-area-inset-top)` / `env(safe-area-inset-bottom)`) so iOS Safari and Android Chrome toolbars never clip the board or timer.
  - Single-column stacked flow keeping the **board + countdown timer above the fold**:
    1. Compact single-row header (champion flag + streak vs. World, online count, countdown pill, mute/flip)
    2. Full-width square board (edge-to-edge minus modest padding) with top-edge countdown bar
    3. Horizontal `EvalBar` directly beneath the board
    4. Compact `VoteLeaderboard` (top 5 moves) + micro-ticker
    5. Dismissible **Coming Soon: 1v1 Country Derbies** banner
  - Minimum `44x44px` tap targets on all interactive controls (flip, mute, promotion picker, share/copy buttons).
  - Zero hover-only UI: legal move highlights, vote tags, and controls must work strictly via tap.
  - `overscroll-behavior-y: contain` and `touch-action: none` on the board wrapper so dragging pieces never triggers pull-to-refresh or page scroll.
- **Laptop / Desktop Layout (`lg+`):**
  - Centered 2-column broadcast view fitting cleanly inside the viewport:
    - **Left:** Vertical `EvalBar` + large square `LiveBoard` with top-edge countdown bar
    - **Right:** `VoteLeaderboard`, live micro-ticker, match meta, and Coming Soon pill
- **Board Ergonomics:**
  - Auto-orient so the user's team sits at the bottom (with manual flip toggle).
  - Both **tap-to-move** and **drag-and-drop** enabled on phone and laptop.
  - Highlight: last executed move (`from`/`to`), king in check (red radial glow), legal destination dots, selected piece, and user's own voted arrow.
  - Local/bundled SVG chess pieces (no external CDN URLs that could taint `html-to-image` canvas exports).
- **Match Receipt Modal:**
  - Fits cleanly on phone screens (scrollable sheet with sticky action bar if height is tight) and centered card on laptop.
- **Sound Effects:** Web Audio API synthesized move, capture, check, blunder, crown-transfer, and subtle tick-tock in final 3s (mute toggle persisted in `localStorage`).
- **Social Sharing Meta:** Static Open Graph + Twitter Card tags (`summary_large_image`) in `frontend/index.html`. In production, set `og:image` and `twitter:image` to **absolute `https://` URLs** pointing to `og-card.png`.
- **Accessibility:** Keyboard-safe buttons, clear focus rings, high-contrast team labels (never color-only indicators).

---

## 5. Configuration (Environment Variables)

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `TURN_SECONDS` | `10` | Voting window duration per turn |
| `COOLDOWN_SECONDS` | `15` | Post-game receipt & cooldown duration |
| `MAX_PLIES` | `240` | Safety cap before adjudicating draw |
| `INITIAL_CHAMPION_COUNTRY` | `IN` | Initial Defending Champion ISO-2 code |
| `ALLOW_COUNTRY_OVERRIDE` | `true` (dev) / `false` (prod) | Allow `?country=XX` WS override |
| `ALLOW_DEV_TOOLS` | `true` (dev) / `false` (prod) | Enable `dev_sim_toggle` WS command |
| `ALLOWED_ORIGINS` | `http://localhost:5173` | Comma-separated CORS/WS allowed origins |
| `MAX_CLIENTS_PER_IP` | `8` | Soft cap on simultaneous voting clients per hashed IP |
| `TICK_INTERVAL_MS` | `250` | Broadcast throttle interval during `VOTING` |
| `DATA_DIR` | `./data` | Directory for atomic JSON persistence snapshot |
| `VITE_WS_URL` | *(empty → uses Vite proxy `/ws`)* | Explicit WS URL in production builds |
| `VITE_ALLOW_DEV_TOOLS` | `false` | Show collapsible `DevChaosToolbar` in UI |
