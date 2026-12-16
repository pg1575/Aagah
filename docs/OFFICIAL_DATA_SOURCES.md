# Official and external data sources

Checked 16 December 2026 by web research. "Verified" = the access method and terms were read on the
provider's own pages. "Pending" = exists, but terms or access not confirmed. Re-check before launch.

| Name | Data | Access | Coverage | Refresh | Licence / commercial use | Attribution | Cost | Auth | Limits | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| IMD API platform (api.imd.gov.in) | City 7-day forecast, current weather (AWS/stations), warnings, bulletins | REST API; IP whitelisting via a request form, then email approval | India, by city/station | Varies by product | IMD terms; an RTI reply (Jan 2026) says AWS data may not be used commercially; other products need a request stating purpose | IMD | Unclear; data supply via IMD Pune is paid | Whitelisted IP | One IP at a time; approval by nodal officer | Pending — owner filed a non-commercial profile |
| IMD gridded rainfall 0.25° / temperature 1° | Daily rain 1901–, Tmax/Tmin 1951– | Download (IMD Pune) | India land | Annual | Research use; commercial terms to confirm with IMD | IMD Pune | Free download | None | Used for the 26-year climate figures | Pending (licence) |
| NDMA SACHET | CAP alerts from IMD, CWC, INCOIS, GSI, SDMAs | Public RSS/CAP feed and polygon files | India | Minutes | Public alerts; redistribution terms not published | Issuing agency | Free | None | No SLA | Live in app; terms pending |
| CWC flood forecasting | River levels, level and inflow forecasts (~350 stations), 7-day advisory | Websites ffs.india-water.gov.in, aff.india-water.gov.in; CAP alerts via SACHET | Major basins | Hourly in monsoon | Data policy 2013 (NDSAP); no public API found | CWC | Free (web) | None | No documented API; scraping not planned | Via SACHET only |
| NCS (seismo.gov.in) | Earthquakes M3+ in and around India | Website listing and archive; no documented public API | India region | Minutes | Detailed data supplied to agencies on request/payment | NCS | Web free | None | No API terms found | Pending |
| CPCB / data.gov.in | Real-time AQI by station (hourly) | data.gov.in API (key) | ~600 cities | Hourly | Government Open Data Licence India (to confirm per resource) | CPCB, data.gov.in | Free | data.gov.in API key | Station-based; gaps | Verified access route; licence to confirm |
| INCOIS | Tsunami, high wave, ocean state | Website; CAP via SACHET | Coasts | As issued | Public alerts | INCOIS | Free | None | | Via SACHET |
| Open-Meteo | 16-day forecast, elevation | REST API | Global | Hourly | Data CC BY 4.0; **free API is non-commercial only**; commercial needs a subscription or self-hosting | "Weather data by Open-Meteo.com" | Paid plans | Key on paid plans | Free: <10k calls/day | Verified |
| OSRM public demo | Road routes | REST | Global (OSM) | OSM updates | Demo server, no SLA; self-host for production | OSM contributors | Free / self-host | None | Fair use | Verified |
| OpenStreetMap (HOT exports on HDX) | Hospitals, clinics, pharmacies, police, fire | GeoParquet download | India | Weekly-ish | ODbL | © OpenStreetMap contributors | Free | None | Completeness varies; no phone/hours for most | Verified |
| OpenFreeMap | Map tiles and styles | Tile URLs | Global | OSM updates | Free; OSM ODbL attribution | OpenFreeMap, OSM | Free | None | No SLA | Verified |
| GeoNames | PINs, post offices, elevations | Download | India | Irregular | CC BY 4.0 | GeoNames | Free | None | Coordinates approximate | Verified |
| Wikidata | Places, popularity, some hospitals | SPARQL | Global | Live | CC0 | Optional | Free | None | Uneven coverage | Verified |
| DataMeet boundaries | District outlines (Census 2011) | GitHub | India | Static | Check repo licence | DataMeet | Free | None | 2011 districts | Pending |
| Google Flood Forecasting API | Riverine flood forecasts | REST, API key | Global incl. India | Daily | Data CC BY 4.0, free | Google | Free | Key | Gauged/virtual gauges | Candidate; not integrated |
| Road closures (NHAI, state traffic police) | Closures, diversions | No public API found | — | — | — | — | — | — | Posts on social media and press releases only | Unavailable — adapter only |

Sources: api.imd.gov.in/public/api_reference.html; mausam.imd.gov.in/Forecast/marquee_data/API_doc.pdf;
city.imd.gov.in/citywx/api_request.php; internal.imd.gov.in/section/rti/rticases/20260112_rti_212.pdf;
open-meteo.com/en/terms; open-meteo.com/en/licence; data.gov.in/resource/real-time-air-quality-index-various-locations;
seismo.gov.in/technical_reports_earthquake_data; nidm.gov.in (CWC flood forecasting presentation);
pib.gov.in/PressReleasePage.aspx?PRID=1849954; developers.google.com/flood-forecasting.
