# Release sign-off

Copy this section for each release.

## Release: ______ (commit ______)   Date: ______

| Check | Result | By |
| --- | --- | --- |
| CI green (api, web, docker) | | |
| Browser checks (`qa/run_browser_checks.sh`) | | |
| Live checks (QA plan) | | |
| Owner's Mac: home map, no white flashes, both themes | | |
| Android phone: install, SOS, location, notifications | | |
| No open S1/S2 bugs | | |
| Settings on the server: HTTPS, AAGAH_DEV=0, SMTP, VAPID key, admin emails, backups | | |
| Data licences still valid (Open-Meteo plan, IMD terms) | | |

Decision: ship / do not ship. Signed: ______

---

## Release: 17 Dec 2026 (development build, not public)
- CI: workflow added; api and web jobs reproduced locally; docker job not run locally (no daemon).
- Browser checks: all passing on 17 Dec.
- Owner's Mac: pending (OPEN-01).
- Decision: fine for local testing by the owner; **not ready for the public** until hosting, SMTP, HTTPS,
  admin accounts and the data licences in `DATA_LICENSING_RESEARCH.md` are in place.
