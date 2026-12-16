# Aagah (आगाह): context for Claude Code

Aagah is a safety-first travel app for every PIN code in India. It shows what a trip week usually brings
(26 years of IMD records), the 16-day forecast and official warnings, then plans the trip around them, with
safety tools (check-ins, family links, SOS) and a trip kit ordered through Swiggy Instamart.
Owner: pg1575. Users are Indian travellers; the UI is English and Hindi.

## Stack and layout

- `api/` Python 3.12, FastAPI, SQLAlchemy 2 (user DB: SQLite by default), read-only SQLite + numpy for static data.
  - `aagah_api/main.py` app, background jobs, serves `web/dist`, `/.well-known/assetlinks.json`
  - `climate.py` weekly rain/heat/cold per 0.25° grid cell, month scores, trip signals
  - `geo.py` PINs, places, help points (OpenStreetMap + Wikidata + GeoNames), search (FTS5)
  - `live.py` Open-Meteo forecast, NDMA SACHET CAP warnings (msgType/status/references: replaced, withdrawn and
    test messages are not in force), OSRM routes
  - `alertlog.py` every warning seen, kept in `alert_records` with lifecycle, revision chain and filters
    (`/api/alerts/history`, `/api/alerts/{id}`); `sources.py` source registry + health from every request (`/api/sources`)
  - `journey.py` journey check: route stretches, forecast at arrival hour, warnings, climate, fuel/hospitals
    along the route (`POST /api/journey`; method in docs/RISK_METHODOLOGY.md)
  - `planner.py` rules planner (`make_plan`); `ai.py` Claude planner and trip assistant (off without a key)
  - `auth.py` Google, email link, phone OTP (`sms.py`, MSG91); `trips.py` (family links expire/renew/views),
    `safety.py` (check-in: remind traveller, then email contacts after the grace period; SOS), `push.py`
  - `admin.py` /api/admin/* (roles admin/moderator via `require_role`, AAGAH_ADMIN_EMAILS; audit log);
    `reports.py` traveller reports: moderated, expiring, scrubbed, never official, not counted in risk
  - `images.py` Commons photos: licence read per file, only PD/CC0/CC BY/CC BY-SA without restrictions, credited
    (`/api/images`, `/api/images/manifest`; docs/IMAGE_LICENSING.md)
  - `notify.py` notification log: every email/push attempt with an honest status, masked recipient (`/api/notifications`)
  - `db.py` timestamps use `UTCDateTime` (SQLite drops offsets); `_add_missing_columns` adds new nullable columns to old DBs
  - `shop.py` + `kit/` Instamart MCP client: matching, cart, checkout (Cash or UPI), new addresses
  - `data/` built `climate.npz` and `aagah.sqlite` (do not edit by hand; rebuild with `data/build/`)
- `web/` Vite 6, React 19, TypeScript, react-router 7, three.js (3D India), MapLibre, PWA (vite-plugin-pwa injectManifest)
  - `src/three/MonsoonScene.ts` the 3D scene (InstancedMesh columns, night/day looks, context-loss recovery)
  - `src/components/MonsoonHero.tsx` home hero; `CompactScene.tsx` close-up on place pages; `MapView.tsx`
  - `src/pages/*` Home, Destination, Explore, Plan, Journey, Trips, Trip, Kit, Shared, Sos, Alerts
    (alert centre), AlertDetail, Sources (/status), Admin (/admin), Account, About
  - `src/styles.css` all styles; light theme in `:root`, dark in `:root[data-theme='dark']` (colour tokens only)
  - `src/lib/strings.ts` English and Hindi strings; `lib/app.tsx` user, language, theme, battery-light mode
- `stub_server/` local stand-in for Swiggy's Instamart MCP (not Swiggy). Includes UPI and create_address.
- `android/` Trusted Web Activity for the Play Store (see `android/README.md`).
- `data/build/` scripts that rebuild every data file from IMD, GeoNames, Wikidata, OpenStreetMap (HDX), DataMeet.

## Commands

```
./run-local.sh                              # pull, build web, start API (what the owner uses on the Mac)
cd web && npm ci && npm run build          # the API serves web/dist
cd api && python3.12 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
cd api && uvicorn aagah_api.main:app --port 8000      # http://localhost:8000
cd api && pytest -q                         # 60 tests; live services replaced by fixtures in api/tests/fixtures
python -m stub_server.instamart_stub        # from repo root, for the trip kit (http://127.0.0.1:8765)
cd web && npm run dev                       # http://localhost:5173, proxies /api to :8000
qa/run_browser_checks.sh                    # browser checks against a running server (see qa/README.md)
```
Settings are environment variables; see `.env.example`. Without SMTP/SMS keys, sign-in links and codes appear
on screen in development. Without `ANTHROPIC_API_KEY` the AI planner is hidden.

## Rules to keep

- Swiggy/Instamart: the traveller reviews every item and confirms items, total and address before checkout;
  checkout is never retried (after a lost reply, check `get_orders`); never set `confirmDuplicate`; show the
  "Powered by Instamart" badge; no AI model ever receives Swiggy data. UPI money goes from the traveller's UPI
  app straight to Swiggy; Aagah never holds money.
- Claude (ai.py) only turns words into planner settings and writes from the plan and the data tools; it must not
  invent weather, warnings, places, prices or phone numbers.
- Never commit secrets: `.env`, keystores (`*.jks`), `api/vapid_private.pem`, `api/aagah_user.sqlite*`.
- Map rules: OpenStreetMap national boundary layers are hidden; India's outline comes from Census boundaries.
- Photos only through `images.py` (never scraped); show the credit line with every photo.
- Credit data sources where they are shown (OpenStreetMap ODbL, GeoNames CC BY, IMD, NDMA, Open-Meteo).
- UI copy: plain, sentence case, no jargon; every new string goes in both English and Hindi in `strings.ts`.
- Colours only through the CSS tokens so both themes keep working; check both themes after UI changes.
- Run `pytest -q` and `npm run build` (it type-checks) before committing.

## Current state (December 2026)

Built and tested: 3D home (light/dark), search, place pages, explore, rules planner, AI planner (tested with a
scripted stand-in only), trips, family links, check-ins, SOS with ~129k OpenStreetMap help points, warnings and
push, trip kit with UPI and new addresses (against the stub only), phone/Google/email sign-in, Hindi, Android TWA.

Open issues:
- The 3D home map flashed white on a Retina Mac in Chrome. The owner's Mac had never rebuilt `web/dist` after the
  first clone (`cd web` failed from inside `api/`) and the service worker kept the old build; both fixed
  (run-local.sh; skipWaiting + clientsClaim; build stamp in the footer). Map hardening: no MSAA on high DPI, ~5 MP
  buffer cap, preserveDrawingBuffer, redraw after resize, tooltip always mounted, rebuild after context loss, flat
  map after 4 losses, user switch "Show flat map". If it persists, ask for a screenshot of `/?debug3d`.
- Swiggy's real `get_payment_options`, `check_payment_status` and `create_address` argument names are guessed
  from the stub; verify against Swiggy's tool schemas in staging.

Not live yet (needs the owner's accounts): hosting with HTTPS and a domain, Google OAuth client, SMTP,
MSG91 + DLT templates, Anthropic API key, Swiggy Builders Club approval and official logo, Google Play account
and upload key, commercial terms for IMD data and Open-Meteo, a self-hosted OSRM.

CI: `.github/workflows/ci.yml` (pytest, web build, secret grep, Docker build). Security headers and CSP live in
`main.py`; any new outside host (images, tiles, APIs) must be added to the CSP or the browser will block it.

Docs: `docs/` holds the audit, research, risk methodology and roadmap (`IMPLEMENTATION_ROADMAP.md` is the order of work;
`FINAL_IMPLEMENTATION_REPORT.md` is where it stands; `BUG_REGISTER.md` lists fixed and open bugs).
