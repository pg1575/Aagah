# Implementation roadmap

Order chosen for safety value per unit of work. Each step ends with tests, build, a browser check and docs.

| Step | Work | Brief § | Depends on |
| --- | --- | --- | --- |
| 1 | Audit docs (this set) | 2 | — |
| 2 | Research: official sources, licences, competitors, gaps | 3 | web research |
| 3 | Journey risk: route stretches with arrival time, forecast at arrival, warnings, climate, worst-finding rule; fuel/medical along route; risk methodology doc | 6, 15 | Open-Meteo, OSRM |
| 4 | Trust labels: forecast source/time/lead-time groups; climate-not-forecast notes | 4B | — |
| 5 | Warnings store: persistent alerts, status, revisions, alert centre filters, source registry + health (done) | 5, 16 | — |
| 6 | Safety: expiring/revocable family links; check-in reminder before escalation; SOS copy message and last-known location; offline-pack sync labels (done) | 11–13 | — |
| 7 | Admin: source health, warnings, usage, audit log, roles (done) | 16 | step 5 |
| 8 | Notifications log with attempted vs delivered (done; per-user view; admin view comes with step 7) | 17 | — |
| 9 | Images from Wikimedia Commons with licence manifest (done) | 19 | Commons API |
| 10 | Community reports with moderation (done) | 7 | step 7 |
| 11 | QA documents, CI workflow, deployment and incident guides (done) | 22, 24 | — |
| 12 | Launch: accounts, hosting, licences, store listing, device tests | 25 phase 5 | owner |
