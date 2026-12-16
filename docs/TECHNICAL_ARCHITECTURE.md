# Technical architecture

```
Browser / installed PWA / Android TWA
  │  React app (web/dist), service worker (offline shell, trip packs, tiles, push)
  ▼
FastAPI (one process)  ── serves web/dist and /api/*
  ├─ public.py   search, places, destination, forecast, alerts, route, plan, help, emergency
  ├─ planner.py  rules planner ── climate.py (climate.npz) ── geo.py (aagah.sqlite, read-only)
  ├─ live.py     Open-Meteo forecast + elevation │ NDMA SACHET CAP (10-min loop, in memory) │ OSRM
  ├─ ai.py       Claude Messages API (optional) — sees plan digests only
  ├─ auth.py     sessions (httpOnly cookie), Google OAuth, email link, phone OTP (sms.py → MSG91)
  ├─ trips.py, safety.py, push.py   user DB (SQLAlchemy; SQLite or PostgreSQL)
  ├─ shop.py + kit/                 Instamart MCP (OAuth PKCE) — never sent to AI
  └─ background loops: warnings refresh, overdue check-ins, trip-warning push
```

## Data
- **Static, rebuilt by `data/build/`:** climate per 0.25° cell × 52 weeks (rainy, heavy, hot, cold) from IMD
  gridded data 2000–2025; 19,238 PINs, 155k post offices, 18k Wikidata places, ~129k OSM help points,
  district boundaries. Served read-only; search uses SQLite FTS5.
- **User DB tables:** users, sessions, login_tokens, phone_codes, contacts, trips (request + plan JSON,
  share_token), checkins, push_subs, trip_alerts.
- **Live, cached in memory:** forecasts (TTL), SACHET alerts, routes.

## Design rules already in the code
- Swiggy data never reaches the AI; checkout never retried; confirmation required.
- Claude output is limited to settings and prose from supplied data.
- Official alert severity and sender are passed through unchanged.

## Known architectural limits
- Single process: in-memory rate limits, alert store and jobs. Scaling out needs a shared store (Redis or the
  DB) and one job runner.
- No migration tool; schema changes are hand-written in `db._migrate`.
- SQLite user DB is fine for a pilot; PostgreSQL (already supported by URL) for production.
- PostGIS is not needed today: spatial queries run on KD-trees and shapely over static data. Revisit if
  user-generated geodata (reports, live locations) grows.
