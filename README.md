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

## Production Notes (Cloudflare Pages + Oracle VM Tunnel)

Use split single-level subdomains:
- Frontend (Cloudflare Pages): `https://demochessy.akshayshet.in` with `VITE_WS_URL=wss://demochessy-api.akshayshet.in/ws`, `VITE_ALLOW_DEV_TOOLS=false`, and your Turnstile site key.
- Backend (Oracle ARM VM via Cloudflare Tunnel): `https://demochessy-api.akshayshet.in` → `backend:8000` (no published ports).

```bash
# Deploy production backend + pinned cloudflared tunnel (no frontend container, no open ports)
docker compose -f docker-compose.prod.yml up -d --build
```

Production startup fails closed unless `SESSION_SECRET` (≥ 32 chars), non-test `TURNSTILE_SECRET_KEY`, explicit `ALLOWED_ORIGINS`, `ALLOW_DEV_TOOLS=false`, and `ALLOW_COUNTRY_OVERRIDE=false` are set.

### Backup & Rollback

```bash
# Back up persistent match state on the VM (keeps latest 14 snapshots in ./backups/)
chmod +x scripts/backup_state.sh
./scripts/backup_state.sh

# Copy backups off the VM to your local computer
mkdir -p ./demochessy-backups
scp ubuntu@<VM_IP>:/opt/demochessy/backups/state-*.json ./demochessy-backups/

# Upload a backup back to the VM (if needed) and restore it
scp ./demochessy-backups/state-<timestamp>.json ubuntu@<VM_IP>:/opt/demochessy/backups/
docker compose -f docker-compose.prod.yml stop backend
docker compose -f docker-compose.prod.yml cp ./backups/state-<timestamp>.json backend:/app/data/state.json
docker compose -f docker-compose.prod.yml start backend

# Roll back to a previous commit and rebuild
git checkout <previous-good-commit>
docker compose -f docker-compose.prod.yml up -d --build
```
