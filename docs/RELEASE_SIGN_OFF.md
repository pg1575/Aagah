# Release sign-off checklist

Each line needs a name and a date. A release with any unticked **blocker** does not ship.

## Blockers

- [ ] `pytest -q` passes, `npm run build` passes, `node web/e2e/smoke.mjs` passes against staging
- [ ] HTTPS on the production domain; `AAGAH_BASE_URL` set; `AAGAH_DEV=0`
- [ ] SMTP configured with SPF, DKIM and DMARC; a test check-in escalation and an SOS email received in a real inbox; `/admin` shows "accepted"
- [ ] VAPID key set; a push received on Android Chrome and on an installed iPhone PWA (iOS 16.4+)
- [ ] `/admin`: all sources Working for 24 h on staging
- [ ] Device pass done (`PLATFORM_LIMITATIONS.md`)
- [ ] Commercial terms in place, or the feature switched off: Open-Meteo (paid or self-hosted), OSRM (self-hosted), IMD climatology permission, NDMA SACHET reuse reply
- [ ] Trademark check for the name
- [ ] Privacy policy and terms published; DPDP review done (`PRIVACY_AND_SECURITY.md` open questions answered)
- [ ] Backups running and a restore tested (`DEPLOYMENT_AND_OPERATIONS.md`)
- [ ] On-call person and incident process agreed

## Before enabling optional features

- [ ] AI planner: API key in the secret store, `AAGAH_AI_DAILY_LIMIT` set, a hallucination and prompt-injection test round done with the real model
- [ ] Phone sign-in: MSG91 with DLT entity, sender and template approved
- [ ] Google sign-in: OAuth client with the production redirect URI; consent screen verified
- [ ] Trip kit: Swiggy Builders Club approval; real tool schemas checked; official logo
- [ ] Play Store: signing key fingerprints in `ANDROID_CERT_SHA256`; `/.well-known/assetlinks.json` verified; data safety form filled
- [ ] Place photos: `image_licences.json.gz` regenerated and shipped
