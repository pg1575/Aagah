# Data licensing research: commercial use

Research date: 2026-12-16. Method: web search excerpts. Live page fetches were blocked in this session, so **re-read every linked term page before launch**. This is not legal advice.

Labels:
- **[P]** Primary page (search excerpt).
- **[S]** Secondary source.
- **Not verified.** No source found.

---

## 1. Commercial launch blockers (ranked)

| # | Blocker | Why | Fix / contact |
|---|---|---|---|
| 1 | **Open-Meteo free tier** (forecast + elevation at api.open-meteo.com) | The free API is **non-commercial only**. Ads, subscriptions and commercial products count as commercial. [P] https://open-meteo.com/en/terms | Buy a commercial plan (customer-api.open-meteo.com + key) or self-host the open-source server (AGPL code; data CC BY 4.0). Contact info@open-meteo.com |
| 2 | **IMD gridded rainfall/temperature (climatology)** | No open licence found. The GEE catalog relays IMD's condition: "reproducing the material for commercial purposes is not permitted unless permission is obtained from the competent authority". [P] https://developers.google.com/earth-engine/datasets/catalog/IMD_RAINFALL. IMD also refuses commercial use of AWS data (RTI reply) [P] https://internal.imd.gov.in/section/rti/rticases/20260112_rti_211.pdf | Written permission from IMD: Climate Research & Services, Pune (https://rcc.imdpune.gov.in), and the IMD API nodal officer (old doc lists sankar.nath@imd.gov.in; may be outdated). Fallback: ERA5 / ERA5-Land (Copernicus licence, commercial allowed with attribution; not re-verified here). |
| 3 | **OSRM public demo server** | Demo only: "heavy usage" forbidden, no SLA, "should not be used in production". A 2015 maintainer reply says access was "only for non-commercial services". [S/P community] https://community.openstreetmap.org/t/osrm-route-api-rate-limit/114082 ; https://lists.openstreetmap.org/pipermail/osrm-talk/2016-January/001092.html | Self-host OSRM (Docker, Geofabrik India extract, about 1–2 GB) or use a paid router (GraphHopper, Stadia, Mappls). |
| 4 | **Brand name "Aagah"** | ClimMaTech already markets "Aagah" as a flood forecast and early-warning app, plus "Rakshak" sirens (see COMPETITOR_RESEARCH.md §4). | Trademark search on IP India (classes 9, 42, 45). Trademark counsel. |
| 5 | **SACHET CAP reuse** | No published reuse or redistribution terms found. Not verified. | Email NDMA / SACHET (C-DOT) for written OK and attribution wording. Keep issuer attribution and links to the original alert. |
| 6 | **IMD APIs (if adopted)** | Terms are not public. Access needs an account or IP whitelisting and manual approval. | api.imd.gov.in account + written terms. |
| 7 | **Bhuvan / NRSC layers (if used)** | Downloads are for non-commercial use. Commercial EO data goes through NSIL. [P] https://www.nrsc.gov.in/nrscnew/termsConditions.php | NRSC / NSIL |
| 8 | **Pexels API** | New API key issuance is **paused**, and rate-limit increases are paused. [P] https://help.pexels.com/hc/en-us/articles/900005852323 | Use Unsplash, Wikimedia Commons, or your own photos. |
| 9 | **SMS (MSG91)** | Indian commercial SMS needs TRAI DLT entity, header and template registration. Provider terms not researched here. | MSG91 / DLT portal of the operator |

---

## 2. Per-source terms

### Open-Meteo
- Free tier: non-commercial; <10,000 calls/day, 5,000/hour, 600/min, 300,000/month. [P] https://open-meteo.com/en/terms
- Commercial plans [P, Open-Meteo's own launch post] https://openmeteo.substack.com/p/api-subscriptions-for-commercial:
  - **Standard: USD 29/month, 1M calls/month.**
  - **Professional: USD 99/month, 5M calls/month.** Professional **adds Historical Weather, Ensemble and Climate Change APIs**, so Aagah needs Professional if it uses archive or climate endpoints commercially.
  - Enterprise: custom.
- The live pricing page (https://open-meteo.com/en/pricing) shows the call budgets. Whether current prices are unchanged is **Not verified**: third-party sites quote the same figures, and one lists a 10M-call tier at USD 185, also Not verified.
- Data licence: CC BY 4.0. Attribution with a link to open-meteo.com is required.
- Governing law: Switzerland. Terms can change at any time.

### OSRM demo server
- See blocker 3. Policy page: "Demo-server" wiki in the Project-OSRM GitHub (could not open; Not verified verbatim).
- If used at all, set an identifying User-Agent.

### OpenStreetMap (ODbL 1.0)
- Rendered maps and route geometries shown to users are **Produced Works**. Attribution "© OpenStreetMap contributors" must be visible near the map without interaction. [P] https://osmfoundation.org/wiki/Licence/Attribution_Guidelines (adopted 2021-06-25).
- **Share-alike applies to Derivative Databases.** If Aagah publishes or redistributes a database built from OSM (e.g., an exported help-points dataset mixed with other data), that database must be offered under ODbL. Recipients of a Produced Work may request the derivative database. [P] https://wiki.openstreetmap.org/wiki/Open_Data_License/Community_Guidelines
- GODL-India data is listed as ODbL-compatible on the OSM wiki [S] https://wiki.openstreetmap.org/wiki/Government_Open_Data_License_-_India
- Do not use tile.openstreetmap.org commercially. Aagah uses OpenFreeMap, which is fine.

### OpenFreeMap
- Free, no API key, no registration, no stated view or request limits. "As-is", no warranty. ToS updated 2025-02-26. Disputes go to arbitration in Budapest. [P] https://openfreemap.org/tos/
- Attribution: "OpenFreeMap © OpenMapTiles Data from OpenStreetMap". [P] https://openfreemap.org
- No commercial restriction was found. The full ToS was not read; Not verified.
- Risk: no SLA. Plan a fallback (self-host the planet tiles, or MapTiler, Stadia, etc.).

### GeoNames
- CC BY 4.0, commercial use allowed, credit GeoNames with a link. [P] https://www.geonames.org/export/
- Free web services have credit caps (figures vary by source). Premium credits are prepaid and include an SLA (e.g., 100k credits for EUR 99 on an order form, current price Not verified). [P] https://www.geonames.org/commercial-webservices.html
- Using the dumps offline avoids web-service limits.

### Wikidata / Wikimedia Commons
- Wikidata structured data: CC0, no attribution required. https://www.wikidata.org/wiki/Wikidata:Licensing
- Commons: **licence is per file**. Each image needs author, licence name and link, and a link to the file page. CC BY-SA images also impose share-alike on adaptations (not on mere display). Filter to CC0, PD, CC BY and CC BY-SA, and store licence metadata per image. Avoid "fair use" or non-free files. https://commons.wikimedia.org/wiki/Commons:Reusing_content_outside_Wikimedia
- Policy: a descriptive User-Agent is required.

### GODL-India (data.gov.in)
- Gazetted 13 Feb 2017. Allows **commercial and non-commercial use** of NDSAP data published on the OGD platform. Attribution to the provider, the source and the licence (with URL) is required, and rights terminate on non-compliance. [S] https://www.wikipedia.org/wiki/GODL ; official text https://data.gov.in/government-open-data-license-india (not fetched).
- Covers only data published under NDSAP / OGD. It does **not** automatically cover IMD, NCS, NRSC or other agency portals.
- Applies to: India Post PIN directory (data.gov.in), CPCB AQI (if fetched from data.gov.in).

### IMD data policy
- Gridded data: commercial reproduction needs permission (above).
- AWS data: no commercial use (RTI).
- Priced data supply exists historically: https://mausam.imd.gov.in/chennai/mcdata/data_supply.pdf. Current rates: **Not verified**.
- Website content: Not verified.

### SACHET
- See blocker 5. No terms found.

### Unsplash (API)
- **Hotlinking is required**: use the `urls` returned by the API, don't rehost. [P] https://help.unsplash.com/api-guidelines/guideline-hotlinking-images
- **Attribution**: credit both the photographer and Unsplash, with links (photographer profile, Unsplash). [P] https://help.unsplash.com/articles/2511315-guideline-attribution
- **Download tracking**: when a user does a download-like action (e.g., picks an image), call `photo.links.download_location`. [P] https://help.unsplash.com/api-guidelines/guideline-triggering-a-download
- The access key must stay secret, so proxy client calls.
- Demo apps get 50 req/h. Production needs an approval application. (Commonly documented; not re-verified this session.)
- Photos are under the Unsplash License: free commercial use, but not to build a competing service or to compile photos.

### Pexels (API)
- Default limits 200 req/h, 20,000/month. **New key issuance paused**, limit increases paused. Show a prominent "Photos provided by Pexels" link, and credit the photographer where possible. Don't copy core functionality. No wallpaper apps. [P] https://help.pexels.com/hc/en-us/articles/900005852323 ; https://www.pexels.com/api/documentation/
- Hotlinking rules: Not verified.

### Google Maps Platform (if considered)
- **No caching of Google Maps Content** except as allowed in the Service Specific Terms:
  - `place_id` may be stored indefinitely.
  - lat/lng from some APIs (e.g., Directions) may be cached for at most **30 days**.
  - [P] https://cloud.google.com/maps-platform/terms/maps-service-terms ; https://developers.google.com/maps/documentation/places/web-service/policies
- Places photos: there is no caching exception (third-party reading, [S]). Author attributions must be shown with each photo [P, Places policies].
- Some content (e.g., Geocoder SDK, Address Validation) may not be shown on a non-Google map, and Address Validation content may not be used "with any map" [P]. Routes API specific display and storage terms: **Not verified**. Assume Routes/Directions results shown on a map should use a Google map.
- **Implication:** Google route or place data cannot be mixed onto the OpenFreeMap/OSM map or stored for offline packs.
- India pricing: free monthly calls per SKU (70K Essentials / 35K Pro / 7K Enterprise) for India billing accounts. [P] https://mapsplatform.google.com/intl/en_in/pricing/

### MapmyIndia / Mappls APIs
- Pricing is **not published**. The developer console offers a free trial or quota, and production goes via sales. [S] https://maps.guru/blog/google-maps-alternatives-indian-startups (vendor-biased).
- Historic figures: Rs 25,000/month for 10k calls (2015) [S]. Out of date.
- Logo and attribution cannot be removed [S].
- Contact: https://about.mappls.com/api/

### Others in the stack (not deeply researched)
- **Anthropic API**: commercial use allowed under the Anthropic Commercial Terms. Show users an AI-generated disclaimer for safety advice.
- **Web push (VAPID)**: no licensing issue.
- **Swiggy Instamart MCP**: partner terms Not verified. Confirm affiliate and commercial terms with Swiggy.

---

## 3. Who to contact

| Topic | Contact |
|---|---|
| Open-Meteo commercial plan | info@open-meteo.com / https://open-meteo.com/en/pricing |
| IMD gridded data commercial permission | IMD Climate Research & Services, Pune (https://rcc.imdpune.gov.in); DGM office, IMD New Delhi |
| IMD APIs | https://api.imd.gov.in (create account); nodal officer per https://mausam.imd.gov.in/responsive/apis.php |
| SACHET reuse | NDMA (https://ndma.gov.in) / C-DOT SACHET team |
| CWC flood forecasts | CWC Flood Forecast Monitoring Directorate (https://cwc.gov.in) |
| NCS earthquake data | https://seismo.gov.in/eventwave_datasupply |
| INCOIS alerts | https://incois.gov.in |
| Bhuvan / EO data | NRSC; NSIL for commercial |
| Brand clearance | IP India trademark search (https://ipindia.gov.in), trademark counsel |
| Mappls APIs | https://about.mappls.com/api/ sales |
