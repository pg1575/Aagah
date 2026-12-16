# Implementation roadmap

Status as of 16 December 2026. ✅ done in this round · 🟡 partly done · ⏳ not started · 🔒 blocked outside the code.

## Phase 0: Audit ✅
Repository audit, live testing, gap analysis, research (`PROJECT_AUDIT.md`, research docs).

## Phase 1: Foundation and reliability
- ✅ Source registry with health; stale-data rules; one retry; typed errors
- ✅ Warning model: CAP status, msgType, references, cancel, test filter, retrieval time, collapse
- ✅ Notification delivery log; idempotent sends; retries
- ✅ Operations page with roles and audit log
- 🟡 Security: link expiry and role checks are done; general rate limit, "sign out everywhere", CSP and retention jobs are not
- 🔒 Production hosting, SMTP, SMS, VAPID, Postgres, error tracking

## Phase 2: Journey intelligence
- ✅ Arrival-time forecast per waypoint, warnings matched by place and time, hazards, darkness, long drives
- ✅ Route options with labels and reasons (alternatives depend on OSRM)
- ✅ Journey Watch: notifications only for warnings valid during the trip, wording per place
- ⏳ More hazard sources: INCOIS RSS, USGS or NCS earthquakes, CPCB AQI, CWC (no API)
- 🔒 Road status: no official feed; partnership needed

## Phase 3: Safety experience
- ✅ Check-in reminder, grace period and escalation; honest wording
- ✅ SOS: dialler label, last known location, accuracy, confirm, honest result, "I'm OK", rate limit
- ✅ Expiring, revocable family links
- ✅ Itinerary change proposals with approval; versions kept
- ⏳ Facility verification workflow (phone numbers, hours, verified dates)
- ⏳ Offline check-in queue
- ⏳ Destination safety profile page (labels: Official / Verified / Community / Unverified)

## Phase 4: AI and ecosystem
- 🟡 AI planner: token counters added; real-model safety test round 🔒 (key)
- ⏳ Full Hindi interface
- ⏳ Fuzzy search
- ✅ Credited place photos (Commons); 🟡 licence file still to finish and ship
- ⏳ Community reports with moderation
- 🔒 Trip kit (Swiggy approval)

## Phase 5: Launch
- 🔒 Commercial data terms, trademark, domain, Play Console
- ⏳ Device lab pass, load test (k6 on `/api/plan` and `/api/journey`), security review, pilot with 20 families
- ⏳ Separate job worker before running more than one instance
