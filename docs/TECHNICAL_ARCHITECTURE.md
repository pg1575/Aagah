# Technical architecture

## Overview

```mermaid
flowchart LR
  subgraph Phone["Traveller's phone or laptop (PWA)"]
    UI[React app<br/>3D India, planner, trips, SOS]
    SW[Service worker<br/>offline shell, trip packs, tiles, push]
  end
  subgraph API["Aagah API (FastAPI, one process)"]
    PUB[public.py<br/>search, place, forecast, alerts, plan, journey]
    JR[journey.py + risk.py<br/>arrival-time risk, findings]
    PL[planner.py<br/>rules planner]
    LV[live.py<br/>sources, health, caches, SACHET store]
    TR[trips.py / safety.py<br/>trips, links, check-ins, SOS]
    NT[notify.py + push.py<br/>email, push, delivery log]
    IM[images.py<br/>Commons licences]
    AD[admin.py<br/>operations, audit]
    AI[ai.py<br/>Claude, optional]
    JOBS[[background jobs:<br/>warnings 10 min, trip matching 10 min, check-ins 1 min]]
  end
  STATIC[(aagah.sqlite + climate.npz<br/>read-only)]
  USERDB[(User DB<br/>SQLite / Postgres)]
  SACHET[NDMA SACHET CAP]
  OM[Open-Meteo]
  OSRM[OSRM]
  WC[Wikimedia Commons]
  SMTP[SMTP]
  WP[Web Push services]
  CL[Anthropic API]
  SW --- UI
  UI -->|HTTPS /api| PUB & TR & AD & IM & AI
  PUB --> PL --> JR --> LV
  LV --> SACHET & OM & OSRM
  IM --> WC
  NT --> SMTP & WP
  AI --> CL
  PUB & PL & JR --> STATIC
  TR & NT & AD & IM --> USERDB
  JOBS --> LV & NT
```

The API also serves the built web app from `web/dist`, so production needs a single container behind an HTTPS proxy.

## Modules (api/aagah_api)

| Module | Responsibility |
|---|---|
| `main.py` | App, routers, security headers, background jobs, SPA fallback, Android asset links |
| `config.py` | All settings from environment variables (see `.env.example`) |
| `db.py` | User data models; small, idempotent migrations at start |
| `geo.py` | PINs, places, help points, boundaries, FTS5 search (read-only SQLite) |
| `climate.py` | IMD weekly climatology per grid cell; month scores; trip signals |
| `live.py` | Outside sources through `_get` (one retry, health record): forecast, hourly forecast, elevation, OSRM routes with alternatives, SACHET store (CAP parse, cancel, test filter, collapse, freshness) |
| `risk.py` | Finding model, severity scale, worst-finding roll-up, official-warning mapping |
| `journey.py` | Road journey analysis at arrival time, route labels |
| `planner.py` | Rules planner; includes the journey and the trip risk summary |
| `trips.py` | Trips, refresh proposals and versions, expiring family links |
| `safety.py` | Contacts, check-in state machine, SOS and "I'm OK" |
| `notify.py` | Idempotent email sending and the delivery log |
| `push.py` | VAPID web push, trip warning matching (time-window aware) |
| `images.py` | Commons licence lookup, build-time licence file, caching, 429 back-off |
| `admin.py` | Staff roles, operations status, warning refresh, audit log |
| `ai.py` | Claude planner and trip Q&A (off without a key), daily limits, token counters |
| `auth.py`, `sms.py`, `mailer.py` | Sign-in (email link, phone OTP, Google); sending |
| `shop.py`, `kit/` | Instamart MCP client and kit rules |

## Data model (user DB)

| Table | Key fields |
|---|---|
| `users` | email, phone, name, google_sub, language |
| `sessions`, `login_tokens`, `phone_codes` | Sign-in; OTPs stored only as salted hashes |
| `trips` | request, plan (JSON), start, end, lat/lon, share_token, **share_expires**, **plan_history** {versions, pending} |
| `contacts` | name, phone, email (max 5 per user) |
| `checkins` | due, status (open → due → alerted; done/cancelled), **grace_minutes**, **reminded**, **escalated**, lat/lon at start |
| `push_subs` | endpoint, keys |
| `trip_alerts` | Which warnings were already notified per trip (dedup) |
| `notifications` | channel, purpose, masked target, **dedup_key (unique)**, status (accepted, logged_only, failed), detail, attempts |
| `audit_log` | Staff actor, role, action, detail |
| `image_meta` | Commons file → licence and credit (or null), fetched |

All user tables cascade on account deletion.

## API

The full schema is at `/api/docs` (OpenAPI) when the server runs. Main routes:

| Area | Routes |
|---|---|
| Public data | `GET /api/search`, `/api/states`, `/api/destination/{pin}`, `/api/place/{qid}`, `/api/resolve`, `/api/places`, `/api/forecast`, `/api/alerts` (`status=active\|cancelled`, returns `stale`), `/api/boundary`, `/api/help-near`, `/api/emergency`, `/api/images`, `/api/sources`, `/api/health` |
| Planning | `POST /api/plan`, `POST /api/journey`, `GET /api/route` (legacy) |
| Trips | `GET/POST /api/trips`, `GET/PATCH/DELETE /api/trips/{id}`, `POST /api/trips/{id}/refresh`, `POST /api/trips/{id}/proposal/accept`, `DELETE /api/trips/{id}/proposal`, `POST/DELETE /api/trips/{id}/share`, `GET /api/shared/{token}` |
| Safety | `GET/POST /api/contacts`, `DELETE /api/contacts/{id}`, `GET/POST /api/checkins`, `POST /api/checkins/{id}/done`, `POST /api/sos`, `POST /api/sos/ok` |
| Push | `GET /api/push/key`, `POST /api/push/subscribe`, `/unsubscribe`, `/test` |
| Account | `GET/PATCH/DELETE /api/me`, `/api/auth/*` |
| AI | `GET /api/ai/status`, `POST /api/ai/plan`, `POST /api/ai/ask` |
| Kit | `/api/shop/*` (Instamart MCP) |
| Staff | `GET /api/admin/status`, `POST /api/admin/refresh-warnings` |

## Freshness and caching

| Data | Cache | Stale after |
|---|---|---|
| SACHET warnings | In-memory store, refreshed every 10 min | 30 min, or any failed refresh → `stale` shown to users |
| Daily forecast | 1 h per 0.01° point | Source health "degraded" after 3 h without success |
| Hourly forecast (journeys) | 30 min | Same |
| Elevation | 30 days | — |
| Routes | 6 h | — |
| Commons licences | Build-time file, then user DB for 30 days | — |

## Scaling notes and recommended next steps

- **Single process:** background jobs run inside the API process, so run exactly one worker for jobs (`AAGAH_JOBS=1` on one instance, `0` on the others). Before scaling out, move the jobs to a separate worker and the queue to Postgres (`SELECT … FOR UPDATE SKIP LOCKED`) or Redis.
- **Database:** Postgres for user data in production. PostGIS is not needed yet: the static geodata is small enough for read-only SQLite with bounding-box queries and shapely, and SACHET polygons stay in memory. Reconsider PostGIS when warnings must be stored with history, or for state and district intersections at scale.
- **Self-hosted services:** run OSRM (India extract, car and motorcycle profiles) and a paid or self-hosted Open-Meteo; see `DATA_LICENSING_RESEARCH.md`.
