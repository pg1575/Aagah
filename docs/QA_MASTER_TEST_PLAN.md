# QA master test plan

**Levels**

- **Unit/API:** pytest, `api/tests`, 81 tests; live services are replaced by recorded or clearly labelled fixtures.
- **Browser:** Playwright scripts run in this session against live public data; not yet in the repository (see the regression plan).
- **Device:** manual, on real phones; not done yet.

**Release rule:** any failure in SOS, warnings, check-ins or notifications blocks the release.

**Status key**

- **Auto:** an automated test exists (named).
- **Browser:** run in headless Chromium here, on 16 Dec 2026.
- **Manual:** still to do, needs a device or credentials.

## Authentication

| Case | Status |
|---|---|
| Email link works once only | Auto `test_sign_in_link_is_single_use` |
| Phone OTP: correct, wrong, five tries then locked, rate limit | Auto `test_phone_sign_in`, `test_phone_codes_are_rate_limited_and_lock_after_five_tries` |
| Expired OTP and expired link | Manual (code path inspected: 10 and 20 min limits) |
| Google sign-in | Manual: needs an OAuth client |
| Session expiry and logout | Inspected; Manual |
| Account deletion removes everything | Auto `test_delete_account_removes_everything` |
| Staff page hidden from non-staff; roles enforced; audit log written | Auto `test_operations_page_is_for_staff_only`; Browser |

## Weather

| Case | Status |
|---|---|
| Historical values per cell and week, month labels | Auto `test_trip_signals`, `test_month_labels_follow_the_record` |
| Forecast unavailable → place page says so; plan adds a "Live forecast unavailable" limitation | Auto (journey) `test_missing_forecast_falls_back_to_typical_weather_and_says_so`; Inspected (place page) |
| Forecast lead-time groups, source and update time shown | Browser (Manali) |
| Units: °C, mm, km/h, m | Inspected |
| Transient Open-Meteo failure retried once; health recorded | Browser (observed live); Inspected |

## Warnings

| Case | Status |
|---|---|
| Parse CAP; polygon file fallback | Auto `test_parse_feed_and_cap` |
| Point inside and outside the polygon | Auto `test_alert_covers_points_inside_its_polygon` |
| Cancel message removes the referenced warning; Test and Exercise ignored | Auto `test_cancel_removes_the_warning_and_test_messages_are_ignored`, `test_cancel_reference_is_read_from_cap` |
| Re-sent duplicates shown once per place | Auto `test_reissued_warnings_are_shown_once_per_place` |
| Feed down → `stale`, never "no warnings" | Auto `test_stale_feed_is_reported_not_hidden`; Browser (warning list) |
| Official severity unchanged; Extreme raises the journey to severe | Auto `test_official_warning_keeps_its_severity_and_raises_the_trip` |
| Warning expiring before arrival is information only | Auto `test_warning_that_ends_before_you_arrive_is_only_information` |
| Destination warning raises the trip level | Auto `test_plan_level_includes_warnings_at_the_destination` |
| Trip notification only when valid during the trip; once per warning | Auto `test_warning_on_trip_is_recorded_and_pushed` |
| Warning without geometry | Counted on `/admin`; cannot be matched by place (documented limit) |
| Filters: hazard, severity, issuer, text; cancelled view | Browser |

## Trips and journeys

| Case | Status |
|---|---|
| Wrong origin or destination, past dates, zero travellers | Auto `test_bad_requests`; journey 404 and 400 inspected |
| Long drive split with a night halt; hill and monsoon rules; snowbound places left out; rest day at altitude | Auto `test_planner.py` |
| Fog at the hour you pass, not at other waypoints | Auto `test_journey_finds_fog_at_the_time_you_pass` |
| Never "safe"; road status always listed as not checked | Auto `test_no_hazard_is_never_called_safe` and the fog test |
| Worst finding never averaged | Auto `test_worst_finding_is_never_averaged_away` |
| Departure never in the past | Auto `test_departure_is_never_in_the_past` |
| Routing service down → 503 with a plain message; plan without a route | Inspected; Manual (stop OSRM) |
| Refresh: non-material changes applied; material changes proposed; accept and reject; versions kept | Auto `test_refresh_proposes_itinerary_changes_and_keeps_versions` |
| Times shown in IST in any browser time zone | Browser (UTC browser) |
| Live Delhi→Manali journey | Browser, 16 Dec: dense fog at Panipat and Karnal; official fog and avalanche warnings; arrival after dark; overall high |

## Check-ins

| Case | Status |
|---|---|
| Needs a contact first | Auto |
| Due → reminder (push) → grace → contacts emailed once; "not necessarily an emergency" | Auto `test_checkin_reminds_then_tells_contacts_after_grace` |
| Email failure recorded, job continues, retried | Auto `test_failed_email_is_recorded_and_retried` |
| "Checked in" follow-up after contacts were told | Auto |
| Phone off or GPS revoked during a check-in | Server-side flow is unaffected (it needs nothing from the phone); Manual on device |
| Push reminder on Android and iOS with the app closed | Manual |

## SOS

| Case | Status |
|---|---|
| Permission denied: clear message, try again | Browser |
| Poor accuracy (900 m): approximate warning | Browser |
| GPS fails after an earlier fix: last known location with its time | Browser |
| Offline: notice that calls and SMS still work with signal | Browser |
| Confirm before emailing; honest result; "I'm OK" follow-up | Browser; Auto `test_sos_emails_contacts_and_reports_honestly` |
| Repeated presses rate-limited | Auto |
| Dialler unavailable (laptop) | Manual: `tel:` does nothing on desktop; the 112 label says it opens the dialler |
| Wrong facility details | Data limitation; the UI says help points are unverified |

## AI (needs a key)

| Case | Status |
|---|---|
| Off without a key | Auto `test_ai_is_off_without_a_key` |
| Words → settings → rules plan; tool answers | Auto with a scripted stand-in |
| Made-up place, hospital or warning; prompt injection; cost cap | Manual with a key. The design limits the AI to planner settings and data-tool outputs; token counters on `/admin` |

## Images

| Case | Status |
|---|---|
| Free licence kept with credit; non-free, restricted and missing files dropped | Auto `test_images.py` |
| Broken image URL hides the photo without shifting the layout | Inspected (`onError`), fixed aspect ratio |
| Commons rate limit (429) → back off, page without photos | Observed live; Inspected |
| Right photo for the place | By design (the item's own P18), so never a guessed match |

## Security and privacy

| Case | Status |
|---|---|
| Another user's trip, check-in or contact → 404 | Inspected (`_own`, ownership checks); Auto partial |
| Expired or revoked family link → 404; new token on re-share | Auto `test_family_link_expires_and_can_be_revoked` |
| Shared view hides contacts and pending proposals | Inspected |
| Notification log masks addresses | Auto (failed-email test) |
| Admin escalation by role | Auto |
| Rate limiting beyond AI, OTP and SOS | **Missing** (bug register B-OPEN-3) |

## Platform (manual, device lab)

See `PLATFORM_LIMITATIONS.md`: installation, offline pack, push permission, background suspension, battery saver, deep links, TWA verification.
