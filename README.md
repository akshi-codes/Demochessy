# WorldBoard — Live Democracy Chess (King of the Hill)

A real-time, **mobile-first** (and laptop-playable) global democracy chess game built for viral moments on X.  
Every match pits a **Defending Country (`CHAMPION`)** against **`🌍 The World`**—no login, 10-second turns, live SVG tug-of-war arrows, blunder alerts, and screenshot-ready Match Receipts.

> **Coming Soon:** 1v1 Country Derbies (`🇧🇷 vs 🇦🇷`, `🇮🇳 vs 🇺🇸`, `🇫🇷 vs 🇬🇧`) once traffic ramps up.

## Status

All 4 phases implemented and verified:
- **Phase 1:** Authoritative King of the Hill backend engine, tactical evaluator, fallback bot, atomic JSON store, and pytest suite.
- **Phase 2:** FastAPI WebSocket server, single-serialization fan-out, hashed-IP soft cap, `Origin` check, and dev crowd simulator.
- **Phase 3:** Mobile-first React + TypeScript + Tailwind UI, dynamic SVG tug-of-war arrows, SVG country flags, synthesized Web Audio sounds, and `DevChaosToolbar`.
- **Phase 4:** Viral `MatchReceiptModal` (Mobile Web Share API, Copy PNG, Save PNG, Post on X), `og-card.png`, and `scripts/smoke_ws.py` E2E check.

## Architecture & Specs

- [docs/SPEC.md](docs/SPEC.md) — Product concept, King of the Hill rules, mobile-first UX & security standards
- [docs/WS_PROTOCOL.md](docs/WS_PROTOCOL.md) — WebSocket message schemas & broadcast fan-out contract
- [docs/IMPLEMENTATION_PLAN.md](docs/IMPLEMENTATION_PLAN.md) — Phased build checklist (Phases 1–4)

## Local Development

```bash
cp .env.example .env

# 1. Backend (port 8000)
cd backend
python -m venv .venv && .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# 2. Frontend (port 5173) — proxies /ws, /api, /health to 127.0.0.1:8000
cd frontend
npm install
npm run dev
```

To show the local **Dev Chaos Toolbar** (country switcher + 30-bot crowd simulator), set `VITE_ALLOW_DEV_TOOLS=true` in `frontend/.env.local`.

## Verification Commands

```bash
# Backend tests (20 tests)
cd backend && .venv\Scripts\python.exe -m pytest -v

# Frontend strict TypeScript + Vite production build
cd frontend && npm run build

# Live WebSocket E2E smoke test (requires backend running on :8000)
backend\.venv\Scripts\python.exe scripts\smoke_ws.py
```

## Docker Compose

```bash
docker compose up --build
```

- Frontend served on `http://localhost:5173` via `nginx` (with SPA fallback and `/ws`, `/api/`, `/health` reverse proxy).
- Backend runs on `http://localhost:8000` with persistent volume `/app/data`.

## Production Notes (Cloudflare)

- Put the app behind Cloudflare so `CF-IPCountry` and `CF-Connecting-IP` are forwarded cleanly through `frontend/nginx.conf`.
- Leave `VITE_WS_URL` empty for same-origin `/ws` behind nginx, or set an explicit `wss://` URL if hosted separately.
- Replace `og:image` and `twitter:image` in `frontend/index.html` with absolute `https://` URLs pointing to your deployed `og-card.png`.
- Set `ALLOW_COUNTRY_OVERRIDE=false`, `ALLOW_DEV_TOOLS=false`, and `VITE_ALLOW_DEV_TOOLS=false`.
- Set `ALLOWED_ORIGINS` to your exact frontend domain.
