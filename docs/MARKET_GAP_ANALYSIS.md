# Market gap analysis

Research date: 2026-12-16. Based on COMPETITOR_RESEARCH.md, OFFICIAL_DATA_SOURCES.md and DATA_LICENSING_RESEARCH.md. Claims are sourced there.

## 1. What competitors already do well

| Capability | Who does it well | Implication for Aagah |
|---|---|---|
| Official warnings and nowcasts | IMD Mausam, SACHET (CAP, SMS, Cell Broadcast rollout), Damini (lightning), FloodWatch India, BhooKamp | Don't compete on authority. **Aggregate, attribute and link back.** |
| Weather at arrival time along a route | **Weather Enroute** (Android): per-stop arrival forecast, departure slider, 4-level journey risk | The "unique" claim is weaker than assumed. Differentiate on official warnings, climatology and India-specific hazards. |
| Live traffic, crowd incidents, accident-prone zones | Google Maps (voice alerts, proactive disruption alerts, fog/flood reports), Mappls (potholes, black spots, police partnerships) | Don't build live traffic. Deep-link to Google Maps / Mappls for turn-by-turn navigation. |
| Family location, SOS, crash detection | Life360, bSafe (timer check-in, Follow Me), Family Link, Google Maps location sharing | Basic sharing is commoditised. Aagah's angle is **trip-aware** check-ins. |
| Emergency dispatch | 112 India (ERSS, SHOUT), Himmat Plus, Rajmargyatra (1033) | Integrate via dial or deep-link. Never position Aagah as an emergency service. |
| Flood early warning for communities | ClimMaTech "Aagah" (same name), Google Flood Hub with CWC | Name conflict. See risks. |

## 2. Where Aagah can differentiate

1. **Journey-level risk at arrival time, with official warnings attached.** No competitor found combines all of these:
   - a forecast at ETA per segment,
   - live SACHET CAP polygons intersected with the route and time window,
   - historical IMD climatology for the date.

   Weather Enroute does the first alone; SACHET and Mausam do the second alone.
2. **Far-future trip planning (beyond 16 days).** Climatology for the travel dates (e.g., "Leh in the 3rd week of July: X% of days with heavy rain, landslide season") is absent from all the reviewed apps.
3. **India-specific route hazards.** Seasonal pass closures (BRO), ghat landslide corridors, fog belts (IMD Route Forecast covers fog only), and coastal high-wave alerts (INCOIS). Official data is fragmented and mostly not machine-readable. Curation is a moat.
4. **Trip-aware family safety.** Share link tied to an itinerary, an expected check-in per leg, auto-escalation when a check-in is missed **and** the leg is in a warned area, and one-tap 112 / 1033 hand-off. bSafe and Life360 have timers, but no hazard context.
5. **Offline / low-connectivity.** A pre-downloaded trip pack: route, warnings snapshot, help points, emergency numbers, SMS fallback. Hill and highway travel has patchy coverage. Offline support in the competitors was not found (Not verified for Mappls and Google offline maps' hazard layers).
6. **Plain-language, multilingual safety guidance** layered over official alerts (SACHET UI has 12 languages; most travel apps are English-first).

## 3. Risks

| Risk | Severity | Note |
|---|---|---|
| **Licensing:** Open-Meteo free tier non-commercial; IMD gridded data commercial use needs permission; OSRM demo not for production | High | Must be resolved before any monetisation (ads, subscriptions, affiliate/Instamart kit). |
| **Brand:** "Aagah" already used by ClimMaTech for flood warnings. "Rakshak" also taken by them. | High | Trademark search and possible rename. |
| **Liability:** users acting on a "low risk" rating during an official red alert | High | Official warnings must always override computed scores. Show issuer, timestamp and disclaimers. Never suppress a CAP alert. |
| **Data freshness and availability:** SACHET RSS has no SLA; IMD API terms are unknown; no feeds for CWC, NCS, BRO or traffic police | Medium | Monitor staleness and show "last updated". Degrade gracefully. |
| **Big-platform encroachment:** Google Maps adding weather-on-route or CAP alerts in India | Medium | Google already shows flood, fog and accident alerts. Focus on planning ahead, climatology and family features. |
| **Duplicating government apps:** user confusion with SACHET or Mausam | Low–Medium | Position as a "travel layer on top of official sources". |
| **Privacy:** location sharing, SOS, minors (DPDP Act 2023) | Medium | Consent flows, data minimisation, retention limits, parental consent for minors. DPDP specifics were not researched here. |
| **SMS cost and DLT compliance** for check-in/SOS fallback | Medium | DLT templates are needed before launch. |

## 4. Prioritised gap list (what to build or fix)

| Priority | Gap | Type | Why now |
|---|---|---|---|
| P0 | Replace the Open-Meteo free endpoint with a commercial plan (Professional if archive/climate endpoints are used) or a self-hosted instance | Licensing | Blocks commercial launch |
| P0 | Get IMD written permission for gridded climatology, or switch to ERA5 / ERA5-Land with attribution | Licensing | Blocks commercial launch |
| P0 | Self-host OSRM (India extract) | Licensing / reliability | Demo server not for production |
| P0 | Trademark clearance for "Aagah" (and avoid "Rakshak") | Brand | Rename cost grows with time |
| P0 | Treat a SACHET CAP alert on the route and time window as a hard override of the computed risk; show issuer and link | Safety | Liability |
| P1 | Write to NDMA for SACHET reuse terms; add attribution UI | Licensing | Low effort, removes ambiguity |
| P1 | Apply for an IMD API account (district warnings, nowcasts) as a second official source alongside CAP | Data | Richer district-level warnings |
| P1 | Curated seasonal hazard layer: BRO pass closures, landslide-prone ghats, fog corridors | Data / moat | No machine-readable official source exists |
| P1 | Trip-aware check-ins with auto-escalation and 112 / 1033 deep links; SMS fallback (DLT registered) | Feature | Core differentiator vs Life360 / bSafe |
| P1 | Offline trip pack (PWA cache) | Feature | Connectivity on hill and highway routes |
| P2 | INCOIS high-wave RSS for coastal routes; USGS GeoJSON (or an NCS agreement) for earthquakes; CPCB AQI via data.gov.in, once the endpoint is confirmed | Data | Broader hazard coverage |
| P2 | FSI fire alerts (no API): consider NASA FIRMS after a terms review | Data | Seasonal (Feb–Jun) relevance in forested routes |
| P2 | Image sources: use Wikimedia Commons with per-file licence metadata, or Unsplash with hotlink, attribution and download tracking; drop Pexels (keys paused) | Licensing | Compliance |
| P3 | Partnerships: Mappls or state traffic police for closures; ClimMaTech-type local flood networks | BD | Fills the real-time road-status gap |

## 5. Positioning statement (draft)

"Aagah (working name) answers one question before and during an Indian road trip: *what will conditions be where I'll be, when I'll be there, and what are official agencies warning about?* It is built on IMD, NDMA, CWC and INCOIS sources with clear attribution, plus trip-aware check-ins for family. It complements 112, SACHET and your navigation app; it does not replace them."
