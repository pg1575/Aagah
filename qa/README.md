# Browser checks

Automated checks that drive Chromium against a running Aagah. They are the browser half of the regression plan
(`docs/REGRESSION_TEST_PLAN.md`); `cd api && pytest -q` is the other half.

```
pip install playwright && python -m playwright install chromium
# start Aagah with two QA admin accounts and no background jobs interfering:
cd api && AAGAH_ADMIN_EMAILS=qa-admin@example.com,qa-admin2@example.com uvicorn aagah_api.main:app --port 8000
# in another terminal, from the repo root:
qa/run_browser_checks.sh            # QA_BASE=http://localhost:8000 by default; screenshots go to qa-out/
```

| Script | What it checks |
| --- | --- |
| gl_contexts.py | 300 hovers, clicks and page changes create no extra WebGL contexts and lose none (the real cause of the white flashes) |
| map_and_plan.py | 3D map survives a lost graphics context and 12 page round trips; plan form kept after going back |
| map_clicks.py | clicking places and scrolling on the 3D map, no context loss |
| map_switch.py | ?debug3d panel, flat/3D switch, choice remembered |
| journey.py | journey check renders stretches in both themes |
| alerts.py | alert centre: filters, history, status, detail chain, status page (60 checks) |
| safety.py | family links (expiry, renew, views), check-in reminder then escalation, SOS, message log (48 checks) |
| admin_reports.py | traveller reports, moderation, admin pages, audit log (26 checks) |
| csp.py | every page under the content security policy, no violations |
| hindi.py | new screens in Hindi |
| photos.py | photos hidden unless verified, shown with credit when verified |

These need the local development server (`AAGAH_DEV=1`, no SMTP) because they sign in with the on-screen link.
