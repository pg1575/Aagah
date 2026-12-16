# Regression test plan

Run before every release. If any step fails, the release stops.

| Step | Command | Pass when |
|---|---|---|
| 1. API and rules | `cd api && pytest -q` | All pass (81 on 16 Dec 2026). Live services are replaced by recorded or labelled fixtures |
| 2. Type check and build | `cd web && npm run build` | No errors |
| 3. Browser smoke and SOS | Start the server (`AAGAH_DEV=1`), then `node web/e2e/smoke.mjs http://localhost:8000` | "all passed": 18 checks covering pages, stale warnings, SOS when denied, poor accuracy, last known, offline, confirm, honest result |
| 3b. Phone and tablet layouts | Device emulation script (Pixel 7, Galaxy S8, iPhone SE, iPhone 14 Pro Max, iPad Mini, iPad Pro) over every page; see `web/e2e/devices.cjs` | No horizontal overflow; no tap target under 40 px |
| 4. Live data spot check (staging) | `/admin`: every source "Working"; `POST /api/journey` Delhi (110001) → Manali (Q83443) for tomorrow 06:00 | Waypoints have forecast weather; "Road status not checked" present; level consistent with findings |
| 5. Both themes, both languages | Toggle theme and हिंदी on Home, Place, Plan (Route tab), SOS, Warnings | Readable contrast, no overflow at 360 px width |
| 6. Device pass (each release touching SOS, check-ins, push or the service worker) | `PLATFORM_LIMITATIONS.md` checklist on one Android phone (Chrome + TWA) and one iPhone (Safari, installed PWA) | All rows pass or are documented |

Add a test with every bug fix. Safety rules live in `api/tests/test_trust.py` and `test_accounts.py`, and must not be weakened to make a build pass.
