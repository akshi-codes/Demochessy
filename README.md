# WorldBoard — Live Democracy Chess (King of the Hill)

A real-time, **mobile-first** (and laptop-playable) global democracy chess game built for viral moments on X.  
Every match pits a **Defending Country (`CHAMPION`)** against **`🌍 The World`**—no login, 10-second turns, live SVG tug-of-war arrows, blunder alerts, and screenshot-ready Match Receipts.

> **Coming Soon:** 1v1 Country Derbies (`🇧🇷 vs 🇦🇷`, `🇮🇳 vs 🇺🇸`, `🇫🇷 vs 🇬🇧`) once traffic ramps up.

## Status

Scaffolded and spec-locked. Ready to begin **Phase 1**.

## Architecture & Specs

- [docs/SPEC.md](docs/SPEC.md) — Product concept, King of the Hill rules, security & UX standards
- [docs/WS_PROTOCOL.md](docs/WS_PROTOCOL.md) — WebSocket message schemas & broadcast fan-out contract
- [docs/IMPLEMENTATION_PLAN.md](docs/IMPLEMENTATION_PLAN.md) — Phased build checklist (Phases 1–4)

## Repository Layout

```text
.
├── docs/                  # Locked spec, WS protocol contract, phased plan
├── backend/
│   ├── app/               # FastAPI WS server, game manager, evaluator, geo, store (Phase 1–2)
│   ├── tests/             # Pytest suite (Phase 1)
│   ├── data/              # Atomic JSON persistence snapshot (gitignored)
│   ├── requirements.txt
│   ├── pyproject.toml
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── components/    # Board, EvalBar, Leaderboard, HUD, Receipt, DevToolbar (Phase 3–4)
│   │   ├── hooks/         # useWorldBoardWS (Phase 3)
│   │   └── utils/         # boardCoords, sounds (Phase 3)
│   ├── public/            # Static assets / OG preview image
│   ├── package.json
│   ├── vite.config.ts
│   ├── tailwind.config.js
│   └── Dockerfile
├── scripts/               # E2E WebSocket smoke test script (Phase 4)
├── docker-compose.yml
└── .env.example
```

## Planned Local Setup (after Phase 1–3)

```bash
cp .env.example .env

# Backend (port 8000)
cd backend
python -m venv .venv && .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# Frontend (port 5173)
cd frontend
npm install
npm run dev
```

## Production Notes (Cloudflare)

- Put the backend behind Cloudflare so `CF-IPCountry` is populated automatically.
- `frontend/nginx.conf` proxies `/ws`, `/api/`, and `/health` to `backend:8000` and forwards `CF-IPCountry` / client IP headers. Leave `VITE_WS_URL` empty for same-origin `/ws` behind nginx, or set an explicit `wss://` URL if hosted separately.
- Replace `og:image` and `twitter:image` in `frontend/index.html` with absolute `https://` URLs pointing to your deployed `og-card.png`.
- Set `ALLOW_COUNTRY_OVERRIDE=false`, `ALLOW_DEV_TOOLS=false`, and `VITE_ALLOW_DEV_TOOLS=false`.
- Set `ALLOWED_ORIGINS` to your exact frontend domain.
