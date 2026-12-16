"""Climate signals from 26 years of IMD gridded data (2000-2025), for any grid cell in India.

Per cell and week (52 weeks):
  rainy  share of days with 2.5 mm of rain or more (%)          0.25-degree grid
  heavy  share of years with a day of 64.5 mm or more (%)       0.25-degree grid
  hot    share of years with a day at 40 C or more (%)          1-degree grid
  cold   share of years with a night at 5 C or colder (%)       1-degree grid
This is what usually happens in a week, not a forecast.
"""
from __future__ import annotations

import datetime as dt
from functools import lru_cache

import numpy as np

from .config import settings

WEEK_LABELS = [(dt.date(2001, 1, 1) + dt.timedelta(days=7 * i)).strftime('%-d %b') for i in range(52)]
MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
WEEK_MONTH = [(dt.date(2001, 1, 1) + dt.timedelta(days=7 * i + 3)).month - 1 for i in range(52)]

RAINY_SHARE = 35.0
HEAVY_PCT = 10.0
HEAVY_WARN_PCT = 20.0
HOT_PCT = 25.0
COLD_PCT = 25.0
HIGH_ALTITUDE_M = 2500
HILLS_M = 1500


@lru_cache(maxsize=1)
def arrays() -> dict[str, np.ndarray]:
    with np.load(settings.climate_npz) as z:
        return {k: z[k] for k in z.files}


def week_index(d: dt.date) -> int:
    doy = d.timetuple().tm_yday
    if d.month > 2 and (d.year % 4 == 0 and (d.year % 100 != 0 or d.year % 400 == 0)):
        doy -= 1
    return min((doy - 1) // 7, 51)


def cell_weeks(cell: int) -> dict[str, list[int]]:
    a = arrays()
    return {k: a[k][cell].astype(int).tolist() for k in ('rainy', 'heavy', 'hot', 'cold')}


def months(cell: int) -> list[dict]:
    w = cell_weeks(cell)
    out = []
    for m in range(12):
        idx = [i for i in range(52) if WEEK_MONTH[i] == m]
        rain = float(np.mean([w['rainy'][i] for i in idx]))
        heavy = max(w['heavy'][i] for i in idx)
        hot = max(w['hot'][i] for i in idx)
        cold = max(w['cold'][i] for i in idx)
        score = max(0.0, min(100.0, 100 - 0.9 * rain - 0.6 * heavy - 0.7 * hot - 0.5 * cold))
        label = 'Pleasant'
        if heavy >= HEAVY_WARN_PCT:
            label = 'Heavy rain likely'
        else:
            for _, kind in sorted([(0.9 * rain, 'rain'), (0.7 * hot, 'hot'), (0.5 * cold, 'cold')], reverse=True):
                if kind == 'rain' and rain >= 25:
                    label = 'Rainy' if rain >= 45 else 'Showers'
                elif kind == 'hot' and hot >= HOT_PCT:
                    label = 'Very hot' if hot >= 50 else 'Hot'
                elif kind == 'cold' and cold >= COLD_PCT:
                    label = 'Cold nights' if cold >= 50 else 'Chilly nights'
                else:
                    continue
                break
        out.append({'month': MONTHS[m], 'rain': round(rain), 'heavy': heavy, 'hot': hot, 'cold': cold,
                    'score': round(score), 'label': label})
    return out


def best_months(cell: int) -> list[str]:
    ms = months(cell)
    good = [m['month'] for m in ms if m['score'] >= 70]
    if not good:
        good = [m['month'] for m in sorted(ms, key=lambda m: -m['score'])[:3]]
    return good


def month_comfort(cells: np.ndarray, month: int) -> np.ndarray:
    a = arrays()
    idx = [i for i in range(52) if WEEK_MONTH[i] == month]
    rain = a['rainy'][cells][:, idx].mean(axis=1)
    heavy = a['heavy'][cells][:, idx].max(axis=1)
    hot = a['hot'][cells][:, idx].max(axis=1)
    cold = a['cold'][cells][:, idx].max(axis=1)
    return np.clip(100 - 0.9 * rain - 0.6 * heavy - 0.7 * hot - 0.5 * cold, 0, 100)


def trip_signals(cell: int, start: dt.date, days: int, *, elevation: float | None = None,
                 max_altitude_m: int | None = None, adults: int = 2, children: int = 0, seniors: int = 0,
                 road_trip: bool = False) -> dict:
    """Flags and plain-language notes for a trip; feeds the kit, the itinerary and the risk summary."""
    w = cell_weeks(cell)
    weeks = sorted({week_index(start + dt.timedelta(days=k)) for k in range(days)})
    pick = {k: max(weeks, key=lambda i: w[k][i]) for k in w}
    val = {k: w[k][pick[k]] for k in w}
    top = max(x for x in (elevation, max_altitude_m) if x is not None) if (elevation or max_altitude_m) else None
    flags, notes = set(), []
    if val['rainy'] >= RAINY_SHARE or val['heavy'] >= HEAVY_PCT:
        flags.add('rain')
        notes.append({'kind': 'rain', 'text': f"Rain usually falls here on about {max(1, round(val['rainy'] / 10))} "
                                              f"days in 10 in the week of {WEEK_LABELS[pick['rainy']]}."})
    if val['heavy'] >= HEAVY_WARN_PCT:
        flags.add('heavy_rain')
        notes.append({'kind': 'heavy_rain', 'text': f"Heavy rain (64.5 mm or more in a day) hit this area in the week "
                                                    f"of {WEEK_LABELS[pick['heavy']]} in {val['heavy']}% of the last 26 "
                                                    f"years. Check IMD warnings before you set out."})
    high = top is not None and top >= HIGH_ALTITUDE_M
    if val['hot'] >= HOT_PCT and not high:
        flags.add('heat')
        notes.append({'kind': 'heat', 'text': f"This area reached 40 °C or more in the week of "
                                              f"{WEEK_LABELS[pick['hot']]} in {val['hot']}% of the last 26 years."})
    if val['cold'] >= COLD_PCT or high:
        flags.add('cold')
        if val['cold'] >= COLD_PCT:
            notes.append({'kind': 'cold', 'text': f"Nights fell to 5 °C or below in the week of "
                                                  f"{WEEK_LABELS[pick['cold']]} in {val['cold']}% of the last 26 years."})
    if high:
        flags.add('altitude')
        notes.append({'kind': 'altitude', 'text': f"You will be at about {round(top, -1):,.0f} m, where sun, cold and "
                                                  f"thin air need planning. Plan rest days to acclimatise."})
    elif top is not None and top >= HILLS_M:
        flags.add('hills')
        notes.append({'kind': 'hills', 'text': f"This is hill country, about {round(top, -1):,.0f} m up. Roads can be "
                                               f"slow, and landslides are more likely after heavy rain."})
    if road_trip:
        flags.add('road')
    if children:
        flags.add('children')
    if seniors:
        flags.add('seniors')
    level = 'high' if {'heavy_rain'} & flags or val['hot'] >= 60 else (
        'medium' if flags & {'rain', 'heat', 'altitude', 'cold'} else 'low')
    return {'weeks': weeks, 'values': val, 'week_labels': {k: WEEK_LABELS[v] for k, v in pick.items()},
            'flags': sorted(flags), 'notes': notes, 'level': level, 'elevation': elevation,
            'top_altitude': top, 'people': adults + children + seniors, 'adults': adults, 'children': children,
            'seniors': seniors, 'days': days, 'start': start.isoformat()}
