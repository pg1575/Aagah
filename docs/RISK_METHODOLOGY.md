# Risk methodology

Code: `api/aagah_api/risk.py` (engine), `journey.py` (road journeys), `planner._trip_risk` (whole trip).

## Framework

Risk = f(hazard, exposure, vulnerability, time). Aagah does not compute a probability. Each **finding** records:

| Part | Meaning | Example |
|---|---|---|
| Hazard | What could happen, and its source | Dense fog: forecast visibility of 80 m (Open-Meteo) |
| Exposure | Where and when the traveller meets it | Waypoint "Bhodwal Majri, Panipat" at 06:21 IST |
| Vulnerability | Who travels and how | Children or over-60s, motorcycle, hill road, after dark |
| Time | Whether the hazard is valid then | The warning's `effective`–`expires` overlaps the stretch's time window |

## Severity scale

Severity is ordinal: **info < low < moderate < high < severe**. It means "how much this should change your plans", not a probability.

| Level | Meaning for the traveller |
|---|---|
| info | Context. Includes official warnings that expire before you get there |
| low | Be aware |
| moderate | Prepare; consider changing timing |
| high | Change the plan or the timing unless you have good reason not to |
| severe | Only an official Extreme warning that is valid where and when you are there |

## Rules that never change

1. **The overall level is the worst finding.** Findings are never averaged. Twenty low findings and one severe finding give "severe", and the severe finding is listed first.
2. **Official severity is never changed.** Each warning keeps `official_severity` (CAP: Extreme, Severe, Moderate, Minor) exactly as issued. Aagah only maps it to trip relevance: Extreme → severe, Severe → high, Moderate → moderate, Minor → low, Unknown → moderate. If the warning is not valid during the traveller's window, the finding is info, and the text says so.
3. **"Nothing found" is never "safe".** Every journey includes the finding "Road status not checked". If the warning feed is stale, that is itself a moderate finding. A missing forecast is a low finding, and typical weather is used, labelled as such.
4. **AI never creates findings.** The AI planner can only choose planner settings and write summaries from them.

## Thresholds (Aagah's own unless marked)

| Signal | Moderate | High | Source |
|---|---|---|---|
| Visibility (hourly) | < 1,000 m (fog or mist) | < 200 m (dense; IMD: 50–199 m), < 50 m very dense | Open-Meteo model visibility; **low confidence** |
| Rain per hour | ≥ 4 mm | ≥ 10 mm (≥ 1 mm = low) | Open-Meteo |
| Thunderstorm (WMO code 95, 96, 99) | — | any | Open-Meteo |
| Snow per hour | > 0 on plains | > 0 on hill roads (≥ 1,000 m) | Open-Meteo |
| Ice: ≤ 0 °C with precipitation on a hill road | — | yes | Open-Meteo |
| Wind gusts | ≥ 60 km/h | ≥ 90 km/h | Open-Meteo |
| Heat | ≥ 42 °C | — | Open-Meteo |
| Arriving after sunset | low on plains; moderate on hill stretches (≥ 20 km above 1,000 m) | — | Open-Meteo sunrise and sunset |
| Driving time | > 9 h (moderate) | — | OSRM × 1.25, slower in hills |
| Beyond 16 days: heavy rain in ≥ 20% of years that week | moderate, low confidence | — | IMD 2000–2025 |
| Trip climatology | rain, heat, cold, altitude: moderate; hills: low; heavy rain in ≥ 20% of years: high | ≥ 60% of years with 40 °C: high | IMD gridded |

**Vulnerability adjustments**

- Children or over-60s raise darkness and long-drive findings by one step.
- A motorcycle raises low and moderate weather findings by one step.
- An adjustment never goes above "high". Only an official Extreme warning reaches "severe".

## Geography and time

- **Route sampling:** the route is sampled every 10 km, and heights come from Open-Meteo elevation. A stretch counts as hill road above 1,000 m.
- **Arrival times:** OSRM time × 1.25 per km, plus (1/25 − 1/55) h per km on hill stretches, plus a 20-minute break after each 2½ hours of driving.
- **Waypoints:** every ~75 km, named from the nearest PIN code's post office.
- **Forecast hours:** the hour of arrival and the hour after.
- **Warnings:** a warning matches a stretch when any 10 km sample point lies inside a SACHET polygon. It must also be valid at some time between (previous waypoint − 1 h) and (this waypoint + 1 h).
  - Re-sent warnings from the same issuer, for the same hazard and expiry, are collapsed to the latest at each place.
  - Warnings without polygons cannot be matched by place, and the operations page counts them.
- **PIN codes:** a PIN code is a postal area, not a weather station. Climatology is per 0.25° IMD grid cell (rain) or 1° (temperature), about 25 km and 100 km.

## Confidence

| Source kind | Confidence used | Why |
|---|---|---|
| Official warning | high | Issued by the authority (its own certainty is shown) |
| Forecast, days 1–7 | medium | Global models, not station-calibrated for India |
| Forecast visibility | low | Model visibility is poorly verified; treat as a pointer to official fog warnings |
| Forecast, days 8–16 | low | Shown as "trend" or "rough outlook" |
| Climatology | low for "this week", medium for the trip summary | Describes the past, not this year |

## Known limitations

- **Roads:** there is no road-closure, landslide-closure or traffic feed (BRO, NHAI and state police have no machine-readable feed).
- **Floods and coasts:** CWC river levels, INCOIS ocean warnings and earthquakes are only visible when they come through SACHET.
- **Visibility:** forecast visibility has not been validated against observations in India.
- **Timing and hospitals:** arrival times do not include traffic. The "nearest hospital" is the nearest OpenStreetMap point, not a verified emergency department.

## Validation approach (to do before launch)

1. **Back-test against warnings:** compare journey findings with IMD district warnings on past dates. Measure how often a high or severe finding coincided with an official warning, and how often official warnings were missed (target: zero missed when the polygon exists).
2. **Fog check:** compare Open-Meteo visibility with IMD airport METAR fog reports (DEL, IXC, LKO) for two winters.
3. **Driving-time check:** compare estimated and actual times on 20 recorded trips.
4. **Expert review:** have a meteorologist and a road-safety specialist review the thresholds; record decisions here.
