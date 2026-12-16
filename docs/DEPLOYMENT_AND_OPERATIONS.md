# Deployment and operations

## Environments

| Environment | Purpose | Settings |
|---|---|---|
| Development | Laptop | Defaults in `.env.example`; `AAGAH_DEV=1` shows sign-in links and codes on screen; email goes to the log |
| Staging | Same image as production, test accounts | Own domain (e.g. staging.example.in), own database, Swiggy staging MCP, `AAGAH_DEV=0` |
| Production | Travellers | HTTPS domain, Postgres, real SMTP and SMS, self-hosted OSRM, paid or self-hosted Open-Meteo |

## Hosting (one container)

```bash
docker build -t aagah .
docker run -d --name aagah -p 8000:8000 --env-file .env -v aagah-data:/data aagah
```

1. **HTTPS proxy:** put Caddy, nginx or a cloud load balancer in front with HTTPS. HTTPS is needed for cookies, the service worker, push and geolocation.
2. **Database:** set `AAGAH_DATABASE_URL=postgresql+psycopg://…` and add `psycopg[binary]` to the image. Tables and new columns are created at start.
3. **Background jobs:** run one instance with `AAGAH_JOBS=1`. Any additional web instances get `AAGAH_JOBS=0` (see `TECHNICAL_ARCHITECTURE.md`).
4. **Routing:** self-host OSRM with an India extract (Geofabrik `india-latest.osm.pbf`), car profile, `osrm-routed --algorithm mld`, and set `OSRM_URL`.
5. **Forecast:** Open-Meteo commercial plan (set `OPEN_METEO_URL` to the customer endpoint and add the key), or self-host Open-Meteo.
6. **Place photos:** run `python data/build/fetch_image_licences.py` once, then commit or ship `image_licences.json.gz`.
7. **Staff:** set `AAGAH_ADMIN_EMAILS="you@domain:super_admin"` and open `/admin`.

## External accounts and credentials checklist

| Need | Where | Setting |
|---|---|---|
| Domain and HTTPS | Registrar plus host | `AAGAH_BASE_URL` |
| Email (sign-in, check-ins, SOS) | SES, Postmark, Zoho…; SPF, DKIM, DMARC on the domain | `SMTP_*`, `MAIL_FROM` |
| SMS OTP | MSG91 with DLT entity, sender ID and OTP template | `SMS_PROVIDER=msg91`, `MSG91_*` |
| Google sign-in | Google Cloud OAuth client (web), redirect `{BASE}/api/auth/google/callback` | `GOOGLE_CLIENT_ID/SECRET` |
| Web push | Generate once (see `.env.example`) | `VAPID_PRIVATE_KEY`, `VAPID_CONTACT` |
| AI planner (optional) | Anthropic Console | `ANTHROPIC_API_KEY`, `AAGAH_AI_MODEL`, `AAGAH_AI_DAILY_LIMIT` |
| Trip kit (optional) | Swiggy Builders Club approval | `INSTAMART_MCP_URL` |
| Play Store | Play Console, upload key | `ANDROID_PACKAGE`, `ANDROID_CERT_SHA256` |
| Forecast licence | Open-Meteo plan | `OPEN_METEO_URL` |
| Routing | Self-hosted OSRM | `OSRM_URL` |

Keep secrets in the host's secret store, never in git. `.env`, `*.jks`, `api/vapid_private.pem` and user databases are already in `.gitignore`.

## Monitoring

- **Health check:** `GET /api/health` returns `ok` and the status of each source. Alert if a source reports `down`, or if the response takes longer than 5 s.
- **`/admin`:** shows source health with the last success and error, warnings that are stale or lack geometry, notification failures in the last 24 h, check-ins due or escalated, and AI token use.
- **Logs:** standard output, structured as `time level logger message`. Ship them to a log service and alert on:
  - `SACHET feed failed` repeated three or more times;
  - `check-in job failed` or `trip warning job failed`;
  - `email … failed`;
  - `Claude API 5xx`.
- **Error tracking:** add Sentry (or similar) to FastAPI and the web app before launch. Not added yet, to avoid committing a DSN.

## Incident response

| Incident | First steps |
|---|---|
| Warning feed down | `/admin` shows it, and travellers already see "may be out of date". Check sachet.ndma.gov.in by hand; if it is down for more than an hour, post a banner (a manual advisory feature is not built yet) and tell NDMA |
| Email failures | `/admin` recent failures. Check the SMTP provider status. Failed sends retry 3 times; after that, contact affected users by other means if a check-in escalation failed |
| Wrong risk shown | Reproduce with `POST /api/journey`, take the finding's `source`, fix the rule, add a test in `test_trust.py` |
| Data leak suspected | Rotate session secrets (delete `sessions` rows), revoke share tokens (`UPDATE trips SET share_token=NULL`), follow DPDP breach-notice duties (see the privacy doc) |
| Bad deploy | Redeploy the previous image tag; migrations only add nullable columns, so rolling back is safe |

## Backup and restore

- **Postgres:**
  - Daily `pg_dump -Fc`, kept 30 days, stored encrypted off the host.
  - Restore test monthly: `pg_restore -d aagah_restore latest.dump`, then start the app against it and log in as a test user.
- **SQLite (small deployments):**
  - `sqlite3 /data/aagah.sqlite ".backup /backups/aagah-$(date +%F).sqlite"`; this is safe with WAL.
  - Restore by stopping the container, copying the file back and starting it again.
- **Static data:** `aagah.sqlite` and `climate.npz` are in git and are rebuilt with `data/build/`; no backup needed.
