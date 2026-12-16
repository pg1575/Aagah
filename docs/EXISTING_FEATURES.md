# Existing features and their status

Status key: **Verified** (fully working and tested), **Partial**, **UI only**, **Backend incomplete**,
**Integration unavailable**, **Not implemented**, **Broken**, **Blocked** (needs outside credentials or approval).
"How checked": T = tested in a browser or automated test; I = inspected only.

| # | Area | Feature | Status | How checked | Notes |
| --- | --- | --- | --- | --- | --- |
| 1 | Home | 3D India of weekly climate (rain, heavy rain, 40 °C, cold nights), play/scrub year, hover, tap, fly-to | Verified | T | Context-loss recovery, last frame kept, redraw after resize, tooltip kept mounted, flat-map switch, `?debug3d` panel. The owner's Mac had never rebuilt the web app (see run-local.sh); white flashes not yet re-checked there |
| 2 | Home | Flat 2D fallback (battery-light or no WebGL) | Verified | T | |
| 3 | Search | PIN, town (155k post offices), district, 18k places; English; FTS prefix search | Verified | T | Hindi script search only where Wikidata has Hindi labels; no fuzzy/misspelling search |
| 4 | Place page | 52-week strips, best months, 16-day forecast, warnings in force, map with district outline, places and help nearby, 3D close-up | Verified | T | Forecast lacks source/time/uncertainty labels |
| 5 | Explore | Places comfortable in a month, by state and kind | Verified | T | |
| 6 | Planner | Rules plan: risk level and notes, day grouping, indoor stops on wet days, altitude rest days, winter snowbound rule, long-drive split, packing list | Verified | T | |
| 7 | Planner | Road route (OSRM) with hill and heavy-rain stretches and warnings at sample points | Partial | T | One route; climate not forecast; no arrival times; no per-stretch view |
| 8 | AI | Claude planner (words → settings → rules plan → summary) and trip assistant with tools | Blocked | T (stand-in) | Needs `ANTHROPIC_API_KEY`; no token/cost tracking |
| 9 | Accounts | Email link sign-in | Partial | T (dev) | Needs SMTP to send |
| 10 | Accounts | Phone OTP (hashed, 10 min, 5 tries, rate-limited) | Blocked | T (dev) | Needs MSG91 + DLT template |
| 11 | Accounts | Google sign-in | Blocked | I | Needs OAuth client |
| 12 | Accounts | Data export, account deletion, sign out | Verified | T | Sign out is this device only; no "sign out everywhere" |
| 13 | Trips | Save, list, refresh forecast and warnings, delete | Verified | T | No itinerary versions |
| 14 | Trips | Family view-only link: expires (default 3 days after the trip, or 1–30 days), new link replaces old, turn off, view count | Verified | T (unit + browser) | |
| 15 | Safety | Contacts (max 5) | Verified | T | |
| 16 | Safety | Check-in timer; at the due time a push reminder to the traveller; contacts emailed 15 min later (AAGAH_CHECKIN_GRACE_MIN); "checked in safely" follow-up; screen says how many contacts were really emailed | Verified | T (unit + browser) | Contacts get email only (SMS needs MSG91/DLT); push needs notifications on |
| 17 | Safety | SOS: call 112 (opens dialler), share location, SMS (opens SMS app), copyable message with map link and time, last known location with its time when GPS fails, email contacts with exact result, nearest help, emergency numbers | Verified | T (browser, both themes) | Emails need SMTP; the screen says so when none is set up |
| 18 | Safety | Help directory: ~129k OSM hospitals, clinics, pharmacies, police, fire + Wikidata/GeoNames | Verified | T | No phone numbers, hours or verification dates |
| 19 | Warnings | NDMA SACHET CAP feed with polygons, all-India and by location; alert log with lifecycle (in force, replaced, withdrawn, expired, drill), revision chain, filters (severity, type, status, period, text), detail page with map, data source status page | Verified | T (7 unit/API tests + 60 browser checks, live SACHET) | One source (SACHET); source health is in memory and resets on restart |
| 20 | Warnings | Push when a warning covers a trip | Partial | T (unit) | Needs HTTPS for push; deduplicated per trip and alert |
| 21 | Offline | Service worker shell, cached data, offline trip pack with saved time, "last updated" on trips, stale warning when offline; new builds take over at once | Verified | T | |
| 22b | Notifications | Log of every email/push attempt with honest status (sent, accepted by push service, failed, not sent: no provider, no device); recipients masked; shown on the account page | Verified | T (unit + browser) | Push "accepted" is not proof of delivery; no SMS channel yet |
| 22 | Kit | Instamart: match, review, cart, confirm, Cash/UPI, new address, payment status | Blocked | T (stand-in) | Needs Swiggy approval; real tool schemas unverified |
| 23 | UI | Light and dark themes, Hindi, keyboard and screen-reader basics | Verified | T | Not every string translated (some page text English only) |
| 24 | Android | Trusted Web Activity project, builds AAB/APK, assetlinks endpoint | Blocked | T (build) | Needs domain, upload key, Play account |
| 25 | iOS | Installable PWA via Safari "Add to Home Screen" | Partial | I | Not tested on a device; push needs iOS 16.4+ home-screen install |
| 26 | Admin | Operations dashboard, roles, audit log | Not implemented | I | |
| 27 | Ops | Health endpoint, Dockerfile, security headers | Partial | T | No CI, monitoring, backups, staging |
| 30 | Admin | /admin: overview (accounts, trips, check-ins, warnings, messages, AI use, sources), all messages, users and roles (admin, moderator), audit log; personal data masked | Verified | T (unit + browser) | Roles start from AAGAH_ADMIN_EMAILS |
| 31 | Community | Traveller reports (road blocked, landslide, flooding, snow, fog, accident): moderated before showing, expire in 6–24 h, phone numbers and emails removed, rate-limited, shown on place and journey pages, never change risk levels | Verified | T (unit + browser) | Needs moderators to be useful |
| 32 | Places | Photos from Wikimedia Commons on place pages and cards, only with a verified free licence, credited; licence manifest at /api/images/manifest | Verified | T (unit + live Commons + browser) | See docs/IMAGE_LICENSING.md |
