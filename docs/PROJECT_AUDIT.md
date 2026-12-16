# Project audit

Date: 16 December 2026. Commit audited: `313993b`. Auditor: Claude (Claude Code session, cloud workspace).

## How this audit was done

- **Read:** every Python module in `api/aagah_api`, the scene, components and pages in `web/src`, the stub
  server, the Android project, `Dockerfile`, `.env.example`, `README.md`.
- **Ran:** `pytest -q` (33 passed); `npm run build` (type-check and build pass); the API with the built web
  app; scripted browser runs in headless Chromium (Playwright, SwiftShader GPU).
- **Browser flows exercised end to end** during development and this audit: search, place page, explore,
  rules plan, AI plan and trip assistant (Claude replaced by a scripted stand-in), email and phone sign-in in
  development mode, saving a trip, contacts, check-in, family link, SOS with geolocation, warnings page, trip
  kit against the local Instamart stand-in (connect, new address, cart, UPI with the stand-in's test payment
  page), light/dark themes, Hindi, battery-light mode, 3D context loss and recovery.
- **Not run:** anything needing real credentials (Google OAuth, SMTP, MSG91, Anthropic, Swiggy, Play
  Console), a real phone, iOS Safari, a real Mac GPU, production hosting, load tests.

"Tested" in these documents means exercised as above. "Inspected" means read, not run.

## Technology in use

| Layer | Technology |
| --- | --- |
| Web app | React 19, TypeScript 5.8, Vite 6, react-router 7, three.js 0.177, MapLibre GL 5, vite-plugin-pwa (Workbox 7) |
| API | Python 3.12, FastAPI, SQLAlchemy 2, httpx, numpy, scipy (KD-trees), shapely |
| Static data | Read-only SQLite with FTS5 (`aagah.sqlite`, 53 MB) and `climate.npz` |
| User data | SQLite by default (`AAGAH_DATABASE_URL` accepts PostgreSQL) |
| Jobs | asyncio loops in the API process: warnings refresh (10 min), overdue check-ins, trip-warning push |
| Push | Web Push with VAPID (pywebpush) |
| AI | Anthropic Messages API over httpx (`ai.py`), off without a key |
| Commerce | Swiggy Instamart MCP client (`mcp` package), local stand-in in `stub_server/` |
| Android | Trusted Web Activity (androidbrowserhelper 2.5), Gradle 8, AGP 8.7 |
| Deploy | One Docker image (Node build stage, Python runtime), `/data` volume |

## Headline findings

1. The core travel journey works end to end on the web: search → place → plan → save → share → check in → SOS.
2. **Journey analysis is thin.** The route is one OSRM route. Hazards come from the 26-year climate figures and
   warnings in force now, sampled every ~10 km. There is no arrival-time weather along the route, no per-stretch
   risk, and no fuel or medical stops on the way. This is the biggest gap against the brief (section 6).
3. **Warnings are not stored.** NDMA SACHET alerts live in memory and are replaced every 10 minutes: no history,
   no revisions, no cancelled or expired state, no filters beyond location. Only SACHET is a source.
4. **Freshness and source labels are uneven.** Forecast cards don't show source, update time or uncertainty.
   The warnings feed does show its update time.
5. **Sharing is permanent until revoked.** Family links never expire. Check-ins escalate straight to contacts at
   the due time, with no reminder to the traveller first.
6. **No admin or operations view** and no audit log. Source failures appear only in server logs.
7. **No CI, no migrations framework** (one hand-written migration in `db.py`), in-memory rate limits (fine
   for one process, wrong for several).
8. **Most launch blockers are external accounts and licences**, listed in `MISSING_FEATURES.md`.

See `EXISTING_FEATURES.md` for the status of each feature, `MISSING_FEATURES.md` for gaps,
`TECHNICAL_ARCHITECTURE.md` for how it fits together, and `IMPLEMENTATION_ROADMAP.md` for the order of work.
