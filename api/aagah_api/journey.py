"""Journey risk: the whole road trip, stretch by stretch, at the time you will be there.

For each route the router offers, the drive is cut into stretches of about an hour. For each stretch we work
out when you arrive, then look at:
  - the hourly forecast for that place and hour (Open-Meteo), when the hour is within the forecast range;
  - official warnings in force there now (NDMA SACHET polygons);
  - what that week is usually like there (26 years of IMD records), clearly labelled as climate;
  - height above sea level, and whether you would be driving in the hills after dark.
Every finding carries its source and the time it applies to. The trip's level is its worst stretch, never an
average, and no stretch is ever called safe: road conditions are not verified. See docs/RISK_METHODOLOGY.md.
"""
from __future__ import annotations

import datetime as dt
import logging
import math

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import climate, geo, live, planner
from .config import settings

router = APIRouter(prefix='/api')
log = logging.getLogger('aagah.journey')
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
LEVELS = ['info', 'low', 'medium', 'high']
STRETCH_H = 1.0                      # about an hour of driving per stretch
MAX_STRETCHES = 24
CAP_SEVERITY = {'Extreme': 'high', 'Severe': 'high', 'Moderate': 'medium', 'Minor': 'low'}
THUNDER = {95, 96, 99}
_route_cache = live._TTL(6 * 3600)
_hourly_cache = live._TTL(3600)


def _worse(a: str, b: str) -> str:
    return a if LEVELS.index(a) >= LEVELS.index(b) else b


async def routes(a: tuple[float, float], b: tuple[float, float]) -> list[dict]:
    """Up to three driving routes from OSRM (the fastest first). Empty when routing is unavailable."""
    key = (round(a[0], 3), round(a[1], 3), round(b[0], 3), round(b[1], 3))
    hit = _route_cache.get(key)
    if hit is not None:
        return hit
    if not settings.live_enabled:
        return []
    url = f'{settings.osrm_url}/route/v1/driving/{a[1]},{a[0]};{b[1]},{b[0]}'
    try:
        r = await live.http().get(url, params={'overview': 'full', 'geometries': 'geojson', 'alternatives': 'true'},
                                  timeout=25)
        r.raise_for_status()
        out = [{'distance_km': round(x['distance'] / 1000, 1), 'duration_h': x['duration'] / 3600,
                'coordinates': x['geometry']['coordinates']} for x in r.json()['routes'][:3]]
    except (httpx.HTTPError, KeyError, ValueError) as e:
        log.warning('routes failed: %s', e)
        return []
    _route_cache.put(key, out)
    return out


async def hourly(points: list[tuple[float, float]]) -> list[dict | None]:
    """Hourly forecast for many points in one Open-Meteo call: {iso hour: {...}} per point, or None."""
    out: list[dict | None] = [None] * len(points)
    todo = []
    for k, (lat, lon) in enumerate(points):
        hit = _hourly_cache.get((round(lat, 2), round(lon, 2)))
        if hit is not None:
            out[k] = hit
        else:
            todo.append(k)
    if not todo or not settings.live_enabled:
        return out
    params = {'latitude': ','.join(f'{points[k][0]:.2f}' for k in todo),
              'longitude': ','.join(f'{points[k][1]:.2f}' for k in todo),
              'timezone': 'Asia/Kolkata', 'forecast_days': 16,
              'hourly': 'temperature_2m,precipitation,precipitation_probability,weather_code,visibility,'
                        'wind_gusts_10m,snowfall'}
    try:
        r = await live.http().get(f'{settings.open_meteo_url}/v1/forecast', params=params, timeout=25)
        r.raise_for_status()
        data = r.json()
    except (httpx.HTTPError, ValueError) as e:
        log.warning('hourly forecast failed: %s', e)
        return out
    data = data if isinstance(data, list) else [data]
    issued = dt.datetime.now(IST).isoformat(timespec='minutes')
    for k, d in zip(todo, data):
        h = d.get('hourly') or {}
        times = h.get('time') or []
        table = {t: {v: (h.get(v) or [None] * len(times))[i] for v in
                     ('temperature_2m', 'precipitation', 'precipitation_probability', 'weather_code', 'visibility',
                      'wind_gusts_10m', 'snowfall')} for i, t in enumerate(times)}
        entry = {'hours': table, 'issued': issued}
        _hourly_cache.put((round(points[k][0], 2), round(points[k][1], 2)), entry)
        out[k] = entry
    return out


def _stretch_points(coords: list[list[float]], total_km: float, total_h: float) -> list[dict]:
    """Cut the line into stretches of about STRETCH_H hours; keep the points inside each stretch."""
    n = max(1, min(MAX_STRETCHES, math.ceil(total_h / STRETCH_H)))
    per_km = total_km / n
    stretches, cur, acc, done_km, prev = [], [coords[0]], 0.0, 0.0, coords[0]
    for c in coords[1:]:
        d = geo.km(prev[1], prev[0], c[1], c[0])
        acc += d
        prev = c
        cur.append(c)
        if acc >= per_km and len(stretches) < n - 1:
            stretches.append({'from_km': done_km, 'to_km': done_km + acc, 'points': cur})
            done_km += acc
            cur, acc = [c], 0.0
    stretches.append({'from_km': done_km, 'to_km': done_km + acc, 'points': cur})
    return stretches


def _forecast_findings(f: dict, hill: bool) -> list[dict]:
    out = []
    rain = f.get('rain3') or 0
    if rain >= 15:
        out.append(('high', 'rain', f'Very heavy rain forecast: about {rain:.0f} mm in the 3 hours around your arrival.'))
    elif rain >= 5:
        out.append(('medium', 'rain', f'Heavy rain forecast: about {rain:.0f} mm in the 3 hours around your arrival.'))
    vis = f.get('visibility')
    if vis is not None and vis < 200:
        out.append(('high', 'fog', f'Dense fog forecast: visibility about {vis:.0f} m.'))
    elif vis is not None and vis < 1000:
        out.append(('medium', 'fog', f'Fog forecast: visibility about {vis / 1000:.1f} km.'))
    gust = f.get('wind_gusts_10m')
    if gust is not None and gust >= 60:
        out.append(('high', 'wind', f'Strong gusts forecast: up to {gust:.0f} km/h.'))
    elif gust is not None and gust >= 45:
        out.append(('medium', 'wind', f'Gusty wind forecast: up to {gust:.0f} km/h.'))
    code = f.get('weather_code')
    if code in THUNDER:
        out.append(('high' if code in (96, 99) else 'medium', 'thunder',
                    'Thunderstorm with hail forecast.' if code in (96, 99) else 'Thunderstorm forecast.'))
    snow = f.get('snowfall') or 0
    if snow >= 2:
        out.append(('high', 'snow', f'Snow forecast: about {snow:.0f} cm in that hour. Roads may close.'))
    elif snow > 0:
        out.append(('medium', 'snow', 'Light snow forecast. Roads can be slippery.'))
    t = f.get('temperature_2m')
    if t is not None and t >= 42:
        out.append(('medium', 'heat', f'Very hot: about {t:.0f} °C. Carry water and avoid stopping in the sun.'))
    if t is not None and t <= 0 and hill:
        out.append(('medium', 'ice', f'Below freezing (about {t:.0f} °C) in the hills: watch for ice.'))
    return out


def _forecast_at(entry: dict | None, when: dt.datetime) -> dict | None:
    if not entry:
        return None
    hours = entry['hours']
    base = when.replace(minute=0, second=0, microsecond=0)
    key = base.strftime('%Y-%m-%dT%H:00')
    if key not in hours:
        return None
    f = dict(hours[key])
    rain3 = 0.0
    for k in (-1, 0, 1):
        h = hours.get((base + dt.timedelta(hours=k)).strftime('%Y-%m-%dT%H:00'))
        rain3 += (h or {}).get('precipitation') or 0
    f['rain3'] = rain3
    f['hour'] = key
    f['issued'] = entry['issued']
    return f


def _place(lat: float, lon: float) -> str:
    s = geo.nearest_pin(lat, lon)
    return f'{s.name}, {s.district}' if s else f'{lat:.2f}, {lon:.2f}'


async def analyse(coords: list[list[float]], distance_km: float, duration_h: float, depart: dt.datetime) -> dict:
    drive_h = duration_h * 1.25            # OSRM's car speeds are optimistic on Indian roads; same factor as the planner
    stretches = _stretch_points(coords, distance_km, drive_h)
    ends = [s['points'][-1] for s in stretches]
    samples = []
    for s in stretches:
        pts = s['points']
        s['samples'] = pts[:: max(1, len(pts) // 6)][:6] + [pts[-1]]
        samples += s['samples']
    elev = await live.elevations([(lat, lon) for lon, lat in samples])
    fc = await hourly([(lat, lon) for lon, lat in ends])
    tree = planner._cell_tree()
    arrays = climate.arrays()
    out, worst, k = [], 'info', 0
    for i, s in enumerate(stretches):
        e = [x for x in elev[k: k + len(s['samples'])] if x is not None]
        k += len(s['samples'])
        top = max(e) if e else None
        hill = top is not None and top >= 1000
        eta = depart + dt.timedelta(hours=drive_h * s['to_km'] / max(distance_km, 0.1))
        lon, lat = s['points'][-1]
        findings: list[dict] = []

        def add(level, kind, text, source, applies=None, official=None):
            findings.append({'level': level, 'kind': kind, 'text': text, 'source': source, 'applies': applies,
                             'official_severity': official})

        f = _forecast_at(fc[i], eta)
        if f:
            for level, kind, text in _forecast_findings(f, hill):
                add(level, kind, text, f"Open-Meteo forecast issued {f['issued'][11:16]} IST", f['hour'])
        seen = set()
        for lo, la in s['samples']:
            for a in live.STORE.at(la, lo):
                if a.id in seen:
                    continue
                seen.add(a.id)
                add(CAP_SEVERITY.get(a.severity, 'medium'), 'warning', a.headline or a.event or 'Official warning',
                    f'{a.sender or "Official"} via NDMA SACHET', a.expires, official=a.severity or None)
        _, cell = tree.query((lat, lon))
        week = climate.week_index(eta.date())
        heavy = int(arrays['heavy'][cell][week])
        if heavy >= climate.HEAVY_WARN_PCT:
            add('medium' if heavy >= 35 else 'low', 'climate',
                f'Heavy rain (64.5 mm in a day) happened this week in {heavy}% of years here.',
                'IMD records 2000–2025 (climate, not a forecast)')
        if hill and (eta.hour >= 19 or eta.hour < 6):
            add('medium', 'night', 'You would be driving in the hills after dark. Plan to stop before sunset.',
                'Aagah: route height and arrival time')
        if top is not None and top >= 2500:
            add('medium', 'altitude', f'This stretch climbs to about {top:,.0f} m. Go slowly and watch for altitude '
                                      'sickness.', 'GeoNames elevations')
        hours_so_far = drive_h * s['to_km'] / max(distance_km, 0.1)
        if hours_so_far > planner.LONG_DRIVE_H and (i == 0 or drive_h * s['from_km'] / max(distance_km, 0.1)
                                                    <= planner.LONG_DRIVE_H):
            add('medium', 'fatigue', f'By here you have driven about {hours_so_far:.0f} hours. Split the drive '
                                     'with a night on the way.', 'Aagah: route timing')
        level = 'info'
        for x in findings:
            level = _worse(level, x['level'])
        worst = _worse(worst, level)
        findings.sort(key=lambda x: -LEVELS.index(x['level']))
        out.append({'n': i + 1, 'from_km': round(s['from_km']), 'to_km': round(s['to_km']),
                    'arrive': eta.isoformat(timespec='minutes'), 'place': _place(lat, lon), 'lat': lat, 'lon': lon,
                    'top_m': round(top) if top is not None else None, 'level': level, 'findings': findings,
                    'forecast': ({k2: f.get(k2) for k2 in ('temperature_2m', 'rain3', 'precipitation_probability',
                                                            'visibility', 'wind_gusts_10m', 'weather_code', 'hour')}
                                 if f else None),
                    'forecast_note': None if f else ('Beyond the 16-day forecast, or the forecast is unavailable: '
                                                     'only climate and warnings are shown.'),
                    'line': [[round(x, 5), round(y, 5)] for x, y in s['points'][:: max(1, len(s['points']) // 40)]]
                            + [[round(lon, 5), round(lat, 5)]]})
    stops = _stops_along(coords)
    return {'distance_km': distance_km, 'drive_h': round(drive_h, 1), 'level': worst,
            'arrive': (depart + dt.timedelta(hours=drive_h)).isoformat(timespec='minutes'),
            'stretches': out, 'stops': stops,
            'counts': {lv: sum(1 for s in out if s['level'] == lv) for lv in LEVELS}}


def _stops_along(coords: list[list[float]], every_km: float = 40) -> list[dict]:
    """Nearest hospital and fuel station about every 40 km along the route (OpenStreetMap)."""
    out, acc, prev, seen = [], every_km, coords[0], set()
    for c in coords:
        acc += geo.km(prev[1], prev[0], c[1], c[0])
        prev = c
        if acc < every_km:
            continue
        acc = 0
        for kind in ('hospital', 'fuel'):
            for h in geo.help_near(c[1], c[0], [kind], limit=1, radius_km=8):
                key = (h['name'], round(h['lat'], 3))
                if key not in seen:
                    seen.add(key)
                    out.append({**h, 'route_km': None})
    return out[:60]


class JourneyIn(BaseModel):
    origin: str
    destination: str
    date: dt.date
    depart: str = Field(default='07:00', pattern=r'^\d{2}:\d{2}$')


@router.post('/journey')
async def journey(body: JourneyIn):
    a, b = planner.resolve(body.origin), planner.resolve(body.destination)
    if not a or not b:
        raise HTTPException(404, 'Choose both places from the search list.')
    if geo.km(a.lat, a.lon, b.lat, b.lon) < 5:
        raise HTTPException(400, 'Start and destination are the same place.')
    hh, mm = (int(x) for x in body.depart.split(':'))
    depart = dt.datetime.combine(body.date, dt.time(hh % 24, mm % 60), IST)
    if depart < dt.datetime.now(IST) - dt.timedelta(hours=1):
        raise HTTPException(400, 'Pick a departure time from now onwards.')
    found = await routes((a.lat, a.lon), (b.lat, b.lon))
    if not found:
        raise HTTPException(503, 'Road routing is not available right now, so the journey cannot be checked. '
                                 'Try again in a few minutes.')
    options = []
    for r in found:
        options.append({**(await analyse(r['coordinates'], r['distance_km'], r['duration_h'], depart)),
                        'coordinates': r['coordinates'][:: max(1, len(r['coordinates']) // 400)]})
    fastest = min(range(len(options)), key=lambda k: options[k]['drive_h'])
    score = lambda o: (LEVELS.index(o['level']), o['counts']['high'], o['counts']['medium'], o['drive_h'])
    safest = min(range(len(options)), key=lambda k: score(options[k]))
    for k, o in enumerate(options):
        tags, why = [], []
        if k == fastest:
            tags.append('Fastest')
            why.append(f"shortest driving time, about {o['drive_h']:.0f} h")
        if k == safest and len(options) > 1 and safest != fastest:
            tags.append('Fewer hazards found')
            f = options[fastest]
            why.append(f"{o['counts']['high'] + o['counts']['medium']} stretches with hazards against "
                       f"{f['counts']['high'] + f['counts']['medium']} on the fastest route, "
                       f"for about {o['drive_h'] - f['drive_h']:.1f} h more driving")
        o['label'] = ' · '.join(tags) or 'Alternative'
        o['why'] = '; '.join(why) or 'another way the router offers'
        # Traveller reports: shown beside the route, never counted in its level (they are not official).
        pts = [(pt[1], pt[0]) for st in o.get('stretches', []) for pt in st.get('line', [])]   # line is [lon, lat]
        try:
            from . import reports
            o['traveller_reports'] = reports.along(pts, 10) if pts else []
        except Exception:  # noqa: BLE001 - the check must work even if the reports table is unavailable
            o['traveller_reports'] = []
    return {'origin': a.as_dict(), 'destination': b.as_dict(), 'depart': depart.isoformat(timespec='minutes'),
            'options': options,
            'not_checked': ['Road closures, landslides on the road and traffic: no official live feed is connected, '
                            'so road conditions are not verified. Traveller reports, where shown, are not official.',
                            'Warnings are the ones in force now; new ones can be issued before you travel.'],
            'sources': ['OSRM (OpenStreetMap) routes', 'Open-Meteo hourly forecast (CC BY 4.0)',
                        'NDMA SACHET official warnings', 'IMD gridded data 2000–2025', 'GeoNames elevations',
                        'OpenStreetMap hospitals and fuel stations']}
