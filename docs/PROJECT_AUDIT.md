# Project audit

Date: 16 December 2026. Scope: the whole repository at commit `313993b` (before this work), then each change since.

**How it was checked**

- **Tested** means run here against live services: NDMA SACHET, Open-Meteo, OSRM and Wikimedia Commons, reached through the session's allow-list. Tests used headless Chromium, the API and the pytest suite.
- **Inspected** means read in the code but not exercised.
- Nothing was tested on a real phone, on iOS, or with real SMTP, SMS, Google OAuth, Anthropic or Swiggy credentials, because none exist in this environment.

## 1. Stack (unchanged; no reason found to replace it)

| Layer | Technology | Notes |
|---|---|---|
| Web app | Vite 6, React 19, TypeScript, react-router 7 | Code-split pages; PWA via vite-plugin-pwa (injectManifest, Workbox) |
| 3D home | three.js InstancedMesh, about 5,000 columns | Loaded after first paint; flat 2D fallback and battery-light mode |
| Maps | MapLibre GL + OpenFreeMap tiles | India outline from Census boundaries; OSM national boundaries hidden |
| API | Python 3.12, FastAPI, SQLAlchemy 2 | One process serves the API and `web/dist` |
| User data | SQLite (WAL) by default; Postgres through `AAGAH_DATABASE_URL` | Small built-in migrations (`db._migrate`, `db._add_columns`) |
| Static data | `aagah.sqlite` (55 MB, read-only), `climate.npz` | 19,238 PINs, 155,541 post offices, 637 districts, 18,122 places, 138,061 help points, 641 boundaries, FTS5 search |
| Live data | Open-Meteo, NDMA SACHET CAP, OSRM, Wikimedia Commons | In-memory TTL caches; background jobs inside the API process |
| Android | Trusted Web Activity in `android/` | Not built or installed here |

## 2. Findings before this work

Severity is about the risk to a traveller: **Critical** means safety-relevant and misleading.

| # | Finding | Severity | Evidence | Status |
|---|---|---|---|---|
| A1 | The trip risk level ignored official warnings: a Delhi→Manali plan was "medium" while avalanche and dense-fog warnings covered the route | Critical | Live plan, 16 Dec | Fixed: the trip level is the worst finding, warnings included |
| A2 | When the warning feed failed, pages said "No warnings in force" | Critical | `WarningsList`, `Destination.tsx` caught errors as `[]` | Fixed: stale and failed states are shown; the API returns `stale` |
| A3 | Route checks used climatology only: no forecast at the time the traveller passes each place | High | `planner.route_with_hazards` | Fixed: `journey.py` |
| A4 | One email failure in the overdue-check-in job could stop the job after check-ins were already marked "alerted", so contacts were never told | Critical | `safety.check_overdue` | Fixed: notification log, isolation, retries |
| A5 | Contacts were emailed the minute a check-in fell due, with no reminder or grace period, and the email did not say a missed check-in is not an emergency | High | `safety.py` | Fixed |
| A6 | Family links never expired | High | `trips.share_trip` | Fixed: always expire; revocation issues a new token |
| A7 | SOS reported "Emailed N contacts" when the mail server had only accepted the message; "Call 112" did not say it only opens the dialler; no last-known location when GPS failed; no confirm step; no "I'm OK" | High | `Sos.tsx`, `safety.sos` | Fixed |
| A8 | Re-sent SACHET warnings appeared several times (the same Kullu avalanche warning ×3) | Medium | Live feed | Fixed: collapsed per place, latest wins |
| A9 | CAP `Cancel`, `Test` and `Exercise` messages were not handled | High | `live.parse_cap` | Fixed |
| A10 | Trip warning notifications fired for warnings that expire before the trip starts | Medium | `push.match_alerts` | Fixed: validity window overlap |
| A11 | Forecast: one network error meant no forecast, and the error was logged as an empty string | Medium | Live run | Fixed: one retry, typed errors, source health |
| A12 | Times were shown in the viewer's time zone, so a 6 am IST departure read "12:30 am" abroad | High | Playwright (UTC browser) | Fixed: IST everywhere |
| A13 | 3D map flashed white: a new WebGL context was created on every render | Medium | Reproduced: 118 contexts in 5 s | Fixed in `7ce7303` |
| A14 | Refreshing a trip silently replaced the itinerary | Medium | `trips.refresh_trip` | Fixed: material changes become a proposal; versions kept |
| A15 | Search does not handle misspellings ("manaly" returns nothing) | Medium | API | **Open** |
| A16 | Hindi: most page text is hard-coded English; only navigation and form strings are translated | Medium | `strings.ts` vs pages | **Open** |
| A17 | No general API rate limit (only AI, phone codes, SOS); no "sign out of all devices" | Medium | Code | **Open** |
| A18 | Help points (OSM) have no phone, hours or verification date; the UI now says so | Medium | `help` table columns | **Open** (data) |
| A19 | Place photos existed in the data (7,654 Commons file names) but were never shown | Low | `places.image` | Fixed: credited photos |
| A20 | No operations or admin view; source failures were visible only in logs | Medium | Code | Fixed: `/admin` |

## 3. External dependencies and their state

| Dependency | State here | Production blocker |
|---|---|---|
| NDMA SACHET CAP feed | Live, tested | Reuse terms unknown: write to NDMA |
| Open-Meteo forecast and elevation | Live, tested | Free tier is non-commercial: paid plan or self-host |
| OSRM public demo | Live, tested; often returns one route only | Not for production: self-host an India extract |
| Wikimedia Commons | Live; **rate-limited (429) from shared IPs** | Use the build-time licence file (`fetch_image_licences.py`) |
| IMD gridded climatology (2000–2025) | Shipped data | Commercial use needs IMD permission |
| SMTP, MSG91, Google OAuth, VAPID keys, Anthropic | Not configured; development fallbacks used | Owner's accounts |
| Swiggy Instamart MCP | Local stub only | Builders Club approval |
| Domain, HTTPS hosting, Play Console | None | Owner |

## 4. Not tested (and why)

- Real phones (iOS Safari, Android Chrome, the TWA build), push delivery, background behaviour: no devices here.
- Google, SMS and real email sign-in: no credentials.
- Claude-powered planner: no API key. The existing tests use a scripted stand-in.
- Swiggy checkout: stub only.
- Load, security penetration and restore drills.

See `QA_MASTER_TEST_PLAN.md` for what each still needs, and `BUG_REGISTER.md` for every issue with its status.
