# Risk methodology (journey check and planner)

Aagah does not compute a probability of harm. It lists specific, sourced findings and groups them into
levels. Thresholds are planning aids chosen to match common Indian weather practice; they are not IMD
definitions unless stated.

## Levels
- **High risk:** a hazard that commonly stops or endangers road travel.
- **Take care:** a hazard that slows travel or needs preparation.
- **Minor:** context worth knowing.
- **Nothing found:** none of the checks below found anything. This never means "safe": road conditions,
  closures and traffic are not verified.

A stretch takes the level of its worst finding. A route takes the level of its worst stretch. Nothing is
averaged, so one high-risk stretch is never hidden by a quiet route.

## Inputs and rules (journey check, `api/aagah_api/journey.py`)

| Check | Source | Applies to | Take care | High risk |
| --- | --- | --- | --- | --- |
| Rain | Open-Meteo hourly forecast | 3 hours around arrival | ≥ 5 mm | ≥ 15 mm |
| Fog | Open-Meteo visibility | arrival hour | < 1 km | < 200 m |
| Wind gusts | Open-Meteo | arrival hour | ≥ 45 km/h | ≥ 60 km/h |
| Thunderstorm | Open-Meteo weather code 95/96/99 | arrival hour | 95 | 96, 99 (hail) |
| Snow | Open-Meteo snowfall | arrival hour | > 0 cm | ≥ 2 cm |
| Heat | Open-Meteo temperature | arrival hour | ≥ 42 °C | — |
| Ice | temperature ≤ 0 °C on a hill stretch | arrival hour | yes | — |
| Official warning | NDMA SACHET CAP polygon covering a point on the stretch | in force now | Moderate | Severe, Extreme (Minor → Minor) |
| Climate | IMD gridded rain 2000–2025: share of years with a ≥ 64.5 mm day that week | arrival week | ≥ 35 % | — (≥ 20 % = Minor) |
| Hills after dark | GeoNames elevation ≥ 1,000 m and arrival 19:00–06:00 | arrival | yes | — |
| Altitude | elevation ≥ 2,500 m | stretch | yes | — |
| Long drive | more than 9 h of driving by this stretch | stretch | yes | — |

- **Official severity is never changed.** Aagah maps it to a level for sorting, and always shows the
  original severity and issuing agency next to it.
- **Arrival time:** the router's driving time × 1.25 (car speeds in OSRM are optimistic on Indian roads),
  spread along the route by distance. Departure time is the traveller's.
- **Forecast range:** Open-Meteo gives 16 days. Beyond that, or when the forecast service fails, the stretch
  says so and shows only warnings and climate.
- **Climate is not a forecast:** climate findings are labelled with their source and "climate, not a forecast".

## Route options
The router may offer up to three routes. "Fastest" has the shortest driving time. "Fewer hazards found"
goes to the route with the lowest worst level, then fewest high and medium stretches, when it is not the
fastest; the reason and the extra driving time are shown.

## Official warnings: lifecycle

Each SACHET message is stored as issued (`alert_records`). Its official severity, urgency, certainty, text,
area and times are never edited. Status is worked out when asked:

| Status | Rule |
| --- | --- |
| Drill or test | CAP `status` is not `Actual`. Never shown as a real warning, never used in risk. |
| Withdrawn | the message is a `Cancel`, or a later `Cancel` lists its CAP identifier in `references` |
| Replaced | a later `Update` lists its CAP identifier in `references`; the newer message is what counts |
| Expired | its own `expires` time has passed |
| In force | none of the above |

Only warnings in force feed the planner, journey check, trip pages and push. Aagah's colour group (Extreme and
Severe → high, Moderate → medium, Minor → low) sits beside the official word and never replaces it. On 16 Dec
2026 the live feed held a Himachal avalanche warning issued at 14:34 and updated at 16:34, 16:39 and 16:48;
before this change all four showed as separate warnings, now only the 16:48 message is in force.

## Traveller reports

Reports from travellers (road blocked, landslide, flooding, snow, fog, accident) are shown next to the route
and on place pages only after a moderator approves them, and only until they expire (fog and accidents 6 h,
road blocks and flooding 12 h, landslides and snow 24 h). They are labelled as not official and are never
counted in a stretch's level or a trip's risk: Aagah cannot verify them, and a false report must not make a
road look safe or unsafe.

## Known limits
- No live road closures, landslides on the road, or traffic (no official feed found).
- Warnings are those in force at the time of the check; new warnings can be issued later.
- Forecast skill falls with lead time; days 8–16 are an outlook.
- Elevations are interpolated from GeoNames points, not a full DEM.
- Help points come from OpenStreetMap; hours and services are not verified.

## Validation
Unit tests in `api/tests/test_journey.py` cover the thresholds, the worst-stretch rule, official severity
pass-through, bad input and routing failure. A live check of New Delhi → Manali on 16 Dec 2026 found the
dense-fog forecast near Sonipat at 07:00 together with Haryana SDMA's official fog warning.
