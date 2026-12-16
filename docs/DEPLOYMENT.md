# Deployment

## What runs
One container (`Dockerfile`): FastAPI serves the API and the built web app on port 8000. The user database is
SQLite on the `/data` volume by default (`AAGAH_DATABASE_URL` for Postgres). Static data (climate, places, help
points) ships inside the image and is read-only.

## Steps
1. A server or container host with a domain and HTTPS in front (Caddy, Nginx, or the host's load balancer).
   HTTPS is required: sign-in cookies are marked Secure, and service workers and push only work over HTTPS.
2. Copy `.env.example` to `.env` and set at least:
   - `AAGAH_BASE_URL=https://your-domain`, `AAGAH_DEV=0` (turns off on-screen sign-in links and codes)
   - `SMTP_*` and `MAIL_FROM` (sign-in links, check-in alerts, SOS emails: without them nothing is emailed,
     and the app says so)
   - `VAPID_PRIVATE_KEY`, `VAPID_PUBLIC_KEY`, `VAPID_CONTACT` (push); keep the private key secret
   - `AAGAH_ADMIN_EMAILS` (first admins)
   - optional: `GOOGLE_CLIENT_ID/SECRET`, `SMS_PROVIDER=msg91` + `MSG91_*`, `ANTHROPIC_API_KEY`, `OSRM_URL`
     (self-hosted routing), `OPEN_METEO_URL` (commercial endpoint)
3. `docker build --build-arg AAGAH_COMMIT=$(git rev-parse --short HEAD) -t aagah .`
4. `docker run -d --restart unless-stopped -p 8000:8000 --env-file .env -v aagah-data:/data aagah`
5. Check: `curl https://your-domain/api/health`, then `/status` in a browser, then the live checks in
   `QA_MASTER_TEST_PLAN.md`.
6. Set up backups (`BACKUP_AND_RESTORE.md`) before any real user signs up.

## Before going public (blockers, not code)
- Open-Meteo's free API is for non-commercial use: buy a plan or self-host before charging or advertising.
- IMD data terms for commercial use (`DATA_LICENSING_RESEARCH.md`).
- OSRM public demo server is for light use: self-host for production (`OSRM_URL`).
- MSG91 DLT templates for SMS; Swiggy Builders Club approval for the trip kit.
- Map depiction of India's borders confirmed with a compliant provider.

## Updating
Pull, rebuild the image, start the new container on the same volume. New tables and new nullable columns
are added automatically on start (`db.init_db`). The footer shows the running commit.
