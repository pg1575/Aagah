# Competitor research

Research date: 2026-12-16. Method: web search only. Direct page fetching (WebFetch) was blocked by the session's network allowlist, so no page below was opened live.

**Evidence labels**
- **[P]** Primary. Taken from a search-index excerpt of the owner's own page: the official site, a government PIB/ministry release, or the developer's own app-store listing. The URL is given.
- **[S]** Secondary. Taken from press, aggregators, Wikipedia, or blogs.
- **Not verified.** No source found. No claim is made.

Nothing below was tested hands-on in the apps themselves. "Verified workflows" means the workflow as the owner describes it.

---

## 0. Headline findings

1. **Name collision.** "Aagah" is already the name of a flood-forecast and early-warning app from **ClimMaTech**, an Indian climate-tech company in the same disaster-warning space. The same company also has an early-warning siren product called **"Rakshak"**. See section 4. Treat this as a trademark and brand risk before launch.
2. **Weather Enroute already ships the core "weather at arrival time along a route" idea**, with a 4-level journey-risk score, on Android. See section 3.
3. **Google Maps in India** now carries accident-prone-area voice alerts, proactive disruption alerts, user-reported fog and flood alerts, and CWC-backed flood forecasts. These overlap with Aagah's route-hazard layer. See section 5.

---

## 1. IMD "Mausam" app (Ministry of Earth Sciences / IMD)

| Item | Finding |
|---|---|
| What it does | Current weather, city forecasts, 3-hourly nowcasts for about 1,019 stations / 732 districts (2022 figure), radar products refreshed every 10 min, district warnings in colour codes. [S] https://ccafs.cgiar.org/node/85492, [P] IMD press release https://internal.imd.gov.in/press_release/20220824_pr_1790.pdf (search excerpt). City count differs between sources: 200 vs 450 [S]. |
| Platforms | Android and iOS. [P] https://apps.apple.com/in/app/mausam/id1522893967 |
| Launched | 2020, on IMD Foundation Day. [P] https://pib.gov.in/PressReleasePage.aspx?PRID=1641501 |
| Last-known update | Not verified. No 2025–26 changelog was found. IMD district nowcast pages still recommend MAUSAM, Meghdoot and UMANG [P] (https://mausam.imd.gov.in/imd_latest/contents/stationwise-nowcast-warning_mc.php?id=1). |
| Related IMD tools | IMD Highway Forecast pages, state-wise (Goa, Karnataka, TN, Kerala, Gujarat, Maharashtra) [P] https://mausam.imd.gov.in/imd_latest/contents/highway_forecast.php. IMD Geospatial "Route Forecast" (National Highway and route weather forecasting, focused on fog) [P] https://imdgeospatial.imd.gov.in. Multi-Hazard Early Warning DSS, in operation since 2023, for district-level impact-based warnings [P] https://pib.gov.in/PressReleasePage.aspx?PRID=2247523 |
| Strengths | Authoritative source. Official nowcasts and warnings. Free. Radar. |
| Gaps vs Aagah | Location- and city-centric, not journey-centric. No climatology-for-travel-date view. No trip planner, family sharing or SOS. Highway forecasts cover a few states only and are not tied to arrival time. |

## 2. NDMA SACHET (app + portal, built by C-DOT)

| Item | Finding |
|---|---|
| What it does | CAP-based, geo-targeted disaster alerts from IMD, CWC, INCOIS and state agencies. Alerts for the current location, or subscription to any state or district. Shows weather for those locations. [P] https://apps.apple.com/app/sachet/id6443882278. Web portal with a GIS alert map: https://sachet.ndma.gov.in [S] https://en.vikaspedia.in/social-welfare/disaster-management-1/national-disaster-alert-portal. Public RSS: `cap_public_website/rss/rss_india.xml` [S] (aggregator listing https://feeder.co/discover/9849e09d91/sachet-ndma-gov-in-cap_public_website-rss-rss_india-xml). |
| Platforms | Android, iOS, web, location-based SMS. Cell Broadcast is being implemented in addition to SMS [P] https://pib.gov.in/PressReleasePage.aspx?PRID=2140843; [S] GSMA report https://www.gsma.com/solutions-and-impact/connectivity-for-good/mobile-for-development/wp-content/uploads/2025/05/Indias-SACHET-Public-Warning-System.pdf |
| Languages | App UI in 12 languages [P, App Store]. SMS alerts in 19+ languages [P, PIB]. |
| Last-known update | Not verified (no changelog seen). |
| Strengths | The official national alert aggregator. CAP standard. Push and SMS reach. |
| Gaps vs Aagah | Alerts are area-based (state/district), not route- or arrival-time-based. No trip context, no climatology, no family check-ins. Reuse terms for third-party apps: **Not verified**. |

## 3. Weather Enroute (Android; developer "Prashanth J", India)

| Item | Finding |
|---|---|
| What it does | Road-trip planner. Calculates the route, estimates arrival time at each stop, and shows the forecast for that arrival time (temperature, rain, wind, snow, visibility, UV). A slider moves the start time by up to 23 h. A 4-level journey risk rating (Low / Moderate / High / Extremely High). [P, developer's store listing] https://play.google.com/store/apps/details?id=com.weatherenroute.app&hl=en_IN |
| Platforms | Android. iOS or web version: Not verified. |
| Data source | Not stated in the listing. Not verified. No IMD link found. |
| Last-known update | Listing age shown as about 457 days in a search excerpt. Latest version: Not verified. |
| Strengths | Directly does "weather at arrival time along a route" with a simple risk score. This is Aagah's main pitch. |
| Gaps vs Aagah (per listing) | No mention of official IMD/SACHET warnings, historical climatology for far-future trips, help points, family share or SOS. No independent reviews or press found. |

## 4. "Aagah" by ClimMaTech

| Item | Finding |
|---|---|
| What it is | ClimMaTech's mobile app for **flood forecasts, weather forecasts and early warnings**. [P, company site via search] https://www.climmatech.com/ ; company blog https://climmatech.com/resources/blog/early-warning-dissemination-sirens-sms-cap |
| Product family | Radar river stations (TARANG, Pravaah, Doordrishti), early-warning sirens (**Rakshak**, plus "Rakshak Control Centre"), and climate-intelligence platforms (PrithVisor, VisiFlow, Aagah), "running at live Himalayan sites" [S, job listing] https://freehire.me/jobs/business-development-associate-founders-office-intern-climmatech-smdfwa5a. Founder's LinkedIn calls Aagah a "Flood Intelligence & Early Warning App" [S] https://www.linkedin.com/in/thekunalmittal/. The company appears to be based in Mandi, Himachal Pradesh [S] https://climmatech.vercel.app/. |
| Platforms | React Native mobile app with push notifications [S, ex-intern portfolio; self-reported] https://portfolio-flax-psi-icr698e5y7.vercel.app/. **No app-store listing found. Public availability: Not verified.** |
| Last-known update | Not verified. |
| Strengths | Hydrology and sensor-backed flood warnings for specific Himalayan basins. B2G siren integration. |
| Gaps vs Aagah | Community and authority flood warning, not travel planning. |
| **Risk** | **Same product name in an adjacent category, plus a "Rakshak" product.** Do a trademark search (IP India, classes 9/42) and get legal advice before using "Aagah" commercially. Note: unrelated student prototype "AAGAAH" (SIH 2026, flood DSS) also exists: https://github.com/masterhiten285/AAGAAH |

## 5. Google Maps (India)

| Item | Finding |
|---|---|
| What it does | Nov 2025 India post: accident-prone-area alerts (visual and voice) using data from authorities, and proactive traffic-disruption alerts even when not navigating (initially Delhi, Mumbai, Bengaluru on Android). India had the most flood-related alerts on Maps globally that year. [P] https://blog.google/intl/en-in/products/explore-communicate/google-maps-in-india-keeping-you-informed-with-new-safety-disruption-alerts/. Fog and flood road alerts, including user reports (2024) [S] https://www.digit.in/news/apps/google-maps-will-now-send-alerts-for-fog-and-floods-gets-ai-features-to-save-your-time-too.html. Flood forecasting with CWC (Flood Hub) [P] https://blog.google/products/search/helping-keep-people-safe-ai-enabled-flood-forecasting/. Android Earthquake Alerts in India [P] https://blog.google/intl/en-in/products/platforms/introducing-android-earthquake-alerts-in-india/. Real-time location sharing (Maps). |
| Platforms | Android, iOS, web. |
| Strengths | Live traffic, huge reach, crowd reports, location sharing, alert surfaces built into navigation. |
| Gaps vs Aagah | No weather-at-arrival-time forecast along a route. No climatology for trips planned weeks ahead. No consolidated official-warning view along a route. No check-in or SOS workflow for families. Whether SACHET/IMD CAP warnings appear in Maps India: Not verified. |

## 6. MapmyIndia Mappls

| Item | Finding |
|---|---|
| What it does | Navigation with alerts for speed breakers, potholes, cameras and accident-prone spots. Road-safety app built with MoRTH and IIT Madras (2021) [S] https://business-standard.com/article/economy-policy/road-ministry-mapmyindia-collaborate-for-road-safety-technologies-121121700706_1.html. Live location sharing and SOS (v9.14.4 release notes) [S] https://apkmirror.com/apk/mapmyindia/mappls-mapmyindia-maps-safety/mappls-mapmyindia-maps-safety-9-14-4-release. Gujarat Police real-time traffic alerts partnership [S] https://www.constructionworld.in/amp/transport-infrastructure/highways-and-roads-infrastructure/gujarat-police-partners-with-mapmyindia-for-real-time-traffic-alerts/81952. Weather-related alerts appear only in a reseller listing [S], so Not verified. |
| "RakshaK" | **Not found** as a Mappls product. "Rakshak" is a ClimMaTech siren product (section 4). |
| Platforms | Android, iOS, web. Hardware trackers. |
| Last-known update | Version 9.15.x seen on APKMirror [S]. Date: Not verified. |
| Gaps vs Aagah | No climatology or arrival-time weather. Official-warning integration: Not verified. |

## 7. Meghdoot and Damini (IMD / IITM / ICAR)

| App | Finding |
|---|---|
| Damini (IITM) | Lightning location from IITM's Lightning Location Network. Strikes shown for the last 5/10/15 min. GPS-based nearby-lightning alert, refreshed about every 15 min. Safety precautions. Alert radius given as 20 or 40 km depending on the source. [P, App Store] https://apps.apple.com/app/id1502385645; [S] https://en.vikaspedia.in/social-welfare/disaster-management-1/damini-mobile-app; Dec 2025 press how-to [S] https://www.indiatvnews.com/technology/news/staying-safe-during-storms-how-to-use-damini-app-for-lightning-alerts-2025-12-18-1022254 |
| Meghdoot | Farmer agro-advisories (district and crop, Tue/Fri), observed weather, forecasts, past 7-day weather. [S] https://journalsofindia.com/mausam-meghdoot-and-damini-apps-of-imd/?print=pdf |
| Gaps vs Aagah | Single-purpose (lightning or agriculture). Not travel-oriented. No public lightning API found (**Not verified**). |

## 8. Family and personal safety apps

| App | Finding | Gaps vs Aagah |
|---|---|---|
| Life360 | Circles, location sharing. Free Crash Detection and SOS (silent alert with location to the Circle and contacts). Crash detection needs a sustained 25 mph / 40 km/h depending on region. Emergency dispatch is paid and only in supported countries. [P] https://www.life360.com/crash-detection. India pricing and availability: Not verified. | No weather, warnings or route-hazard context. Dispatch in India: Not verified. |
| Google Family Link | Parent sees a supervised child's device location, "family places" arrive/leave notifications, battery level, ring device. [P] https://support.google.com/families/answer/7103413 | Child-supervision only. No trips or hazards. |
| bSafe | Guardians, SOS alarm (primary guardian is called, others get SMS), live location, "Follow Me" with arrival notice, timer check-in that auto-alarms if missed, fake call, audio/video recording, PIN-protected disarm. Premium tier. [P] https://www.getbsafe.com/help, https://apps.apple.com/us/app/bsafe/id459709106 | No hazard context. India support: Not verified. |
| Himmat Plus (Delhi Police) | SOS with live location and audio/video to the Delhi Police control room. [P] https://apps.apple.com/us/app/himmat-plus/id1337677961 | Delhi only. |
| My Safetipin | Crowd and audit-based safety scores for places (red/amber/green). [S] https://www.techradar.com/news/best-women-safety-apps-in-india-for-android-and-ios | Urban walking safety, not travel weather. |
| "Raksha" | Several unrelated apps use the name. Features (one-tap SOS, voice trigger, fake call) come from secondary lists only. **Not verified.** | — |

Aagah's bSafe-like timer check-in with auto-escalation is an established pattern. Aagah's angle is tying check-ins to trip legs and hazard windows.

## 9. 112 India (MHA, ERSS)

| Item | Finding |
|---|---|
| What it does | Single emergency number 112 front end: panic/SOS, call, location sent to the state ERC and shown on a GIS map. **SHOUT** alerts registered volunteers nearby (women and children). "TrackMe". [P] https://www.mha.gov.in/nirbhayaerss-section ; [P] https://apps.apple.com/in/app/112-india/id1441951304 ; https://112.gov.in |
| Status | ERSS 2.0 is being implemented [P, MHA]. The App Store says it is functional in "most states". Some reviews report it not working [P listing reviews]. |
| Gaps vs Aagah | Emergency-only, no planning or forecasting. **Aagah should deep-link or dial 112, not replace it.** No public API for third-party SOS hand-off was found (Not verified). |

## 10. Other official apps worth tracking

- **FloodWatch India** (CWC): flood forecasts up to 7 days, 592 forecast stations, real-time data from 392 stations (v2.0, 2024). [P] https://apps.apple.com/app/id6478849444 ; [S] https://theprint.in/india/central-water-commission-expands-flood-monitoring-app-scope-for-enhanced-real-time-data/2223538
- **BhooKamp** (NCS): real-time earthquake info. Successor to India Quake (2017). [P] https://apps.apple.com/in/app/bhookamp/id1484185421
- **Rajmargyatra** (NHAI, Aug 2023): highway info, tolls, amenities, weather, geo-tagged complaints, 1033 emergency helpline, FASTag Annual Pass. 15+ languages. [P] https://nhai.gov.in/nhai/sites/default/files/2023-08/Press_Release_Rajmaarg_Yatra_App.pdf ; https://pib.gov.in/PressReleasePage.aspx?PRID=2100383
