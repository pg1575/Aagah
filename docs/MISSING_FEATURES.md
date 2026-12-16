# Missing features and gaps

Ordered by impact on a traveller's safety and trust. Status is as of 16 December 2026. "Blocked" means it cannot be finished without an outside account, approval or licence.

## P0: before any public launch

| Gap | Why it matters | Blocked by | Suggested approach |
|---|---|---|---|
| Commercial data rights: Open-Meteo, IMD gridded data, OSRM demo, SACHET reuse | Launching without them breaches terms | Contracts and permissions | See `DATA_LICENSING_RESEARCH.md`: paid Open-Meteo or self-host, IMD permission or ERA5, self-hosted OSRM, written NDMA reply |
| Trademark "Aagah" (ClimMaTech uses it for flood warnings) | Rename cost grows | Legal | Trademark search before the Play Store listing |
| Real email delivery for check-ins and SOS | Contacts are told nothing until SMTP is set up | SMTP account (SES, Postmark…) with SPF, DKIM and DMARC | Settings exist; delivery is logged in `notifications` |
| SMS fallback for missed check-ins and SOS | Many family members don't read email quickly | MSG91 + DLT templates | Add an `sms` channel to `notify.py` once templates are approved |
| HTTPS hosting, domain, VAPID key | Push, cookies and the PWA all need HTTPS | Owner | `DEPLOYMENT_AND_OPERATIONS.md` |
| Device testing (Android Chrome, iOS Safari, TWA) | Background behaviour differs a lot | Devices | `PLATFORM_LIMITATIONS.md` test list |

## P1: product gaps (buildable now)

| Gap | Notes |
|---|---|
| Fuzzy search (misspellings, transliterations) | Add a trigram or Double Metaphone index to the FTS table at data build; Hindi ↔ Latin transliteration table |
| Full Hindi interface | Move page text into `strings.ts`; about 300 strings |
| Live location sharing during a trip | Family sees only plan and check-in status today. Needs consent screens, expiry and a stop button; browsers stop background location when the app is closed |
| Offline check-in queue | Queue "I'm OK" in the service worker (Background Sync where supported) and show it as pending |
| Route deviation alerts | Needs live location; out of scope for the PWA in the background |
| More hazard sources | CWC river levels (no public API), NCS earthquakes (USGS as fallback), INCOIS high-wave RSS, CPCB AQI (data.gov.in), NASA FIRMS fires after terms review |
| Road status | No official machine-readable feed; partnership needed (Mappls, state police, BRO) |
| Community reports with moderation | Data model, moderation queue in `/admin`, labels: Official / Verified / Community / Unverified |
| Facility verification | Help points lack phone, hours and verification date; add fields to the data build and a staff verification tool |
| Manual advisories by staff | Must be clearly labelled "Aagah advisory", never "official"; two-person approval; audit log exists |
| General API rate limiting, "sign out everywhere" | Middleware limiter; delete all sessions for a user |
| Notification preferences and quiet hours | Store per user; urgent warnings and check-ins bypass quiet hours |
| Accessibility audit | Run axe and a screen-reader pass; keyboard paths for 3D (the search box is the accessible alternative) |
| Post-trip summary | Low priority |

## P2: later

- iOS native wrapper (Capacitor) if push and background behaviour on iOS prove insufficient.
- Additional Indian languages: the string table already supports adding them.
- PostGIS if warnings must be stored with history and queried spatially at scale.
- Unsplash/Pexels images: not needed. Commons covers place photos with per-file licences; Pexels is not issuing new API keys.
