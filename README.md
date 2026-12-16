# Aagah (आगाह): travel India forewarned

Aagah is a safety-first travel app for every PIN code in India. It tells you what your trip week usually
brings (from 26 years of IMD records), what the next 16 days look like, and which official warnings are in
force, then plans the trip around it: day by day, road route, packing, a trip kit you can order, and
safety tools for when things go wrong.

It is an installable web app (PWA) for Android, iPhone and laptops, with a Python API.

## What it does

| Area | What the traveller gets |
| --- | --- |
| Home | India's weather year in 3D: about 5,000 columns, one per 25 km IMD grid square, for rainy days, heavy rain, 40 °C days or cold nights. Play or scrub the year, hover for any district, tap a column, or search to fly to a place. |
| Search | 19,238 PIN codes, 155,000 post-office towns, every district, and 18,000 places from Wikidata, in English and Hindi names. |
| Destination | The year at that place (52-week strips), weather-wise best months, a 16-day forecast, official warnings in force there, a map with the district outline, places nearby and help nearby. |
| Explore | Places whose weather is usually comfortable in a chosen month, by state and kind, ranked by how well known they are. |
| Journey | For road trips: when you will reach each place on the way (every ~75 km), the forecast for that hour, official warnings valid on that stretch at that time, fog, rain, snow, ice, wind, heat, darkness on hill roads and long drives, with route options. The overall risk is the most serious finding, never an average, and road status is always marked as not checked. |
| Plan | A rules-based plan (no AI): risk level and plain notes; day-by-day stops grouped by distance; indoor stops on wet days; rest days at altitude; snowbound passes left out in winter; long drives split with a night on the way; road route checked for hill and heavy-rain stretches and warnings; packing list; trip kit. |
| Trips | Save trips, refresh forecast and warnings, share a view-only family link, check in with a timer that emails your contacts if you're overdue, and save an offline trip pack. |
| SOS | Call 112, share your location by WhatsApp or SMS, email your contacts, nearest hospitals and police, all emergency numbers. Works offline once opened. |
| Warnings | Official alerts from NDMA SACHET (IMD, CWC, GSI, INCOIS, state authorities), all India or where you are, and push notifications when a warning covers one of your trips. |
| Trip kit | Matches the kit to Instamart products, you review and confirm every item, total and address, then order (Swiggy Builders Club MCP). Pay by UPI (open your UPI app or scan a QR; the money goes straight to Swiggy) or cash on delivery. Add a new delivery address, such as your hotel, without leaving Aagah. |
| AI planner | Describe a trip in your own words; Claude turns it into planner settings, the rules planner makes the plan, and Claude sums it up. Ask questions about any plan or saved trip; answers use the plan, nearby help, places and official warnings. Off unless `ANTHROPIC_API_KEY` is set. No Instamart data is ever sent to it. |
| Sign-in | Mobile number with an SMS code (MSG91), Google, or an email link. |
| Android | A Play Store app in `android/` (Trusted Web Activity); see `android/README.md`. |
| Everywhere | Light and dark themes: a sun/moon switch in the top bar, and Match phone / Light / Dark in Settings. The 3D India changes with it, from a white model under a pale sky to the monsoon night, and maps switch to a dark style. Hindi and English, battery-light mode (no 3D, no animations, maps on request), keyboard and screen-reader friendly. |

## Run it locally

```bash
# API (Python 3.11+)
cd api
pip install -r requirements.txt
uvicorn aagah_api.main:app --port 8000

# Web app (Node 20+), in another terminal
cd web
npm ci
npm run build          # the API serves web/dist at http://localhost:8000
# or, while editing:  npm run dev   (http://localhost:5173, proxies /api to port 8000)

# Optional: the local Instamart stand-in for the trip kit
python -m stub_server.instamart_stub      # from the repo root, serves http://127.0.0.1:8765
```

Open http://localhost:8000. Without SMTP settings, sign-in links appear on screen in development mode.

Tests: `cd api && pytest -q` (81 tests; live services are replaced by recorded responses in `api/tests/fixtures`),
and `node web/e2e/smoke.mjs http://localhost:8000` for browser and SOS checks. Documentation is in `docs/`
(start with `docs/PROJECT_AUDIT.md` and `docs/FINAL_REPORT.md`).

## Deploy

```bash
docker build -t aagah .
docker run -p 8000:8000 --env-file .env -v aagah-data:/data aagah
```

Put it behind HTTPS (required for sign-in cookies, the service worker and push). Settings are in `.env.example`:
Google OAuth client, SMTP, VAPID key, database URL, and the Instamart MCP address.

## How it is built

```
api/aagah_api/
  main.py        app, background jobs, serves the web app
  climate.py     weekly rain, heavy rain, heat and cold per grid cell; month scores; trip signals
  geo.py         PIN codes, places, help points, boundaries, search (SQLite, read-only)
  live.py        Open-Meteo forecast and elevation, NDMA SACHET warnings (CAP), OSRM routes
  planner.py     the rules-based trip planner
  auth.py        Google and email-link sign-in, sessions
  trips.py       saved trips and family links
  safety.py      contacts, check-ins, SOS emails, overdue job
  push.py        web push and trip-warning matching
  shop.py, kit/  trip kit and the Instamart MCP client
  data/          climate.npz and aagah.sqlite (built by data/build)
web/src/
  three/         the 3D India scene (three.js) with night and day looks, loaded after first paint
                 (add ?debug3d to the address to reach the scene from the browser console)
  pages/         Home, Destination, Explore, Plan, Trips, Trip, Kit, Shared, SOS, Alerts, Account, About
  styles.css     both themes as colour tokens: :root is light, :root[data-theme='dark'] is dark
  sw.ts          service worker: offline shell, offline trip packs, map tiles, notifications
stub_server/     local stand-in for Swiggy's Instamart MCP (not Swiggy)
data/build/      scripts that rebuild every data file from the sources below
```

## Data sources and what they allow

| Source | Used for | Licence and conditions |
| --- | --- | --- |
| IMD gridded rainfall (0.25°) and temperature (1°), 2000–2025 | Weekly climate figures | Check IMD's terms before commercial launch; the IMD API profile was filed as non-commercial |
| NDMA SACHET (CAP) | Official warnings | Public alerts; show the issuing agency, as the app does |
| Open-Meteo | 16-day forecast, route elevations | Free API is non-commercial; buy a plan or self-host before launch |
| OSRM public server | Road routes | Demo server, no SLA; run your own OSRM with an India extract |
| OpenFreeMap / OpenStreetMap | Map tiles | ODbL attribution shown on maps |
| Wikidata | Places and how well known they are | CC0 |
| OpenStreetMap via HOT exports on HDX | 129,000 hospitals, clinics, pharmacies, police and fire stations | ODbL: credit OpenStreetMap contributors (shown in the app) |
| GeoNames | PIN codes, post offices, elevations, stations, airports | CC BY 4.0: credit GeoNames |
| DataMeet Census 2011 boundaries | District outlines, India outline | Check the repository licence; outlines follow Census of India maps |
| Mukta (Ek Type) | Typeface | SIL Open Font License |

India's map rules: the app hides OpenStreetMap's national boundary lines and draws India's outline from
Census district boundaries. Before launch, confirm the depiction with a compliant map provider.

## Not done yet

- Going live needs your accounts: MSG91 with DLT templates (SMS codes), an Anthropic API key (AI planner),
  a Google Play developer account and your own upload key (Android), and Swiggy Builders Club approval.
- The argument names of Swiggy's `get_payment_options`, `check_payment_status` and `create_address` tools
  follow the local stand-in; check them against Swiggy's real tool schemas in staging.
- SMS to emergency contacts (check-ins and SOS use email); each SMS type needs its own DLT template.
