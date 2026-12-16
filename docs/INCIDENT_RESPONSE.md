# Incident response

## First five minutes
1. Open `/status`: which outside source is failing? Open `/admin` (overview): messages failing? check-ins overdue?
2. `docker logs <container> --since 30m | grep -E "WARNING|ERROR"`.
3. Decide severity (S1–S4 as in `QA_MASTER_TEST_PLAN.md`). S1 = someone could be misled about danger or not
   get help.

## Playbooks
| Symptom | Likely cause | Do |
| --- | --- | --- |
| Warnings stale / SACHET "Not answering" | NDMA site down or blocking | Nothing is invented: the app keeps the last list and the status page shows it. Post a notice if > 2 h. Check from another network. |
| Forecast missing (503) | Open-Meteo down or rate-limited | Pages say forecast unavailable; climate data still works. If rate-limited, move to a paid plan. |
| No routes | OSRM demo server down | Journey check says routing unavailable. Switch `OSRM_URL` to a self-hosted server. |
| Messages "failed" | SMTP credentials expired, provider blocking | Fix SMTP; then ask anyone with an overdue check-in (admin overview) to be called directly. |
| Messages "not sent" in production | SMTP not configured | S1: configure at once; check-in alerts and SOS emails are not reaching anyone. |
| Wrong warning shown | parsing or lifecycle bug | Compare with the original message link on the warning page. Never edit severity by hand. Fix code, add a test with the message as a fixture. |
| Abusive traveller report | user | Reject with reason in `/admin`; it is recorded in the audit log. |
| Suspected account misuse | stolen session | Delete the user's sessions in the database (`sessions` table); ask them to sign in again. |
| Secret leaked | key in a commit or log | Rotate the key at the provider first, then remove it from history. |

## After
Write a short note: what happened, who was affected, what fixed it, what test now catches it. Add the bug to
`BUG_REGISTER.md`.
