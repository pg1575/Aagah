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
| 14 | Trips | Family view-only link, revoke | Verified | T | Links never expire |
| 15 | Safety | Contacts (max 5) | Verified | T | |
| 16 | Safety | Check-in timer, overdue email to contacts, "checked in safely" follow-up | Partial | T | No reminder before escalation; email only |
| 17 | Safety | SOS: call 112, share location by WhatsApp/SMS, email contacts, nearest help, emergency numbers | Verified | T | Emails need SMTP; no copyable message or last-known-location time |
| 18 | Safety | Help directory: ~129k OSM hospitals, clinics, pharmacies, police, fire + Wikidata/GeoNames | Verified | T | No phone numbers, hours or verification dates |
| 19 | Warnings | NDMA SACHET CAP feed with polygons, all-India and by location; alert log with lifecycle (in force, replaced, withdrawn, expired, drill), revision chain, filters (severity, type, status, period, text), detail page with map, data source status page | Verified | T (7 unit/API tests + 60 browser checks, live SACHET) | One source (SACHET); source health is in memory and resets on restart |
| 20 | Warnings | Push when a warning covers a trip | Partial | T (unit) | Needs HTTPS for push; deduplicated per trip and alert |
| 21 | Offline | Service worker shell, cached data, offline trip pack, SOS works offline once opened | Partial | T | No "last synced" or stale labels |
| 22 | Kit | Instamart: match, review, cart, confirm, Cash/UPI, new address, payment status | Blocked | T (stand-in) | Needs Swiggy approval; real tool schemas unverified |
| 23 | UI | Light and dark themes, Hindi, keyboard and screen-reader basics | Verified | T | Not every string translated (some page text English only) |
| 24 | Android | Trusted Web Activity project, builds AAB/APK, assetlinks endpoint | Blocked | T (build) | Needs domain, upload key, Play account |
| 25 | iOS | Installable PWA via Safari "Add to Home Screen" | Partial | I | Not tested on a device; push needs iOS 16.4+ home-screen install |
| 26 | Admin | Operations dashboard, roles, audit log | Not implemented | I | |
| 27 | Ops | Health endpoint, Dockerfile, security headers | Partial | T | No CI, monitoring, backups, staging |
