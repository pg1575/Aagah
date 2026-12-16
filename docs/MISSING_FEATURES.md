# Missing features and gaps

Grouped by the brief's sections. **Build** = can be done in code now. **Needs** = an outside account,
approval, licence or partner.

## Journey and risk (brief §6, §15) — highest impact
- Build: per-stretch route risk with estimated arrival time at each stretch, forecast for that time, warnings
  in force there, climate context, and the single worst finding kept visible.
- Build: alternative routes where the router offers them, with reasons; never call a route "safe".
- Build: fuel, food and medical points along the route from OpenStreetMap.
- Build: a transparent risk engine module and `docs/RISK_METHODOLOGY.md`.
- Needs: road closure and traffic feeds (NHAI, state traffic police): no public API found yet; adapter only.

## Warnings (§5, §8)
- Done (Dec 2026): persistent alert log with status, revision chain, first/last seen, original severity untouched;
  alert centre filters; source registry and health page. Still to do: filter by source once there is more than one.
- Build: source adapters registry; SACHET live. Candidate extra sources to verify: NCS earthquakes, CWC flood
  forecasts, CPCB AQI, INCOIS ocean alerts. Each needs its access and licence checked (`OFFICIAL_DATA_SOURCES.md`).

## Trust labels (§4B)
- Build: source, issue time and lead-time grouping (days 1–3, 4–7, 8–10, 11–16) on forecasts; "climate is not a
  forecast" note on historical figures; data-completeness note.

## Companion and safety (§11, §12, §13)
- Build: expiring family links (with chosen lifetime) and revocation; check-in reminder to the traveller before
  escalation; "missed check-in" wording distinct from SOS; SOS copyable message, last-known location with time,
  accurate "opens your dialler" labels; offline pack "last synced" and stale markers.
- Needs: SMS to contacts (each message type needs a DLT template).

## Admin and operations (§16, §17, §22)
- Build: admin page for source health, warnings, users count, AI usage; roles; audit log.
- Build: notification log with attempted/delivered status.
- Build: CI workflow (tests + build), migrations approach, backup notes.
- Needs: hosting, monitoring/error-tracking accounts.

## Community reports (§7)
- Build: reports with moderation queue, labelled "Community report" until verified.

## Images (§19)
- Build: Wikimedia Commons images for places with licence metadata (Commons API, no key).
- Needs: Unsplash/Pexels API keys if wanted.

## Platforms (§23)
- Needs: real Android and iPhone testing; Play Console. iOS native app is out of scope; the PWA serves iPhone.

## External accounts (launch blockers)
Domain + HTTPS hosting; Google OAuth client; SMTP; MSG91 + DLT; Anthropic API key; Swiggy Builders Club
approval and logo; Google Play developer account; IMD commercial terms; Open-Meteo commercial plan or
self-hosting; self-hosted OSRM; map depiction check with a compliant provider.
