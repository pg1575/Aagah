# Feature inventory and status

**Status labels**

- **Working (tested):** exercised end to end here, with live public data where it applies.
- **Working (unit):** covered by automated tests only.
- **Partial:** works, with gaps listed.
- **Blocked:** needs credentials, approval or licences.
- **Not implemented**

Tested on 16 December 2026 in headless Chromium (desktop and six emulated phones and tablets) plus pytest (81 tests). No real device was used.

| Area | Feature | Status | Notes |
|---|---|---|---|
| Home | 3D India weather year (rain, heavy rain, heat, cold; play, hover, tap) | Working (tested) | Flash fixed; still needs confirming on the owner's Retina Mac |
| Home | Flat 2D fallback / battery-light mode | Working (inspected) | |
| Search | PIN, town, district, place, Hindi names | Working (tested) | `manali`, `मनाली` and `110001` all work |
| Search | Misspellings, sound-alike spellings, old names, Hindi script, states | Working (unit + live) | manaly, kulu, hrishikesh, simla, banglore, bombay, pondicheri, ऋषिकेश; states open Explore |
| Place page | 52-week climatology, best months, places nearby, help nearby, district map | Working (tested) | |
| Place page | 16-day forecast grouped by lead time, with source and update time | Working (tested) | New |
| Place page | "Safety here": official warnings, nearest help, hazards in the record, moderated reports, what is not known; each part labelled by source | Working (tested) | New |
| Community reports | Report a problem; moderation queue on /admin; labels; expiry; personal-details check | Working (unit + browser) | New |
| Facilities | 158k OpenStreetMap hospitals, clinics, pharmacies, police, fire, fuel, toilets, EV charging with address, hours, operator | Working (tested) | Phone and current hours via Google Places on tap: blocked on `GOOGLE_MAPS_API_KEY` |
| Place page | Credited Wikimedia Commons photo | Working (tested) | Only for places with their own Wikidata photo and a free licence |
| Explore | Places with comfortable weather by month, state and kind | Working (tested) | Photo licences shipped for 7,435 places |
| Planner | Rules planner: days, indoor stops on wet days, rest days at altitude, snowbound places left out, long drives split | Working (unit + tested) | |
| Planner | Departure time, car or motorcycle | Working (tested) | New |
| Journey | Arrival-time forecast per waypoint, official warnings matched by place and time, fog, rain, snow, ice, wind, heat, darkness, hill road, long drive, route options | Working (tested, live) | New. Road status is never checked: stated everywhere |
| Journey | Alternative routes | Partial | Depends on OSRM returning alternatives; the public demo often returns one |
| Risk | Trip risk summary: worst finding, sources, confidence, limitations | Working (unit + tested) | New |
| Trips | Save, refresh, delete | Working (unit) | |
| Hindi | Whole interface except the staff page | Working (browser, iPhone SE) | Data, official warning text and messages to other phones stay as published |
| Offline check-in | 'I'm OK' kept offline with its time, sent on reconnect | Working (browser) | |
| Trips | Refresh offers itinerary changes for approval; earlier versions kept | Working (unit) | New |
| Family links | View-only link, expiry, revocation | Working (unit) | New expiry; family sees the plan, warnings and check-in status, not live location |
| Check-ins | Due → reminder push → grace → contacts emailed "missed check-in" → "checked in" follow-up | Working (unit) | Email goes to the log until SMTP is set up |
| SOS | Call 112 (dialler), share location, SMS, copy message, email contacts with confirm, "I'm OK", last-known location, offline notice, help nearby | Working (tested in browser) | Email blocked on SMTP; SMS sending from the server not built (needs DLT) |
| Warnings centre | All India, near me, recently cancelled; filters by hazard, severity, issuer and text | Working (tested) | State filter is by issuer or text; SACHET has no clean state field |
| Push | Trip warnings, check-in reminders | Partial | Code paths tested with a stub; real delivery needs HTTPS and a VAPID key |
| Offline | App shell, saved trip pack, emergency numbers, last-known location | Partial | Inspected; not tested on a device |
| AI planner | Words → planner settings → rules plan → summary; trip Q&A with data tools | Blocked | Needs `ANTHROPIC_API_KEY`; tested with a stand-in only. Token counts now recorded |
| Sign-in | Email link, phone OTP, Google | Partial / Blocked | Email link works in development; SMS needs MSG91 and DLT; Google needs an OAuth client |
| Account | Delete account; sign out on all devices; notification preferences and quiet hours | Working (unit) | Preferences UI on Account page |
| Security | Rate limits, CSP, HSTS, X-Frame-Options, daily retention | Working (unit + browser) | |
| Devices | Phone and tablet layouts (6 emulated devices, 12 pages) | Working (emulated) | Real devices still to test for push, GPS and background |
| Trip kit | Instamart matching, review, cart, UPI or cash checkout, new address | Blocked | Works against the local stub only; Swiggy approval needed |
| Operations | `/admin`: sources, warnings, notifications, check-ins, AI usage, integrations, audit log; roles | Working (tested) | New |
| Android | Trusted Web Activity | Blocked | Needs Play Console, signing key and a domain |
| iOS | Installable PWA from Safari | Not tested | See `PLATFORM_LIMITATIONS.md` |
