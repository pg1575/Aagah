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
  - `live.py` Open-Meteo forecast (daily and hourly), NDMA SACHET CAP warnings (cancel, test filter, collapse,
    freshness), OSRM routes with alternatives; every call goes through `_get`, which records source health
  - `risk.py` findings and the worst-finding roll-up; `journey.py` road risk at arrival time (see docs/RISK_METHODOLOGY.md)
  - `notify.py` idempotent email/push with a delivery log; `images.py` Commons photos with licences; `admin.py` /admin
  - `planner.py` rules planner (`make_plan`); `ai.py` Claude planner and trip assistant (off without a key)
  - `auth.py` Google, email link, phone OTP (`sms.py`, MSG91); `trips.py`, `safety.py`, `push.py`
  - `shop.py` + `kit/` Instamart MCP client: matching, cart, checkout (Cash or UPI), new addresses
  - `data/` built `climate.npz` and `aagah.sqlite` (do not edit by hand; rebuild with `data/build/`)
- `web/` Vite 6, React 19, TypeScript, react-router 7, three.js (3D India), MapLibre, PWA (vite-plugin-pwa injectManifest)
  - `src/three/MonsoonScene.ts` the 3D scene (InstancedMesh columns, night/day looks, context-loss recovery)
  - `src/components/MonsoonHero.tsx` home hero; `CompactScene.tsx` close-up on place pages; `MapView.tsx`
  - `src/pages/*` Home, Destination, Explore, Plan, Trips, Trip, Kit, Shared, Sos, Alerts, Account, About
  - `src/styles.css` all styles; light theme in `:root`, dark in `:root[data-theme='dark']` (colour tokens only)
  - `src/lib/strings.ts` English and Hindi strings; `lib/app.tsx` user, language, theme, battery-light mode
- `stub_server/` local stand-in for Swiggy's Instamart MCP (not Swiggy). Includes UPI and create_address.
- `android/` Trusted Web Activity for the Play Store (see `android/README.md`).
- `data/build/` scripts that rebuild every data file from IMD, GeoNames, Wikidata, OpenStreetMap (HDX), DataMeet.

## Commands

```
cd web && npm ci && npm run build          # the API serves web/dist
cd api && python3.12 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
cd api && uvicorn aagah_api.main:app --port 8000      # http://localhost:8000
cd api && pytest -q                         # 81 tests; live services replaced by fixtures in api/tests/fixtures
node web/e2e/smoke.mjs http://localhost:8000   # browser smoke + SOS checks (needs Playwright; server with AAGAH_DEV=1)
python -m stub_server.instamart_stub        # from repo root, for the trip kit (http://127.0.0.1:8765)
cd web && npm run dev                       # http://localhost:5173, proxies /api to :8000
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
- Credit data sources where they are shown (OpenStreetMap ODbL, GeoNames CC BY, IMD, NDMA, Open-Meteo).
- UI copy: plain, sentence case, no jargon; every new string goes in both English and Hindi in `strings.ts`.
- Colours only through the CSS tokens so both themes keep working; check both themes after UI changes.
- Run `pytest -q` and `npm run build` (it type-checks) before committing.
- Trust rules (tests in `api/tests/test_trust.py`; never weaken them to pass a build):
  - an official warning's severity is shown as issued;
  - the overall risk is the WORST finding, never an average;
  - "nothing found" is never "safe"; road status is always "not checked";
  - a stale or failed warning feed is shown as such, never as "no warnings";
  - "accepted by the mail server" is not "delivered";
  - missed check-in is not SOS;
  - all trip times are in IST.
- Never create WebGL contexts in render paths (see the 3D flash fix).
- Docs live in `docs/`: audit, features, risk methodology, QA plan, bug register, deployment, licensing research.

## Current state (December 2026)

Built and tested: 3D home (light/dark), search, place pages, explore, rules planner, AI planner (tested with a
scripted stand-in only), trips, family links, check-ins, SOS with ~129k OpenStreetMap help points, warnings and
push, trip kit with UPI and new addresses (against the stub only), phone/Google/email sign-in, Hindi, Android TWA.

Added in December 2026 (see docs/PROJECT_AUDIT.md): journey risk at arrival time, trip risk summary, warning
freshness and cancel handling, check-in reminder and grace period, delivery log, expiring family links, honest SOS,
itinerary change proposals, Commons photos, /admin.

Also added: forgiving search (`fuzzy.py`), full Hindi interface, facilities with addresses (`facilities.py`,
`facilities.sqlite`; Google Places phone/hours on tap with `GOOGLE_MAPS_API_KEY`), safety profile and moderated
reports (`reports.py`), rate limits/CSP/retention (`security.py`), notification preferences and quiet hours,
offline "I'm OK" queue, photo licences shipped (7,435 usable). Layout check: `node web/e2e/devices.cjs`.

Open issues (full list in docs/BUG_REGISTER.md and docs/MISSING_FEATURES.md):
- Staff tool to mark facilities verified; staff advisories; more hazard sources (INCOIS, USGS/NCS, CPCB);
  accessibility audit; real-device testing (push, GPS, background).
- The 3D home map flashed white in Chrome (graphics context dropped, then rebuilt). Root cause: `webglOK()` in
  `MonsoonHero.tsx` opened a new WebGL context on every render (every hover move and week tick); Chrome keeps
  about 16 and drops the oldest, often the map's ("Too many active WebGL contexts" in the console). Now checked
  once and the test context freed. e0c1ea0's memory limits stay as a safeguard. Never create WebGL contexts in
  render paths. Not yet confirmed on the owner's Mac.
- Swiggy's real `get_payment_options`, `check_payment_status` and `create_address` argument names are guessed
  from the stub; verify against Swiggy's tool schemas in staging.

Name clash: ClimMaTech already markets an "Aagah" flood-warning app (docs/COMPETITOR_RESEARCH.md).

Not live yet (needs the owner's accounts): hosting with HTTPS and a domain, Google OAuth client, SMTP,
MSG91 + DLT templates, Anthropic API key, Swiggy Builders Club approval and official logo, Google Play account
and upload key, commercial terms for IMD data and Open-Meteo, a self-hosted OSRM.
