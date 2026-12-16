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

## Open

| ID | Bug or gap | Severity | Notes |
|---|---|---|---|
| B-OPEN-1 | Misspelled searches find nothing ("manaly") | Major | Fuzzy index at data build |
| B-OPEN-2 | Most page text not translated to Hindi | Major | Strings into `strings.ts` |
| B-OPEN-3 | No general API rate limit; no "sign out everywhere" | Major | Security hardening |
| B-OPEN-4 | Help points lack phone numbers, hours and a verification date | Major | Data and verification workflow |
| B-OPEN-5 | Public OSRM often returns a single route, so "lower-risk alternative" rarely appears | Minor | Self-hosted OSRM with alternatives |
| B-OPEN-6 | Commons rate-limits shared IPs; card photos missing until the licence file is shipped | Minor | Run `data/build/fetch_image_licences.py` to completion and ship the file |
| B-OPEN-7 | Warning polygons can be coarse: a UP SDMA fog warning matched a Haryana point near the state border | Minor | Official polygon as issued; the finding shows the issuer's area text. Review with NDMA |
| B-OPEN-8 | Background jobs run inside the web process; running two instances doubles the jobs | Major (at scale) | Separate worker before scaling out (dedup keys already stop duplicate emails) |
