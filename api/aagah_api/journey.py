"""Journey risk: the whole road trip, not just the destination.

For each road route (OSRM, with alternatives) we:
  1. sample the line every ~10 km and look up height (Open-Meteo elevation),
  2. estimate when the traveller reaches each point from the departure time (OSRM time x 1.25 for Indian roads,
     slower on hill stretches, plus a 20-minute break after each 2.5 h of driving),
  3. pick waypoints about every 75 km and name them from the PIN directory,
  4. read the hourly forecast at each waypoint for the hours the traveller is there (Open-Meteo, up to 16 days;
     beyond that, the 26-year IMD record for the week, clearly labelled as typical, not a forecast),
  5. match official warnings (NDMA SACHET polygons) to the stretch of road AND to the time the traveller is on it,
  6. turn everything into findings (risk.py) and roll up by the worst finding, per route.

Nothing here says a road is open or safe: there is no official road-status feed connected, and every result says so.
"""
from __future__ import annotations

import datetime as dt
import math

from . import climate, geo, live, risk
from .risk import Finding

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
SAMPLE_KM = 10
WAYPOINT_KM = 75
INDIA_ROAD_FACTOR = 1.25       # OSRM's speeds suit good highways; Indian roads are slower
HILL_M = 1000                  # above this, roads are treated as hill roads
HILL_EXTRA_H_PER_KM = 1 / 25 - 1 / 55
BREAK_EVERY_H = 2.5
BREAK_H = 1 / 3
LONG_DRIVE_H = 9
ROAD_STATUS_NOTE = ('Road closures, traffic and road condition are not checked: no official road-status feed is '
                    'connected. Check state traffic police, NHAI (1033) or local authorities before you set out.')

# hourly thresholds (Aagah's, documented in docs/RISK_METHODOLOGY.md). IMD fog classes: dense 50-199 m, very dense <50 m.
VIS_VERY_DENSE, VIS_DENSE, VIS_FOG = 50, 200, 1000
RAIN_HIGH_MMH, RAIN_MOD_MMH, RAIN_LOW_MMH = 10, 4, 1
GUST_HIGH, GUST_MOD = 90, 60
HEAT_C = 42


def _cum_km(coords: list[list[float]]) -> list[float]:
    out, acc = [0.0], 0.0
    for a, b in zip(coords, coords[1:]):
        acc += geo.km(a[1], a[0], b[1], b[0])
        out.append(acc)
    return out


def _samples(coords: list[list[float]], cum: list[float]) -> list[tuple[float, float, float]]:
    """(lat, lon, km from start) about every SAMPLE_KM, always including both ends."""
    out, nxt = [], 0.0
    for c, k in zip(coords, cum):
        if k >= nxt:
            out.append((c[1], c[0], k))
            nxt = k + SAMPLE_KM
    if out[-1][2] < cum[-1]:
        out.append((coords[-1][1], coords[-1][0], cum[-1]))
    return out


def _timeline(samples, elev, osrm_h: float, total_km: float, depart: dt.datetime):
    """Clock time at each sample. Returns (times, hill flags, driving hours, total hours incl. breaks)."""
    base = osrm_h * INDIA_ROAD_FACTOR / max(total_km, 0.1)       # hours per km on this route
    times, hills = [depart], [bool(elev[0] is not None and elev[0] >= HILL_M)]
    drive = 0.0
    since_break = 0.0
    clock = depart
    for i in range(1, len(samples)):
        d_km = samples[i][2] - samples[i - 1][2]
        hill = elev[i] is not None and elev[i] >= HILL_M
        h = d_km * (base + (HILL_EXTRA_H_PER_KM if hill else 0))
        drive += h
        since_break += h
        clock = clock + dt.timedelta(hours=h)
        if since_break >= BREAK_EVERY_H and i < len(samples) - 1:
            clock += dt.timedelta(hours=BREAK_H)
            since_break = 0.0
        times.append(clock)
        hills.append(hill)
    return times, hills, drive, (clock - depart).total_seconds() / 3600


def _hour_rows(fc: dict, t: dt.datetime) -> list[int]:
    """Indexes of the forecast hours that cover t and the hour after (the traveller is around for a while)."""
    key = t.astimezone(IST).strftime('%Y-%m-%dT%H:00')
    try:
        i = fc['time'].index(key)
    except ValueError:
        return []
    return [j for j in (i, i + 1) if j < len(fc['time'])]


def _dark(fc: dict | None, t: dt.datetime) -> bool | None:
    if not fc:
        return None
    day = t.astimezone(IST).strftime('%Y-%m-%d')
    for rise, sset in zip(fc.get('sunrise', []), fc.get('sunset', [])):
        if rise.startswith(day):
            local = t.astimezone(IST).strftime('%Y-%m-%dT%H:%M')
            return local < rise or local > sset
    return None


def _num(v):
    return v if isinstance(v, (int, float)) and not (isinstance(v, float) and math.isnan(v)) else None


def weather_findings(fc: dict, rows: list[int], *, hill: bool, where: str, when: str, seg: int,
                     motorcycle: bool) -> tuple[list[Finding], dict]:
    """Findings from the hourly forecast at one waypoint; also a compact summary of the weather there."""
    col = lambda k: [_num(fc.get(k, [None] * (max(rows) + 1))[j]) for j in rows]  # noqa: E731
    vis = [v for v in col('visibility') if v is not None]
    rain = [v for v in col('precipitation') if v is not None]
    gust = [v for v in col('wind_gusts_10m') if v is not None]
    temp = [v for v in col('temperature_2m') if v is not None]
    snow = [v for v in col('snowfall') if v is not None]
    codes = [int(v) for v in col('weather_code') if v is not None]
    src = 'Open-Meteo hourly forecast (models: ECMWF, GFS and others)'
    out: list[Finding] = []

    def add(sev, title, detail, kind='weather', conf='medium', advice=None):
        if motorcycle and sev in ('low', 'moderate'):
            sev = risk.raise_level(sev)
        out.append(Finding(kind=kind, severity=sev, title=title, detail=detail, source=src, source_kind='forecast',
                           confidence=conf, where=where, when=when, segment=seg, advice=advice))

    if vis:
        v = min(vis)
        if v < VIS_DENSE:
            add('high', 'Very dense fog' if v < VIS_VERY_DENSE else 'Dense fog',
                f'Forecast visibility about {round(v, -1):.0f} m around {where}.', conf='low',
                advice='Avoid driving in dense fog; if you must, use low beams and fog lamps, slow down and keep '
                       'well back from the vehicle ahead. Do not stop on the carriageway.')
        elif v < VIS_FOG:
            add('moderate', 'Fog or mist', f'Forecast visibility about {round(v, -1):.0f} m around {where}.', conf='low',
                advice='Slow down and use low beams.')
    if rain:
        r = max(rain)
        if r >= RAIN_HIGH_MMH:
            add('high', 'Very heavy rain', f'About {r:.0f} mm in an hour forecast around {where}.',
                advice='Hill roads can close after landslides and low roads flood. Never drive through floodwater.')
        elif r >= RAIN_MOD_MMH:
            add('moderate', 'Heavy rain', f'About {r:.0f} mm in an hour forecast around {where}.',
                advice='Slow down; watch for waterlogging' + (' and falling rocks on hill roads.' if hill else '.'))
        elif r >= RAIN_LOW_MMH:
            add('low', 'Rain', f'About {r:.0f} mm in an hour forecast around {where}.')
    if any(c in (95, 96, 99) for c in codes):
        add('high', 'Thunderstorm', f'Thunderstorms forecast around {where}.',
            advice='Lightning: stay in the vehicle, away from trees and open ground; wait it out if you can.')
    if snow and max(snow) > 0:
        add('high' if hill else 'moderate', 'Snow', f'About {max(snow):.1f} cm of snow an hour forecast around {where}.',
            advice='Roads and passes can close; carry chains only if you know how to use them, and check road status.')
    if temp and rain and min(temp) <= 0 and max(rain) > 0 and hill:
        add('high', 'Ice on the road', f'Rain or sleet near 0 °C forecast around {where}; roads can ice over.')
    if gust:
        g = max(gust)
        if g >= GUST_HIGH:
            add('high', 'Very strong winds', f'Gusts of about {g:.0f} km/h forecast around {where}.')
        elif g >= GUST_MOD:
            add('moderate', 'Strong winds', f'Gusts of about {g:.0f} km/h forecast around {where}.')
    if temp and max(temp) >= HEAT_C:
        add('moderate', 'Extreme heat', f'About {max(temp):.0f} °C forecast around {where}.',
            advice='Carry water for everyone, avoid the hottest hours and never leave children in a parked car.')
    summary = {'temp_c': round(sum(temp) / len(temp), 1) if temp else None,
               'rain_mm_h': round(max(rain), 1) if rain else None,
               'visibility_m': round(min(vis)) if vis else None, 'gust_kmh': round(max(gust)) if gust else None,
               'code': codes[0] if codes else None, 'label': live.WMO.get(codes[0], 'Mixed') if codes else None,
               'source': src, 'fetched': fc.get('fetched'), 'kind': 'forecast'}
    return out, summary


async def analyse(origin: geo.Spot, dest: geo.Spot, depart: dt.datetime, *, children: int = 0, seniors: int = 0,
                  vehicle: str = 'car', alternatives: bool = True) -> dict | None:
    """Analyse each road route between origin and destination for a departure time (IST if naive)."""
    if depart.tzinfo is None:
        depart = depart.replace(tzinfo=IST)
    if not live.STORE.updated and live.settings.live_enabled:
        await live.STORE.refresh()
    found = await live.routes((origin.lat, origin.lon), (dest.lat, dest.lon), alternatives=alternatives)
    if not found:
        return None
    vulnerable = bool(children or seniors)
    motorcycle = vehicle == 'motorcycle'
    warn_fresh = live.STORE.freshness()
    analysed = []
    for idx, r in enumerate(found[:3]):
        analysed.append(await _analyse_route(r, idx, origin, dest, depart, vulnerable, motorcycle, warn_fresh))
    _label(analysed)
    rec = next(i for i, a in enumerate(analysed) if a['recommended'])
    return {'origin': origin.as_dict(), 'destination': dest.as_dict(), 'depart': depart.isoformat(),
            'vehicle': vehicle, 'routes': analysed, 'recommended': rec,
            'generated': dt.datetime.now(dt.timezone.utc).isoformat(),
            'road_status': {'checked': False, 'note': ROAD_STATUS_NOTE},
            'warnings_freshness': warn_fresh,
            'sources': ['OSRM (OpenStreetMap) routes', 'Open-Meteo hourly forecast and elevation',
                        'NDMA SACHET official warnings', 'IMD gridded data 2000-2025 (typical weather)',
                        'India Post PIN directory (place names)', 'OpenStreetMap help points']}


async def _analyse_route(r: dict, idx: int, origin, dest, depart, vulnerable: bool, motorcycle: bool,
                         warn_fresh: dict) -> dict:
    coords = r['coordinates']
    cum = _cum_km(coords)
    smp = _samples(coords, cum)
    elev = await live.elevations([(a, b) for a, b, _ in smp])
    times, hills, drive_h, total_h = _timeline(smp, elev, r['duration_h'], cum[-1] or r['distance_km'], depart)
    arrays = climate.arrays()
    from .planner import _cell_tree
    _, cells = _cell_tree().query([(a, b) for a, b, _ in smp])

    # waypoints: start, every ~WAYPOINT_KM, end
    wp_idx, nxt = [0], WAYPOINT_KM
    for i, (_, _, k) in enumerate(smp):
        if k >= nxt and i not in (0, len(smp) - 1):
            wp_idx.append(i)
            nxt = k + WAYPOINT_KM
    wp_idx.append(len(smp) - 1)
    fcs = await live.hourly([(smp[i][0], smp[i][1]) for i in wp_idx])

    findings: list[Finding] = []
    waypoints = []
    seen_alerts: dict[str, dict] = {}
    names_seen = set()
    for n, i in enumerate(wp_idx):
        lat, lon, k = smp[i]
        t = times[i]
        if n == 0:
            spot = origin
        elif n == len(wp_idx) - 1:
            spot = dest
        else:
            spot = geo.nearest_pin(lat, lon)
        name = spot.name if spot.name not in names_seen or n in (0, len(wp_idx) - 1) else f'{spot.name} ({spot.district})'
        names_seen.add(spot.name)
        where = f'{name}, {spot.district}'
        when = t.astimezone(IST).isoformat(timespec='minutes')
        seg_start = times[wp_idx[n - 1]] if n else t
        seg_hill_km = sum(SAMPLE_KM for j in range(wp_idx[n - 1] if n else 0, i + 1) if hills[j]) if n else 0
        fc = fcs[n]
        rows = _hour_rows(fc, t) if fc else []
        weather = None
        if rows:
            wf, weather = weather_findings(fc, rows, hill=hills[i], where=where, when=when, seg=n, motorcycle=motorcycle)
            findings += wf
        else:
            # beyond the forecast window (or forecast unavailable): typical weather for the week, never as a forecast
            c = cells[i]
            w = climate.week_index(t.astimezone(IST).date())
            rainy, heavy = int(arrays['rainy'][c][w]), int(arrays['heavy'][c][w])
            weather = {'kind': 'typical', 'rainy_pct': rainy, 'heavy_pct': heavy,
                       'source': 'IMD gridded data 2000-2025 (typical for the week, not a forecast)'}
            if heavy >= climate.HEAVY_WARN_PCT:
                findings.append(Finding(
                    kind='climate', severity='moderate', title='Heavy rain is common here this week',
                    detail=f'In {heavy}% of the last 26 years there was a day with 64.5 mm or more around {where} in this '
                           f'week.' + (' Hill roads can close after landslides.' if hills[i] else ''),
                    source='IMD gridded rainfall 2000-2025', source_kind='climatology', confidence='low', where=where,
                    when=when, segment=n))
        dark = _dark(fc, t)
        if dark and n:
            sev = 'moderate' if seg_hill_km >= 20 else 'low'
            if vulnerable or motorcycle:
                sev = risk.raise_level(sev)
            findings.append(Finding(
                kind='darkness', severity=sev, title='Driving after dark',
                detail=f'You would reach {where} at about {t.astimezone(IST):%I:%M %p}, after sunset'
                       + (', on hill roads.' if seg_hill_km >= 20 else '.'),
                source='Sunrise and sunset from Open-Meteo; arrival time estimated from OSRM', source_kind='route',
                confidence='medium', where=where, when=when, segment=n,
                advice='Leave earlier or stop for the night: unlit roads, animals and oncoming high beams make night '
                       'driving riskier, most of all in the hills.'))
        if n and seg_hill_km >= 20:
            findings.append(Finding(
                kind='terrain', severity='low', title='Hill road',
                detail=f'About {seg_hill_km} km of road above {HILL_M:,} m before {where}: slower, winding, and more '
                       f'exposed to landslides after heavy rain.', source='Open-Meteo elevation', source_kind='terrain',
                confidence='medium', where=where, segment=n))
        # official warnings on this stretch, matched to the time the traveller is on it
        lo = wp_idx[n - 1] if n else 0
        seg_hits: dict[str, live.Alert] = {}
        for j in range(lo, i + 1):
            for a in live.STORE.at(smp[j][0], smp[j][1]):
                seg_hits.setdefault(a.id, a)
        for a in live.collapse(list(seg_hits.values())):
            if a.id in seen_alerts:
                continue
            valid = a.overlaps(seg_start - dt.timedelta(hours=1), t + dt.timedelta(hours=1))
            seen_alerts[a.id] = a.public()
            findings.append(risk.official_warning_finding(a.public(), valid_when_there=valid, where=where, when=when,
                                                          segment=n))
        from . import facilities
        if facilities.available():
            help_pts = facilities.near(lat, lon, ['hospital'], limit=1, radius_km=40)
            fuel = facilities.near(lat, lon, ['fuel'], limit=1, radius_km=25)
        else:
            help_pts, fuel = geo.help_near(lat, lon, ['hospital'], limit=1, radius_km=40), []
        waypoints.append({'n': n, 'name': name, 'district': spot.district, 'state': spot.state, 'pin': spot.pin,
                          'lat': round(lat, 5), 'lon': round(lon, 5), 'km': round(k), 'eta': when,
                          'elevation': elev[i], 'hill': hills[i], 'weather': weather,
                          'hospital': help_pts[0] if help_pts else None, 'fuel': fuel[0] if fuel else None})

    if drive_h > LONG_DRIVE_H:
        findings.append(Finding(
            kind='duration', severity=risk.raise_level('moderate') if vulnerable else 'moderate', title='Long drive',
            detail=f'About {drive_h:.1f} hours of driving ({total_h:.1f} hours with breaks): too long for one day.',
            source='OSRM driving time x 1.25 for Indian roads, slower on hill roads', source_kind='route',
            confidence='medium', advice='Split it over two days with a night halt.'))
    findings.append(Finding(kind='data', severity='info', title='Road status not checked', detail=ROAD_STATUS_NOTE,
                            source='Aagah', source_kind='data', confidence='high'))
    if warn_fresh['stale']:
        findings.append(Finding(
            kind='data', severity='moderate', title='Official warnings may be out of date',
            detail='We could not read the NDMA SACHET warning feed recently, so warnings on this route may be missing.',
            source='Aagah source monitor', source_kind='data', confidence='high',
            advice='Check sachet.ndma.gov.in or the IMD Mausam app before you go.'))
    if any(f is None for f in fcs):
        findings.append(Finding(kind='data', severity='low', title='Live forecast unavailable for part of the route',
                                detail='Where the forecast could not be loaded, typical weather from the record is '
                                       'shown instead.', source='Aagah source monitor', source_kind='data'))
    if any(e is None for e in elev):
        findings.append(Finding(kind='data', severity='low', title='Heights unavailable for part of the route',
                                detail='Hill stretches may be missed where heights could not be loaded.',
                                source='Aagah source monitor', source_kind='data'))

    hill_km = sum(SAMPLE_KM for h in hills if h)
    summary = risk.summarise(findings)
    return {'index': idx, 'distance_km': r['distance_km'], 'osrm_hours': r['duration_h'],
            'drive_h': round(drive_h, 1), 'total_h': round(total_h, 1),
            'arrive': times[-1].astimezone(IST).isoformat(timespec='minutes'),
            'hill_km': hill_km, 'coordinates': coords, 'waypoints': waypoints, 'risk': summary,
            'alerts': list(seen_alerts.values()),
            'samples': [{'lat': a, 'lon': b, 'elevation': e, 'hill': h,
                         'rainy': int(arrays['rainy'][c][climate.week_index(t.astimezone(IST).date())]),
                         'heavy': int(arrays['heavy'][c][climate.week_index(t.astimezone(IST).date())])}
                        for (a, b, _), e, h, c, t in zip(smp, elev, hills, cells, times)]}


def _label(routes: list[dict]) -> None:
    """Fastest, lower-risk and alternative routes, with a plain reason. Recommend the fastest unless another route
    avoids a high or severe finding for at most 30% more time."""
    rank = lambda a: (risk.RANK[a['risk']['overall']], a['risk']['counts']['severe'], a['risk']['counts']['high'],  # noqa: E731
                      a['risk']['counts']['moderate'])
    fastest = min(routes, key=lambda a: a['total_h'])
    safest = min(routes, key=lambda a: (rank(a), a['total_h']))
    for a in routes:
        a['labels'] = []
        a['recommended'] = False
    fastest['labels'].append('fastest')
    if safest is not fastest and rank(safest) < rank(fastest):
        safest['labels'].append('lower_risk')
    for a in routes:
        if not a['labels']:
            a['labels'].append('alternative')
    pick = fastest
    if (safest is not fastest and risk.RANK[fastest['risk']['overall']] >= risk.RANK['high']
            and rank(safest) < rank(fastest) and safest['total_h'] <= fastest['total_h'] * 1.3):
        pick = safest
    pick['recommended'] = True
    for a in routes:
        lvl = a['risk']['overall']
        bits = [f"{a['distance_km']:,.0f} km, about {a['total_h']:.1f} h with breaks"]
        if 'fastest' in a['labels']:
            bits.append('the quickest route found')
        if 'lower_risk' in a['labels']:
            extra = a['total_h'] - fastest['total_h']
            bits.append(f"fewer serious hazards than the quickest route ({extra:+.1f} h)")
        top = [f for f in a['risk']['findings'] if f['kind'] != 'data'][:2]
        if top and risk.RANK[lvl] >= risk.RANK['moderate']:
            bits.append('watch for: ' + ', '.join(f['title'].lower() for f in top))
        elif not top:
            bits.append('no hazard found in the data we checked (road status not checked)')
        a['why'] = '; '.join(bits) + '.'
    if pick is not fastest:
        pick['why'] += (' Recommended: the quickest route has a high-level hazard that this one avoids for at most 30% '
                        'more time.')
