# Official and open data sources

Research date: 2026-12-16. Method: web search excerpts only. Live fetches of open-meteo.com, mausam.imd.gov.in and api.imd.gov.in were blocked by this session's network allowlist, so endpoint behaviour was **not** tested.

**Status key**
- **Verified.** The claim appears in a search excerpt of the owner's own page.
- **Pending.** The source exists, but access terms, API or licence need confirmation or a request.
- **Unavailable.** No public machine-readable access was found.

"Not verified" means no source was found. **No API is assumed to exist unless one is cited.**

---

## Summary: machine-readable feeds usable today

| Agency | Public machine-readable feed found? | Notes |
|---|---|---|
| IMD | **Partly.** An API Management portal exists (api.imd.gov.in) with account creation. An older API needs IP whitelisting. Terms are not public. | Gridded data is downloadable as files, but **commercial reproduction needs permission**. |
| NDMA SACHET | **Yes.** Public CAP RSS. | Reuse terms not found. |
| CWC | **No.** A portal and app exist. API exchange is inter-agency only. | |
| NCS | **No public feed found.** Data supplied "on payment basis" via an undertaking form. | |
| INCOIS | **RSS for High Wave / Swell Surge alerts** (since 2016). Feed URLs not confirmed. | No tsunami or ocean-state API found. |
| CPCB AQI | **Unclear.** The data.gov.in resource page says "API for this resource does not exist". An older tutorial shows a working endpoint. | Test before relying on it. |
| FSI fire | **No.** SMS and email alerts only, with registration. | |
| NHAI / BRO / traffic police | **No.** | |

---

## IMD (India Meteorological Department)

| Field | Gridded rainfall 0.25° / temperature 1° (IMD Pune) | City forecast / current weather / nowcast / district warnings (APIs) | Website warnings and nowcasts (HTML) |
|---|---|---|---|
| Data | Daily gridded rainfall 1901–present (0.25°). Max/min temperature (1°). | 7-day city forecast (`/api/v1/cityforecast`, `/cityforecastloc`), current weather by station (`/api/v1/current_wx`). Lists also mention district nowcast, district warning, station nowcast, and district/state rainfall. | District-wise warnings, station/district nowcasts (3-hourly). |
| Access method | File download (binary / NetCDF) from IMD Pune CRS: https://rcc.imdpune.gov.in/download.php. Also mirrored on Google Earth Engine `IMD/RAINFALL`. | REST. New "IMD API Management Platform" with "Create Account" and "Explore APIs": https://api.imd.gov.in/ ; reference https://api.imd.gov.in/public/api_reference.html. Older access: **public IP whitelisting** form https://city.imd.gov.in/citywx/api_request.php, then a confirmation email to IMD. Doc: https://mausam.imd.gov.in/Forecast/marquee_data/API_doc.pdf | HTML pages, e.g. https://mausam.imd.gov.in/imd_latest/contents/districtwisewarnings_mc.php?id=1. Not an API. Scraping terms: Not verified. |
| Coverage | All India | City and station-level | District-level |
| Refresh | Annual archive, plus provisional real-time (values may be revised; per imdR docs https://cloud.r-project.org/web/packages/imdR/refman/imdR.html) | Not verified (nowcast is 3-hourly per IMD) | Several times a day |
| Licence | **No open licence found.** The GEE catalog says "reproducing the material for commercial purposes is not permitted unless permission is obtained from the competent authority"; in GEE it is for non-commercial users only. https://developers.google.com/earth-engine/datasets/catalog/IMD_RAINFALL | Not public. An IMD RTI reply says IMD "does not permit the use of AWS data for any commercial purposes" https://internal.imd.gov.in/section/rti/rticases/20260112_rti_211.pdf | Not verified |
| Attribution | Acknowledge IMD; cite Pai et al. (2014) (temperature: Srivastava et al. 2009) | API page asks for IMD attribution (via search excerpt) | — |
| Cost | Free download. Commercial: by permission, price Not verified. | Not verified. Historically, IMD data supply is priced (https://mausam.imd.gov.in/chennai/mcdata/data_supply.pdf exists; contents Not verified). | Free to view |
| Authentication | None for download | Account (new portal) and/or IP whitelist | None |
| Limitations | Commercial use needs permission. Real-time grids are provisional. | Terms are not published. Approval is manual. Nodal contact in the old doc: Dr. Sankar Nath (sankar.nath@imd.gov.in), possibly outdated. | No structured feed. Use SACHET CAP for IMD warnings instead. |
| Status | **Pending** (commercial permission) | **Pending** (apply) | Verified (exists) / not machine-readable |

## NDMA SACHET (CAP)

| Field | Value |
|---|---|
| Name | SACHET Integrated Alert System (NDMA, built by C-DOT) |
| Data | CAP 1.2 alerts from IMD, CWC, INCOIS, state SDMAs and others. Polygons/areas, severity, validity. |
| Access method | RSS index `https://sachet.ndma.gov.in/cap_public_website/rss/rss_india.xml` → per-alert CAP XML. Portal https://sachet.ndma.gov.in. Feed URL confirmed via an aggregator listing (https://feeder.co/discover/9849e09d91/sachet-ndma-gov-in-cap_public_website-rss-rss_india-xml) and the app's existing integration. The C-DOT brochure lists RSS as a dissemination channel: https://cdot.in/cdotweb/assets/docs/products/dms/cap.pdf |
| Coverage | All India, state/district targeting |
| Refresh | Event-driven. Polling interval guidance: Not verified. |
| Licence | **Not verified.** No reuse terms found. CAP is an open standard. Vikaspedia describes RSS as meant for agencies and news organisations to pass warnings on. |
| Attribution | Not verified. Recommended: "Source: NDMA SACHET / issuing agency (e.g., IMD)". |
| Cost | Free |
| Authentication | None |
| Limitations | No SLA. No documented rate limits. Polygons vary by issuer. Reuse permission is undocumented. |
| Status | **Verified** (feed exists), **Pending** (reuse terms) |

## CWC flood forecasting

| Field | Value |
|---|---|
| Data | Level and inflow forecasts at about 592 stations, plus 7-day advisory flood forecasts and inundation forecasts |
| Access method | Web portals: https://ffs.india-water.gov.in, aff.india-water.gov.in (7-day advisory), inf.cwc.gov.in (inundation), per a CWC presentation https://nidm.gov.in/pdf/acrc26/Preparatory%20Session/2.%20CWC.pdf. FloodWatch India app. **No public API found.** API exchange is described only for state agencies via nodal officers. |
| Coverage | Major Indian river basins |
| Refresh | Not verified (forecasts issued daily in flood season) |
| Licence / Attribution / Cost | Not verified |
| Authentication | N/A |
| Limitations | Warnings reach the public through SACHET CAP, which is the practical route today |
| Status | **Unavailable** (API). Contact CWC Flood Forecast Monitoring Directorate. |

## National Centre for Seismology (NCS)

| Field | Value |
|---|---|
| Data | Earthquake catalogue (location, magnitude, depth) |
| Access method | Web archive search https://seismo.gov.in/MIS/riseq/earthquake/archive (dynamic page). Event/waveform data via request form and undertaking https://seismo.gov.in/eventwave_datasupply. BhooKamp app. **No public JSON/RSS/FDSN feed found** for riseq.seismo.gov.in. |
| Coverage | India and surroundings |
| Refresh | Near real-time on the website |
| Licence | Not verified. Data is supplied to user agencies "on payment basis" (seismo.gov.in excerpt). |
| Cost | Paid (amount Not verified) |
| Authentication | Request and undertaking |
| Limitations | Fallback: USGS real-time GeoJSON feeds (public domain, global): https://earthquake.usgs.gov/earthquakes/feed/ |
| Status | **Unavailable** (public API) |

## INCOIS

| Field | Value |
|---|---|
| Data | High Wave and Swell Surge alerts; tsunami bulletins (INCOIS is an Indian Ocean Tsunami Service Provider); INDOFOS ocean-state forecasts (waves and swell, 72 h+) |
| Access method | RSS feeds launched in 2016 for High Wave / Swell Surge alerts: https://incois.gov.in/portal/rss.jsp. Feed URLs and CAP formatting: **Not verified**. Ocean-state API: Not found. Tsunami API: Not found. Coastal alerts also reach SACHET. |
| Coverage | Indian coast and Indian Ocean |
| Refresh | Event-driven / daily forecasts |
| Licence / Attribution / Cost | Not verified |
| Authentication | None (RSS) |
| Status | **Pending** (RSS exists; confirm format and terms) |

## CPCB AQI

| Field | Value |
|---|---|
| Data | Hourly station AQI and pollutants from CAAQMS |
| Access method | data.gov.in resource "Real time Air Quality Index from various locations" https://data.gov.in/resource/real-time-air-quality-index-various-locations. **That page states "The API for this resource does not exist" (Request API).** A 2022 tutorial used `api.data.gov.in/resource/3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69?api-key=…&format=json` (https://www.listendata.com/2022/07/pollution-in-india-real-time-aqi-data.html). Current status: Not verified. CPCB dashboard (app.cpcbccr.com) has no documented public API (Not verified). |
| Coverage | ~500+ stations (2021: 276 stations / 145 cities per CEEW) |
| Refresh | Hourly |
| Licence | GODL-India (if served via data.gov.in) |
| Attribution | CPCB, data.gov.in |
| Cost | Free |
| Authentication | data.gov.in API key (free account) |
| Status | **Pending** (test endpoint) |

## FSI forest fire alerts

| Field | Value |
|---|---|
| Data | Near-real-time fire points (MODIS and SNPP-VIIRS, NASA-ISRO-FSI), large-fire tracking, pre-fire alerts |
| Access method | SMS and email to registered users. Web views at https://fsiforestfire.gov.in. **No API found.** |
| Refresh | 30–60 min after NRSC processing (40–60 min after satellite overpass) |
| Licence / Attribution / Cost | Not verified |
| Limitations | FSI advises not to rely solely on satellite alerts. A mining/industrial mask is applied. Raw fire points are available globally from NASA FIRMS (separate terms, not researched here). |
| Status | **Unavailable** (API) |

## NHAI / Rajmargyatra

| Field | Value |
|---|---|
| Data | Toll plazas, amenities, complaints, 1033 helpline |
| Access method | App only (https://pib.gov.in/PressReleasePage.aspx?PRID=2100383). **No public API found.** MoRTH road layers are on PM GatiShakti with API integration for government users only (https://morth.nic.in/sites/default/files/circulars_document/OM-dated-23-July-2025-PM.pdf). |
| Status | **Unavailable**. Link out to 1033. |

## State traffic police

| Field | Value |
|---|---|
| Data | Diversions and closure advisories |
| Access method | PDFs and X posts (e.g., https://traffic.delhipolice.gov.in). Partnerships with navigation apps (Gujarat Police–Mappls; Delhi Traffic Police–navigation platforms). **No open feed found.** Commercial aggregate: Lepton Software "Road Closures and Incidents – India" (quote-based) https://datarade.ai/data-products/road-closures-and-incidents-warnings-india-lepton-software |
| Status | **Unavailable** (open). Commercial option exists. |

## BRO (Border Roads Organisation) road status

| Field | Value |
|---|---|
| Data | Pass openings and closures (Zojila, Rohtang, etc.) |
| Access method | Press releases, PIB, social media, district administration orders, J&K Traffic Police on X. **No structured status page or feed found** on bro.gov.in. |
| Status | **Unavailable**. Manual curation needed for seasonal pass closures. |

## Open-Meteo

| Field | Value |
|---|---|
| Data | Forecast (up to 16 days, multiple models), elevation, historical/archive, ensemble, climate, air quality, flood (GloFAS) |
| Access method | REST JSON at api.open-meteo.com (free). Paid: customer-api.open-meteo.com with API key. |
| Coverage | Global |
| Refresh | Hourly model updates (per model) |
| Licence | Data CC BY 4.0 |
| Attribution | Required ("Weather data by Open-Meteo.com") |
| Cost | Free tier is **non-commercial only**: <10,000 calls/day, 5,000/hour, 600/minute, 300,000/month (https://open-meteo.com/en/terms, search excerpt). Paid tiers: see DATA_LICENSING_RESEARCH.md. |
| Authentication | None (free), API key (paid) |
| Limitations | Commercial use of the free tier is not allowed |
| Status | **Verified** (terms); **Pending** (exact current prices) |

## OSRM / OpenStreetMap

| Field | Value |
|---|---|
| Data | Road routing (OSRM), map data (OSM) |
| Access method | Public demo `router.project-osrm.org` / self-hosted OSRM (Docker) on Geofabrik India extract |
| Coverage | Global |
| Refresh | OSM: minutely diffs. Demo server: periodic. |
| Licence | OSM data ODbL 1.0. OSRM software BSD-2. |
| Attribution | "© OpenStreetMap contributors" + ODbL link: https://osmfoundation.org/wiki/Licence/Attribution_Guidelines |
| Cost | Free (self-host infra cost) |
| Authentication | None |
| Limitations | Demo server: "heavy usage" forbidden, no SLA, not for production; historically "only for non-commercial services" (2015). https://community.openstreetmap.org/t/osrm-route-api-rate-limit/114082 |
| Status | **Verified** (demo unsuitable for production) |

## GeoNames

| Field | Value |
|---|---|
| Data | Gazetteer (places, admin units, postal codes) |
| Access method | Dump downloads https://download.geonames.org/export/dump/ and web services (username) |
| Licence | CC BY 4.0 https://www.geonames.org/export/ |
| Attribution | Credit GeoNames with a link |
| Cost | Free web services with daily/hourly credit caps (figures vary by source: 20k–30k/day; Not verified). Premium credits (e.g., 100k credits for EUR 99 on one order form, Not verified as current) https://www.geonames.org/commercial-webservices.html |
| Authentication | Username |
| Status | **Verified** (licence) |

## Wikidata / Wikimedia Commons

| Field | Value |
|---|---|
| Data | Structured place data (Wikidata), images (Commons) |
| Access method | SPARQL https://query.wikidata.org, dumps, Action/REST API |
| Licence | Wikidata structured data: CC0. Commons: **per-file licence** (CC BY, CC BY-SA, PD, etc.) |
| Attribution | Wikidata: none required. Commons: per file (author, licence, link). |
| Cost | Free |
| Authentication | None. A descriptive User-Agent is required by Wikimedia policy. |
| Limitations | Query service timeouts and rate limits |
| Status | **Verified** (well-established; not re-fetched this session) |

## India Post PIN directory

| Field | Value |
|---|---|
| Data | Post offices, PIN, circle/region/division, district, state. A variant includes lat/long. |
| Access method | data.gov.in "All India Pincode Directory till last month" https://data.gov.in/resource/all-india-pincode-directory-till-last-month. **That page says "The API for this resource does not exist"**, so use CSV download. A lat/long variant was mentioned on community.data.gov.in (resource 0a0764783fd34e2cb2d2581876f56d77, Not verified). DataMeet mirrors exist. |
| Refresh | Monthly |
| Licence | GODL-India |
| Attribution | India Post / data.gov.in, GODL-India |
| Cost | Free |
| Limitations | Lat/long quality is known to be inconsistent (Not verified quantitatively) |
| Status | **Verified** (download); API unavailable |

## data.gov.in (OGD Platform India)

| Field | Value |
|---|---|
| Data | Thousands of government datasets |
| Access method | CSV/JSON/XML downloads. REST `api.data.gov.in/resource/{id}?api-key=` for resources that have an API. |
| Licence | **GODL-India** (gazetted 13 Feb 2017, under NDSAP 2012): commercial and non-commercial use allowed with attribution. https://data.gov.in/government-open-data-license-india |
| Authentication | Free API key |
| Limitations | Many resources have no API ("Request API"). Uptime is variable. |
| Status | **Verified** |

## Bhuvan / NRSC

| Field | Value |
|---|---|
| Data | Thematic maps, LULC, satellite imagery, OGC services. Bhoonidhi (EO data, STAC API). |
| Access method | Bhuvan web/OGC services. Bhoonidhi Open Data Access API (STAC), enabled on request to bhoonidhi@nrsc.gov.in (https://www.nrsc.gov.in/nrscnew/assets/pdf/brochures/Bhoonidhi_Brochure_2025.pdf) |
| Licence | Downloads are **for non-commercial purposes** with attribution to NRSC/ISRO; value-added products are allowed (https://www.nrsc.gov.in/nrscnew/termsConditions.php). Commercial EO data goes through **NSIL** (Space Policy 2023). |
| Cost | Free (non-commercial). Commercial via NSIL. |
| Authentication | Registration |
| Status | **Pending** (commercial use needs permission) |

## Other sources currently in the app

| Source | Licence / status (brief) |
|---|---|
| OpenFreeMap tiles | Free, no key, no stated view limits. ToS updated 2025-02-26, "as-is", no SLA. Attribution "OpenFreeMap © OpenMapTiles Data from OpenStreetMap". https://openfreemap.org/tos/ |
| Census/DataMeet district boundaries | DataMeet repos are generally CC BY 4.0 / ODbL depending on the repo. Not verified per file. Note: Indian official boundary depiction rules (Survey of India) apply to maps showing national borders. |
| HDX OSM exports (help points) | ODbL (OSM data) |
