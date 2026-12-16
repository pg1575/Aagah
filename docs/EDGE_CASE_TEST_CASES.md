# Edge-case test cases

The expected behaviour comes from the code as built. "Auto" names the automated test that covers it.

| # | Situation | Expected | Covered by |
|---|---|---|---|
| E1 | Warning feed unreachable for 30 min or more | Lists show "may be out of date"; journeys add a moderate "Official warnings may be out of date" finding; `/admin` shows Degraded or Down | Auto `test_stale_feed_is_reported_not_hidden` |
| E2 | A warning is cancelled while a trip is planned | It disappears from active lists and appears under "Recently cancelled"; the next refresh drops it from the trip risk | Auto `test_cancel_*` |
| E3 | Exercise or test CAP message | Never shown | Auto |
| E4 | The same issuer re-sends a warning three times with slightly different district lists | Shown once per place (latest); the all-India list shows each message | Auto `test_reissued_*` |
| E5 | Warning valid until 2 pm; the traveller passes at 5 pm | Info finding: "due to expire before you get there" | Auto |
| E6 | Extreme warning on one stretch; everything else fine | Overall severe; listed first | Auto |
| E7 | Trip starts in 40 days | Waypoints show typical weather, labelled "not a forecast"; a "Too early for a forecast" note | Auto (missing forecast) and inspected |
| E8 | Departure chosen as 1 am today, now 9 pm | Departure moved to now + 30 min | Auto `test_departure_is_never_in_the_past` |
| E9 | Origin and destination in the same town (< 5 km) | Journey 400; the plan has no route | Inspected |
| E10 | OSRM down | `/api/journey` 503 with a plain message; the plan is still made; the Route tab says routing was unavailable | Inspected |
| E11 | Hourly forecast missing for some waypoints | Those waypoints use typical weather; limitation added | Auto |
| E12 | SMTP down during an overdue check-in | Status failed, job continues, retried next minute (max 3) | Auto `test_failed_email_is_recorded_and_retried` |
| E13 | Job runs twice, or two instances run | No duplicate emails (unique dedup key) | Auto ("never twice") |
| E14 | Traveller checks in after contacts were told | Contacts get "has checked in"; the check-in closes | Auto |
| E15 | Traveller's phone dies during a check-in | Server escalates after due + grace; email says it may be battery or signal | Auto (server side) |
| E16 | Family link opened after expiry or revocation | 404 "expired or no longer shared"; a new share issues a new token | Auto |
| E17 | Refresh changes day stops | Proposal shown; the current plan stays until accepted; old version kept | Auto |
| E18 | GPS denied, or a fix fails after an earlier success | Last known position with time and "Try again" | Browser `web/e2e/smoke.mjs` |
| E19 | Accuracy 900 m | "Approximate: say a landmark when you call" | Browser |
| E20 | SOS pressed six times in 10 min | Sixth email refused (429) with advice to call 112 | Auto |
| E21 | Commons rate-limits (429) | Backs off for Retry-After; pages show no photo; nothing broken | Observed live; Inspected |
| E22 | Place without its own photo, or with a non-free one | No photo (never a substitute) | Auto `test_non_free_*` |
| E23 | Viewer abroad opens a shared trip | All times in IST, labelled | Browser (UTC) |
| E24 | Non-staff user opens `/admin` | "Only for staff"; the API returns 404 | Auto and Browser |
| E25 | Many WebGL contexts (hover, play) | No context loss | Browser probe (2 contexts, 0 losses) |
