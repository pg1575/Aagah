# Bug register

Severity: **Blocker** (safety and trust), Major, Minor. Found on 16 December 2026 unless noted.

## Fixed

| ID | Bug | Severity | Fixed in |
|---|---|---|---|
| B1 | 3D map flashes white: a WebGL context was created on every render | Major | `7ce7303` |
| B2 | Trip risk level ignored official warnings on the route and at the destination | Blocker | `8a35c5a` |
| B3 | Empty or failed warning feed shown as "No warnings in force" | Blocker | `8a35c5a` |
| B4 | CAP Cancel, Test and Exercise messages not handled | Blocker | `8a35c5a` |
| B5 | Same warning listed several times (re-sent) | Minor | `8a35c5a` |
| B6 | Trip warning pushed for warnings that end before the trip | Major | `8a35c5a` |
| B7 | Forecast failed on the first transient error; empty log message | Minor | `8a35c5a` |
| B8 | Trip times shown in the viewer's time zone (UTC browser showed a 6 am IST departure as 12:30 am) | Blocker | `8a35c5a` |
| B9 | Header level "Some risk" disagreed with the risk summary "Low" | Major | `8a35c5a` |
| B10 | SMTP failure could stop the check-in job after marking check-ins "alerted": contacts never told | Blocker | `7475ef0` |
| B11 | Contacts emailed the moment a check-in fell due, with no reminder or grace | Major | `7475ef0` |
| B12 | Family links never expired | Major | `7475ef0` |
| B13 | SOS said "Emailed" when the mail server had only accepted the message; 112 button implied Aagah calls | Major | `7475ef0` |
| B14 | Refresh replaced the itinerary without asking | Major | `7475ef0` |
| B15 | "Severe" tag unreadable in the dark theme (white on light pink) | Minor | `8a35c5a` |
| B16 | Place pages 120–190 px wider than phone screens (forecast groups); month grid overflowed at 320 px; admin tables overflowed | Major | `7970f20` |
| B17 | Tap targets under 40 px: map zoom (29), week slider (28), measure switch (32) | Minor | `7970f20` |
| B18 | SOS bottom bar: pale pink text on white | Major | `7970f20` |
| B19 | Police points named with mapper notes ("No entry for foreigners…") | Major | `7970f20` (286 renamed "Police post") |
| B20 | Misspelt and old names found nothing (manaly, kulu, Bombay, Banglore) | Major | `52d1b59` |
| B21 | States not searchable | Minor | `52d1b59` |
| B22 | No general rate limit, no sign-out everywhere, no CSP, no retention | Major | `0fdb0e0` |
| B23 | Photo licence fetch failed with 414 on Indian-script file names | Minor | `53808f9` |
| B24 | Warning box said "could not reach" while the first fetch was still loading | Minor | `a278688` |
| B25 | Most page text was English only | Major | `d6e7d8e` (516 strings in Hindi) |
| B26 | Settings checkboxes looked dead on slow connections (waited for the server) | Minor | `d6e7d8e` |

## Open

| ID | Bug or gap | Severity | Notes |
|---|---|---|---|
| B-OPEN-4 | Help points: OpenStreetMap has addresses for most hospitals but almost no phone numbers | Major | Phone and hours come from Google Places on tap once `GOOGLE_MAPS_API_KEY` is set; addresses can be wrong (a Delhi hospital with a Ghaziabad address seen); labelled unverified |
| B-OPEN-5 | Public OSRM often returns a single route, so "lower-risk alternative" rarely appears | Minor | Self-hosted OSRM with alternatives |
| B-OPEN-7 | Warning polygons can be coarse: a UP SDMA fog warning matched a Haryana point near the state border | Minor | Official polygon as issued; the finding shows the issuer's area text. Review with NDMA |
| B-OPEN-8 | Background jobs run inside the web process; running two instances doubles the jobs | Major (at scale) | Separate worker before scaling out (dedup keys already stop duplicate emails) |
