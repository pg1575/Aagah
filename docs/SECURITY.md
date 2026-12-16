# Security review (17 Dec 2026)

| Area | State |
| --- | --- |
| Secrets | none in the web app (CI greps the build); `.env`, VAPID key, keystores and the user DB are git-ignored |
| Transport | HTTPS required in production; HSTS sent when `AAGAH_BASE_URL` is https |
| Headers | CSP (self + OpenFreeMap + Wikimedia images; inline theme script by hash; no eval), X-Frame-Options DENY, nosniff, Referrer-Policy, Permissions-Policy (location: self only); API responses `no-store` |
| Sessions | random 32-byte ids, HttpOnly, SameSite=Lax, Secure on https, 30 days, pruned on start |
| Sign-in | email links single-use, 15 min; phone codes hashed with salt, attempt-limited; sending rate-limited |
| Authorisation | every user route checks ownership; admin routes by role (`require_role`); moderators cannot see users, messages or the audit log; tests cover 401/403 |
| Audit | role changes and moderation written to an append-only audit log with masked actor |
| Personal data | masked in admin lists, notification and audit logs; family view shows no contacts; reports scrubbed of phone numbers and emails; location kept on the phone except when the person sends it |
| Input | Pydantic validation and bounds on every body and query; report text rendered as text (React escapes) |
| Abuse | rate limits on sign-in, reports (5/h) and the AI planner |
| AI | Claude receives only the person's words and Aagah's own data; never Swiggy data; cannot invent warnings (tests) |
| Payments | UPI goes from the person's app to Swiggy; Aagah holds no money and stores no card or bank details |

Dependencies: on 17 Dec `npm audit --omit=dev` (code shipped to browsers) reports 0 issues after upgrading
MapLibre to 5.24.2, React Router to 7.18.8 and Vite to 6.4.6; 3 moderate issues remain in build-only tooling
(glob via workbox-build).

Known gaps: no automated dependency audit in CI yet (`pip-audit` not run); no account lockout beyond code attempt limits; SQLite is single-server.
