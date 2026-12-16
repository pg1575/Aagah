# Privacy and security

## What Aagah holds

| Data | Why | Kept |
|---|---|---|
| Email or phone, optional name | Sign-in | Until account deletion |
| Trips (plan, dates, destination) | The service | Until the trip or account is deleted |
| Emergency contacts (max 5) | Check-ins, SOS | Until removed |
| Location at check-in start, location sent with SOS | Telling contacts where to look | With the check-in row; SOS location only in the email |
| Push subscriptions | Notifications | Until unsubscribed or gone (410) |
| Notification log (masked addresses) | Proving delivery attempts | **Retention not set yet: propose 90 days** |

No continuous location tracking. No advertising IDs. AI requests (if enabled) carry trip details but no contacts or Swiggy data.

## Controls in place

- **Sessions and secrets:**
  - Sessions are random tokens in an httpOnly, SameSite=Lax cookie, Secure on HTTPS.
  - OTPs are stored only as salted hashes, with rate limits and lock-out.
  - Secrets come only from the environment.
- **Ownership checks:** every trip, check-in and contact is checked against the signed-in user, and returns 404, not 403, so ids are not confirmed.
- **Family links:** random 18-byte tokens that always expire and can be revoked; a new token is issued on re-share. The family view hides contacts, the owner's email and phone, and pending proposals.
- **Account deletion:** removes everything through cascades (trips, contacts, check-ins, push, notifications).
- **Staff access:**
  - `/admin` is limited to listed staff and is a 404 for others.
  - Roles separate read and act; actions are audit-logged.
  - Staff see counts and masked addresses, never trips or locations.
- **Security headers and limits:**
  - Headers: `nosniff`, `Referrer-Policy`, `Permissions-Policy` (geolocation self only); `no-store` on the API.
  - Rate limits on OTPs, the AI planner and SOS emails.

## Gaps (to fix before launch)

1. A general rate limit per IP and per user.
2. "Sign out of all devices".
3. A Content-Security-Policy header. It needs the tile, Commons and push hosts listed.
4. Retention jobs: delete notification rows after 90 days, closed check-ins after 1 year, and stale push subscriptions.
5. A dependency audit in CI (`pip-audit`, `npm audit`).
6. Encryption at rest: use the database provider's disk encryption and encrypted backups.

## Open legal questions (for qualified review; no compliance is claimed)

- **DPDP Act 2023 and the DPDP Rules 2025:**
  - Consent notice wording, and the notice for emergency contacts, who are data principals who did not sign up themselves.
  - Children's data, if minors use the app or are listed as travellers.
  - Grievance officer and breach notification.
- Whether sending a traveller's location to their contacts on a missed check-in needs explicit consent each time, or once at set-up. The UI currently explains it when the check-in is created.
- **Liability:**
  - Wording of disclaimers for risk ratings.
  - The position that official warnings come first, and that Aagah never says a road is safe.
- **Data terms:** reuse terms for SACHET, IMD, Open-Meteo and OSRM (see `DATA_LICENSING_RESEARCH.md`).
- **Platform policies:** Google Play data-safety and location policies for the TWA, and Apple's rules if a native iOS app is built.
- **Trademark:** "Aagah" is already in use by another company.
