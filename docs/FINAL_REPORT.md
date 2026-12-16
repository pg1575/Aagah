# Final implementation report: December 2026 round

Scope: the master brief asked for a full product, research, engineering and QA programme. This round covered:

- the audit, with live testing;
- research, done by a delegated researcher from web-search excerpts, labelled by evidence level;
- the highest-impact trust and safety gaps;
- the main new differentiator, journey risk at arrival time;
- documentation.

Everything listed as tested was run here against live public services, or by automated tests. Nothing was tested on a real phone or with production credentials.

## Module table

| Module | Existing status | Changes made | Testing result | Remaining blockers |
|---|---|---|---|---|
| 3D home | White flashes | WebGL probe once per page load, test context freed | 118 → 0 extra contexts; no context loss in a stress run | Confirm on the owner's Retina Mac |
| Official warnings | One source (SACHET); no cancel; duplicates; failure shown as "none" | Cancel, Test and Exercise handling, collapse, retrieval time, freshness and stale flag, cancelled list, filters, official severity always shown | Auto (8 tests) + live feed + browser | NDMA reuse terms; more sources (INCOIS, NCS, CPCB, CWC) |
| Forecast | Daily, no uncertainty labels | Lead-time groups, source and update time, one retry, health | Live + browser | Open-Meteo commercial plan |
| Journey risk | Climatology along the route only | `journey.py`: waypoints, arrival times, hourly forecast at those times, warnings by place and time, fog, rain, snow, ice, wind, heat, darkness, hills, long drive; route options with reasons; never "safe" | Auto (6 tests) + live Delhi→Manali + browser | Self-hosted OSRM (alternatives, licence); road-status feed |
| Risk engine | Climate-only level, inconsistent with the route | `risk.py`: findings with source and confidence; worst-finding roll-up; trip level includes warnings | Auto | Threshold validation (`RISK_METHODOLOGY.md`) |
| Planner | Rules planner | Departure hour, motorcycle, journey and risk in the plan | Auto + browser | — |
| Trips | Save and refresh (overwrites) | Refresh proposes itinerary changes; accept or reject; 5 versions kept | Auto | — |
| Family links | Never expire | Always expire (default trip end + 2 days), revoke, new token on re-share | Auto | Live location sharing (not built, by design) |
| Check-ins | Email the moment a check-in is due; one failure could stop the job | Due → reminder push → grace → "missed check-in" email; "checked in" follow-up; retries | Auto (2 tests) | SMTP; SMS (DLT) |
| Notifications | Fire and forget | `notifications` log with dedup and retries; push results logged | Auto | Provider delivery receipts (webhooks) |
| SOS | Overclaimed delivery; no last known location | Honest labels and results, last known location, accuracy, copy, confirm, "I'm OK", rate limit, offline notice, help marked unverified | Auto + 8 browser checks | SMTP; device testing |
| Photos | None shown | Commons photos with licence filter and credits; build-time licence file; 429 back-off | Auto (3) + live hero photo | Finish and ship `image_licences.json.gz` |
| Operations | None | `/admin`: sources, warnings, notifications, check-ins, AI usage, integrations, audit; roles | Auto + browser | Error tracking (Sentry) |
| AI planner | Built, key-gated | Token and error counters | Stand-in only | Anthropic key; real-model safety round |
| Search | FTS5, English and Hindi | — | Live | Fuzzy matching (open) |
| Hindi | Navigation and forms | New strings in both languages | — | Most page text still English (open) |
| Trip kit | Stub-tested | — | Existing tests pass | Swiggy approval |
| Android TWA | Present | — | Not built here | Play Console, signing key, domain |

## Summary by state

- **Fully implemented and tested here:**
  - journey risk;
  - warning freshness, cancel and collapse;
  - risk roll-up;
  - check-in escalation flow;
  - delivery log;
  - expiring links;
  - SOS honesty;
  - itinerary proposals;
  - operations page;
  - credited photos (place page);
  - the 3D flash fix (in Chromium).
- **Partially implemented:**
  - route alternatives (depend on OSRM);
  - card photos (depend on the licence file);
  - Hindi;
  - security hardening (see `PRIVACY_AND_SECURITY.md`).
- **Awaiting credentials:** SMTP, MSG91 and DLT, Google OAuth, VAPID in production, Anthropic.
- **Awaiting approvals:** Swiggy Builders Club, Play Console, the trademark decision.
- **Awaiting commercial data access:** Open-Meteo plan, IMD climatology permission, self-hosted OSRM (no licence needed, but must be hosted), NDMA SACHET reuse terms.

## Known limitations

- No road-status data.
- Forecast visibility is low-confidence.
- Warning polygons can be coarse.
- Help points are unverified OpenStreetMap data.
- No background location on the web.
- One process runs the jobs.

## Security concerns

Before launch, see `PRIVACY_AND_SECURITY.md`:

- a general rate limit, "sign out everywhere", a CSP header and retention jobs;
- the DPDP review.

## Production deployment status

Not deployed. The container builds and runs locally. Deployment steps and the credentials checklist are in `DEPLOYMENT_AND_OPERATIONS.md`, and sign-off items in `RELEASE_SIGN_OFF.md`.

## Second round (16 December 2026, later)

| Module | Change | Testing |
|---|---|---|
| Phones and tablets | Fixed overflow (forecast groups, month grid, admin tables), small tap targets, SOS bottom bar contrast | Six emulated devices × 12 pages: no overflow, no small targets (`web/e2e/devices.cjs`) |
| Facilities | 158k OpenStreetMap facilities with address, hours, operator; fuel and toilets for journeys; junk police names cleaned; Google Places phone and hours on tap (key needed, nothing stored, no scraping) | Unit (5) + live Delhi SOS |
| Search | Misspellings, sound-alikes, old names, Hindi script, states | Unit (15) |
| Security | Rate limits, sign out on all devices, CSP, HSTS, retention | Unit (3) + browser (no CSP violations) |
| Safety here | Per-place safety profile with source labels; moderated community reports | Unit (4) + browser end to end |
| Hindi | Whole interface | Build, smoke test, Hindi screenshots on iPhone SE |
| Notifications | Preferences and quiet hours; urgent items always through | Unit + browser |
| Offline | "I'm OK" queued offline and sent on reconnect | Browser end to end |
| Photos | Licence file complete: 7,435 of 7,543 | Shipped |

Tests: 81 unit tests, 18 browser smoke checks, device layout run, all passing.

## Recommended next actions

1. Licences and name: Open-Meteo plan, OSRM self-hosting, IMD and NDMA letters, trademark search.
2. Staging on HTTPS with SMTP and VAPID; device pass on one Android phone and one iPhone.
3. Finish and ship the photo licence file from the server.
4. Fuzzy search and full Hindi.
5. More hazard sources (INCOIS, USGS or NCS, CPCB) through the same source registry.
6. Validate the risk thresholds as in `RISK_METHODOLOGY.md`.
