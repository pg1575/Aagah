"""Rules-based trip planner: risk summary, day-by-day itinerary, road route with hazards, packing list, kit.

No AI model: every suggestion comes from our data and explicit rules, so it can be explained.
"""
from __future__ import annotations

import datetime as dt
import math
import re
from types import SimpleNamespace

from pydantic import BaseModel, Field

from . import climate, geo, journey, live, risk
from .kit.kit_rules import build_kit

KIND_LABEL = {'nature': 'Nature', 'heritage': 'Heritage', 'spiritual': 'Temples and shrines', 'museum': 'Museums',
              'garden': 'Gardens and parks', 'destination': 'Towns'}
INDOOR = {'museum', 'spiritual'}
NOT_A_STOP = {'Q8502', 'Q35666'}          # mountains and glaciers: seen from afar, not visited in a day
HIGH_STOP_M = 2500
SNOWBOUND_M = 3000
WINTER_MONTHS = {11, 12, 1, 2, 3, 4}
LONG_DRIVE_H = 9
PER_DAY = {'relaxed': 2, 'balanced': 3, 'packed': 4}


class PlanIn(BaseModel):
    destination: str                     # PIN code or Wikidata place id (Q...)
    origin: str | None = None            # PIN code, place id, or "lat,lon"
    start: dt.date
    days: int = Field(ge=1, le=30)
    adults: int = Field(default=2, ge=0, le=20)
    children: int = Field(default=0, ge=0, le=20)
    seniors: int = Field(default=0, ge=0, le=20)
    mode: str = Field(default='road', pattern='^(road|train|flight)$')
    interests: list[str] = Field(default_factory=lambda: ['nature', 'heritage', 'spiritual'])
    pace: str = Field(default='balanced', pattern='^(relaxed|balanced|packed)$')
    max_altitude_m: int | None = Field(default=None, ge=0, le=9000)
    vehicle: str = Field(default='car', pattern='^(car|motorcycle)$')
    depart_hour: int | None = Field(default=None, ge=0, le=23)     # local time; default 6 am


def resolve(ref: str) -> geo.Spot | None:
    ref = (ref or '').strip()
    if not ref:
        return None
    if ref.startswith('Q'):
        p = geo.place(ref)
        return geo.spot_for_place(p) if p else None
    if '|' in ref:                         # a town picked by name: "175131|Manali (Kullu)"
        code, name = ref.split('|', 1)
        s = geo.pin(code)
        if s:
            s.name = re.sub(r'\s*\(.*?\)\s*', ' ', name).strip() or s.name
        return s
    if ',' in ref:
        try:
            lat, lon = (float(x) for x in ref.split(',')[:2])
        except ValueError:
            return None
        return geo.nearest_pin(lat, lon)
    return geo.pin(ref)


def _road_km(a: dict, b: dict) -> float:
    return geo.km(a['lat'], a['lon'], b['lat'], b['lon']) * 1.4


def _drive_h(km: float, hills: bool) -> float:
    return km / (28 if hills else 42)


def _cluster_days(places: list[dict], base: geo.Spot, n_days: int, per_day: int) -> list[list[dict]]:
    """Greedy: each day starts from the best unvisited place and adds its nearest neighbours."""
    left = list(places)
    days = []
    for _ in range(n_days):
        if not left:
            days.append([])
            continue
        seed = max(left, key=lambda p: p['score'] - p['distance_km'] / 8)
        left.remove(seed)
        group = [seed]
        while len(group) < per_day and left:
            nxt = min(left, key=lambda p: _road_km(group[-1], p))
            if _road_km(group[-1], nxt) > 35:
                break
            left.remove(nxt)
            group.append(nxt)
        # visit in a loop from the base: nearest first
        group.sort(key=lambda p: geo.km(base.lat, base.lon, p['lat'], p['lon']))
        days.append(group)
    return days


def _packing(flags: set[str], mode: str) -> list[dict]:
    items = [('Documents', 'Photo ID for every adult (Aadhaar, passport or driving licence)'),
             ('Documents', 'Tickets and hotel bookings, saved offline'),
             ('Money', 'Some cash for places without UPI or signal'),
             ('Phone', 'Phone charger and cable'),
             ('Health', 'Your regular medicines for the whole trip, plus a few spare days'),
             ('Health', 'Basic first aid and ORS (see your kit)')]
    if 'rain' in flags:
        items += [('Rain', 'Rain jacket or poncho, and quick-dry clothes'), ('Rain', 'Waterproof bag for phone and documents'),
                  ('Rain', 'Shoes with good grip; an extra pair of socks')]
    if 'heat' in flags:
        items += [('Heat', 'Light cotton clothes and a cap or hat'), ('Heat', 'Refillable water bottle for each person')]
    if 'cold' in flags or 'altitude' in flags:
        items += [('Cold', 'Warm layers: thermals, fleece and a windproof jacket'), ('Cold', 'Woollen cap and gloves')]
    if 'altitude' in flags:
        items += [('Altitude', 'Sunglasses and SPF 50 sunscreen'), ('Altitude', 'Ask your doctor about altitude sickness')]
    if 'hills' in flags or 'altitude' in flags:
        items += [('Hills', 'Motion-sickness remedies your doctor recommends, for winding roads')]
    if mode == 'road':
        items += [('Road', 'Vehicle papers, spare tyre and jack'), ('Road', 'Offline maps of the route')]
    if 'children' in flags:
        items += [('Children', "Children's medicines your paediatrician recommends"), ('Children', 'Snacks and wet wipes')]
    return [{'group': g, 'text': t} for g, t in items]


async def route_with_hazards(origin: geo.Spot, dest: geo.Spot, weeks: list[int]) -> dict | None:
    r = await live.route((origin.lat, origin.lon), (dest.lat, dest.lon))
    if not r:
        return None
    coords = r['coordinates']
    # sample about every 10 km along the line
    step_km, acc, samples, prev = 10, 0.0, [coords[0]], coords[0]
    for c in coords[1:]:
        acc += geo.km(prev[1], prev[0], c[1], c[0])
        prev = c
        if acc >= step_km:
            samples.append(c)
            acc = 0
    samples.append(coords[-1])
    samples = samples[:: max(1, len(samples) // 100)][:100]
    elev = await live.elevations([(lat, lon) for lon, lat in samples])
    a = climate.arrays()
    tree = _cell_tree()
    _, cells = tree.query([(lat, lon) for lon, lat in samples])
    segs, hill_km, wet_km = [], 0.0, 0.0
    seg_km = r['distance_km'] / max(1, len(samples) - 1)
    alerts_hit = {}
    for (lon, lat), e, c in zip(samples, elev, cells):
        rainy = max(int(a['rainy'][c][w]) for w in weeks)
        heavy = max(int(a['heavy'][c][w]) for w in weeks)
        hill = e is not None and e >= 1000
        hill_km += seg_km if hill else 0
        wet_km += seg_km if heavy >= climate.HEAVY_WARN_PCT else 0
        segs.append({'lat': lat, 'lon': lon, 'elevation': e, 'rainy': rainy, 'heavy': heavy, 'hill': hill})
        for al in live.STORE.at(lat, lon):
            alerts_hit[al.id] = al.public()
    # OSRM's speeds suit good highways; Indian roads, and hill roads above all, are slower
    duration = r['duration_h'] * 1.25 + hill_km * (1 / 25 - 1 / 55)
    notes = []
    if duration > 8:
        notes.append('This is a long drive. Split it across two days, and avoid driving after dark.')
    if hill_km > 20:
        notes.append(f'About {round(hill_km, -1):.0f} km of this route runs through hills above 1,000 m. '
                     f'Allow extra time and drive in daylight.')
    if wet_km > 20 and hill_km > 20:
        notes.append('Heavy rain is common on parts of this route in your travel week; hill roads can close after '
                     'landslides. Check road status and warnings the evening before.')
    elif wet_km > 20:
        notes.append('Heavy rain is common on parts of this route in your travel week. Waterlogging can slow you down.')
    return {'distance_km': r['distance_km'], 'duration_h': round(duration, 1), 'osrm_hours': r['duration_h'],
            'coordinates': coords,
            'samples': segs, 'hill_km': round(hill_km), 'wet_km': round(wet_km), 'notes': notes,
            'alerts': list(alerts_hit.values()), 'source': 'OSRM (OpenStreetMap)'}


def _midpoint(route: dict) -> geo.Spot:
    coords = route['coordinates']
    total, acc = route['distance_km'], 0.0
    for a, b in zip(coords, coords[1:]):
        acc += geo.km(a[1], a[0], b[1], b[0])
        if acc >= total * 0.5:
            return geo.nearest_pin(b[1], b[0])
    return geo.nearest_pin(coords[len(coords) // 2][1], coords[len(coords) // 2][0])


_tree = None


def _cell_tree():
    global _tree
    if _tree is None:
        from scipy.spatial import cKDTree
        a = climate.arrays()
        _tree = cKDTree(list(zip(a['cell_lat'], a['cell_lon'])))
    return _tree


async def make_plan(req: PlanIn) -> dict:
    dest = resolve(req.destination)
    if dest is None:
        raise ValueError('We could not find that destination. Pick it from the search list.')
    origin = resolve(req.origin) if req.origin else None
    people = req.adults + req.children + req.seniors
    if people < 1:
        raise ValueError('Add at least one traveller.')
    sig = climate.trip_signals(dest.cell, req.start, req.days, elevation=dest.elevation,
                               max_altitude_m=req.max_altitude_m, adults=req.adults, children=req.children,
                               seniors=req.seniors, road_trip=req.mode == 'road')
    flags = set(sig['flags'])
    end = req.start + dt.timedelta(days=req.days - 1)

    # live: forecast if the trip starts within the forecast window, and warnings in force now
    fc = await live.forecast(dest.lat, dest.lon)
    trip_fc = []
    if fc:
        trip_fc = [d for d in fc['days'] if req.start.isoformat() <= d['date'] <= end.isoformat()]
    alerts_now = [a.public() for a in live.STORE.at(dest.lat, dest.lon)]

    route = None
    jr = None
    travel_h = 0.0
    if origin and req.mode == 'road' and geo.km(origin.lat, origin.lon, dest.lat, dest.lon) > 5:
        jr = await journey.analyse(origin, dest, _departure(req.start, req.depart_hour), children=req.children, seniors=req.seniors,
                                   vehicle=req.vehicle)
        if jr:
            route = _route_from_journey(jr)
            travel_h = route['duration_h']

    # places to see
    hills = bool(flags & {'hills', 'altitude'})
    radius = 70 if req.mode == 'road' else 45
    kinds = [k for k in req.interests if k in KIND_LABEL and k != 'destination'] or None
    nearby = geo.places_near(dest.lat, dest.lon, radius_km=radius, limit=80, kinds=kinds, exclude=dest.place_id)
    nearby = [p for p in nearby if p['cls'] not in NOT_A_STOP
              and not (p['kind'] == 'destination' and p['distance_km'] < 12)][:60]
    if dest.place_id:
        p = geo.place(dest.place_id)
        if p and p['kind'] != 'destination':
            p['distance_km'] = 0.0
            nearby.insert(0, p)
    # winter: high passes and lakes are usually snowbound and closed
    winter = bool({(req.start + dt.timedelta(days=k)).month for k in range(req.days)} & WINTER_MONTHS) \
        and sig['values']['cold'] >= 50
    snowbound = [p for p in nearby if (p.get('elevation') or 0) >= SNOWBOUND_M] if winter else []
    if snowbound:
        nearby = [p for p in nearby if p not in snowbound]
        names = ', '.join(p['name'] for p in snowbound[:3])
        sig['notes'].append({'kind': 'cold', 'text': f"High places above 3,000 m nearby ({names}) are usually snowbound "
                                                     f"at this time of year, so the plan leaves them out. Check with local "
                                                     f"authorities before you try to go."})
    per_day = PER_DAY[req.pace] - (1 if hills or req.seniors or req.children else 0)
    per_day = max(1, per_day)

    # day skeleton
    days = []
    first_free = 0
    long_arrival = travel_h > 6 or req.mode == 'flight'
    for k in range(req.days):
        date = req.start + dt.timedelta(days=k)
        days.append({'day': k + 1, 'date': date.isoformat(), 'title': '', 'stops': [], 'notes': [], 'kind': 'explore'})
    if origin and req.days >= 1:
        d0 = days[0]
        d0['kind'] = 'travel'
        d0['title'] = f'Travel to {dest.name}'
        if route and route['duration_h'] > LONG_DRIVE_H and req.days >= 3:
            mid = _midpoint(route)
            half = route['distance_km'] / 2
            d0['title'] = f"Drive to {mid.district}"
            d0['notes'].append(f"About {half:,.0f} km and {route['duration_h'] / 2:.1f} hours. Stay the night around "
                               f"{mid.name}: the whole drive is about {route['duration_h']:.0f} hours, too long for one day.")
            d1 = days[1]
            d1['kind'] = 'travel'
            d1['title'] = f'Continue to {dest.name}'
            d1['notes'].append(f"About {half:,.0f} km more. Leave after breakfast to reach before dark.")
            first_free = 2
        elif route:
            d0['notes'].append(f"About {route['distance_km']:,.0f} km by road, {route['duration_h']:.1f} hours of "
                               f"driving before stops. Start early.")
        if long_arrival and first_free < 1:
            first_free = 1
    sleeping_high = (dest.elevation or 0) >= climate.HIGH_ALTITUDE_M
    if sleeping_high and req.days > 2:
        idx = min(first_free, req.days - 1)
        days[idx]['kind'] = 'rest'
        days[idx]['title'] = 'Rest and acclimatise'
        days[idx]['notes'].append('Take it easy on your first day up high: short walks, plenty of water, no '
                                  'alcohol. Go higher only once everyone feels well.')
        first_free = idx + 1
    explore_idx = [i for i in range(req.days) if days[i]['kind'] == 'explore' and i >= first_free]
    if origin and req.days > 2:
        last = req.days - 1
        if last in explore_idx and long_arrival:
            explore_idx.remove(last)
            days[last]['kind'] = 'travel'
            days[last]['title'] = 'Head home'
    groups = _cluster_days(nearby, dest, len(explore_idx), per_day)

    # weather-aware ordering: put indoor-heavy groups on the riskiest days
    def day_risk(i: int) -> float:
        date = days[i]['date']
        f = next((d for d in trip_fc if d['date'] == date), None)
        if f and ({'heavy_rain', 'very_heavy_rain', 'thunder'} & set(f['flags'])):
            return 2.0
        w = climate.week_index(dt.date.fromisoformat(date))
        a = climate.cell_weeks(dest.cell)
        return a['heavy'][w] / 50 + a['rainy'][w] / 100
    indoor_share = [sum(p['kind'] in INDOOR for p in g) / max(1, len(g)) for g in groups]
    order_days = sorted(explore_idx, key=day_risk, reverse=True)
    order_groups = sorted(range(len(groups)), key=lambda g: indoor_share[g], reverse=True)
    for di, gi in zip(order_days, order_groups):
        g = groups[gi]
        stops = []
        for p in g:
            stops.append({'id': p['id'], 'name': p['name'], 'kind': p['kind'], 'kind_label': KIND_LABEL.get(p['kind']),
                          'description': p.get('description'), 'lat': p['lat'], 'lon': p['lon'],
                          'distance_km': p['distance_km'], 'heritage': p.get('heritage') or ''})
        days[di]['stops'] = stops
        far = max((s['distance_km'] for s in stops), default=0)
        drive = _drive_h(far * 2 * 1.4, hills) if far else 0
        if stops:
            days[di]['title'] = ' and '.join(s['name'] for s in stops[:2]) + (' and more' if len(stops) > 2 else '')
        else:
            days[di]['title'] = f'Free day in {dest.name}'
        if drive >= 1:
            days[di]['notes'].append(f'About {drive:.1f} hours on the road in total.')
        if day_risk(di) >= 2:
            days[di]['notes'].append('Heavy rain or storms are forecast. Keep this day flexible, stay off hill roads '
                                     'during heavy rain, and check warnings before you head out.')
        elif day_risk(di) >= 0.6:
            days[di]['notes'].append('Rain is common this week: carry rain gear and keep outdoor plans flexible.'
                                     + (' Indoor stops come first.' if any(p['kind'] in INDOOR for p in g) else ''))
        if 'heat' in flags:
            days[di]['notes'].append('See outdoor places before 11 am or after 4 pm; rest indoors in the afternoon heat.')
        if hills and drive >= 0.75:
            days[di]['notes'].append('Leave by 8 am and be back before dark: hill roads are slow and unlit.')
        high = [p for p in g if (p.get('elevation') or 0) >= HIGH_STOP_M]
        if high:
            top = max(high, key=lambda p: p['elevation'])
            days[di]['notes'].append(f"{top['name']} is at about {round(top['elevation'], -1):,.0f} m. Go up only once "
                                     f"everyone feels well, come back down the same day, and carry warm layers.")
    for d in days:
        if d['kind'] == 'travel' and d['day'] == req.days and not d['notes']:
            d['notes'].append('Leave early and keep a buffer for delays on the way back.'
                              + (' Plan a night on the way, as on the drive up.' if route and
                                 route['duration_h'] > LONG_DRIVE_H else ''))

    stop_elev = [(s_['name'], (geo.place(s_['id']) or {}).get('elevation') or 0) for d in days for s_ in d['stops']]
    top_stop = max(stop_elev, key=lambda x: x[1], default=None)
    if top_stop and top_stop[1] >= HIGH_STOP_M and 'altitude' not in flags:
        flags.add('altitude')
        sig['flags'] = sorted(flags)
        sig['notes'].append({'kind': 'altitude', 'text': f"Your plan goes up to about {round(top_stop[1], -1):,.0f} m "
                                                         f"on a day trip ({top_stop[0]}). Sun, cold and thin air are "
                                                         f"much stronger up there."})
    trip_risk = _trip_risk(sig, req, dest, end, fc, trip_fc, jr)
    sig['climate_level'] = sig['level']
    sig['level'] = trip_risk['trip_level']        # one level everywhere: the worst finding
    kit = build_kit(SimpleNamespace(people=people, days=req.days, flags=flags,
                                    notes=[n['text'] for n in sig['notes']], seniors=req.seniors,
                                    children=req.children))
    return {
        'version': 2,
        'request': req.model_dump(mode='json'),
        'destination': dest.as_dict(),
        'origin': origin.as_dict() if origin else None,
        'start': req.start.isoformat(), 'end': end.isoformat(),
        'signals': sig,
        'months': climate.months(dest.cell),
        'best_months': climate.best_months(dest.cell),
        'climate': climate.cell_weeks(dest.cell),
        'forecast': trip_fc, 'forecast_source': fc['source'] if fc else None,
        'alerts': alerts_now,
        'route': route,
        'journey': jr,
        'risk': trip_risk,
        'days': days,
        'packing': _packing(flags, req.mode),
        'kit': {'items': [{'key': i.key, 'name': i.name, 'why': i.why, 'group': i.group, 'quantity': i.quantity,
                           'caution': i.caution, 'default_on': i.default_on} for i in kit.items],
                'advice': kit.advice},
        'places_considered': len(nearby),
    }


def _departure(start: dt.date, hour: int | None = None) -> dt.datetime:
    """The first day's departure: 6 am local unless chosen; never in the past."""
    t = dt.datetime.combine(start, dt.time(hour if hour is not None else 6), tzinfo=journey.IST)
    now = dt.datetime.now(journey.IST)
    return max(t, (now + dt.timedelta(minutes=30)).replace(second=0, microsecond=0))


def _route_from_journey(jr: dict) -> dict:
    """The recommended route in the shape the rest of the app already uses."""
    r = jr['routes'][jr['recommended']]
    wet = sum(climate.HEAVY_WARN_PCT <= s['heavy'] for s in r['samples']) * journey.SAMPLE_KM
    notes = []
    if r['drive_h'] > 8:
        notes.append('This is a long drive. Split it across two days, and avoid driving after dark.')
    if r['hill_km'] > 20:
        notes.append(f"About {round(r['hill_km'], -1):.0f} km of this route runs through hills above 1,000 m. "
                     f"Allow extra time and drive in daylight.")
    if wet > 20 and r['hill_km'] > 20:
        notes.append('Heavy rain is common on parts of this route in your travel week; hill roads can close after '
                     'landslides. Check road status and warnings the evening before.')
    elif wet > 20:
        notes.append('Heavy rain is common on parts of this route in your travel week. Waterlogging can slow you down.')
    notes.append(journey.ROAD_STATUS_NOTE)
    return {'distance_km': r['distance_km'], 'duration_h': r['drive_h'], 'osrm_hours': r['osrm_hours'],
            'coordinates': r['coordinates'], 'samples': r['samples'], 'hill_km': r['hill_km'], 'wet_km': wet,
            'notes': notes, 'alerts': r['alerts'], 'source': 'OSRM (OpenStreetMap)'}


# matches climate.trip_signals: heavy rain in 1 year in 5 or more -> high; rain, heat, cold, altitude -> medium
CLIMATE_LEVEL = {'heavy_rain': 'high', 'rain': 'moderate', 'heat': 'moderate', 'cold': 'moderate',
                 'altitude': 'moderate', 'hills': 'low'}


def _trip_risk(sig: dict, req: PlanIn, dest: geo.Spot, end: dt.date, fc: dict | None, trip_fc: list, jr: dict | None):
    """All findings for the trip: typical weather, the forecast, official warnings at the destination during the
    trip, the road journey, and what could not be checked. Overall = the worst one."""
    out: list[risk.Finding] = []
    for n in sig['notes']:
        sev = CLIMATE_LEVEL.get(n['kind'], 'low')
        if n['kind'] == 'heat' and sig['values'].get('hot', 0) >= 60:
            sev = 'high'
        out.append(risk.Finding(kind='climate', severity=sev, title=n['kind'].replace('_', ' ').capitalize(),
                                detail=n['text'], source='IMD gridded data 2000-2025 (typical, not a forecast)',
                                source_kind='climatology', confidence='medium', where=dest.name))
    for d in trip_fc:
        f = set(d['flags'])
        if f & {'very_heavy_rain', 'thunder', 'snow'} or ('heavy_rain' in f):
            out.append(risk.Finding(kind='weather', severity='high' if f & {'very_heavy_rain', 'snow'} else 'moderate',
                                    title=d['label'], detail=f"{d['label']} forecast on {d['date']}: about "
                                                             f"{d['rain_mm']:.0f} mm of rain.",
                                    source=fc['source'] if fc else 'forecast', source_kind='forecast',
                                    confidence='medium' if d['date'] <= (req.start + dt.timedelta(days=6)).isoformat()
                                    else 'low', where=dest.name, when=d['date']))
    t0 = dt.datetime.combine(req.start, dt.time(0), tzinfo=journey.IST)
    t1 = dt.datetime.combine(end, dt.time(23, 59), tzinfo=journey.IST)
    for a in live.STORE.at(dest.lat, dest.lon):
        out.append(risk.official_warning_finding(a.public(), valid_when_there=a.overlaps(t0, t1), where=dest.name))
    if jr:
        seen = {f.alert_id for f in out if f.alert_id}
        for f in jr['routes'][jr['recommended']]['risk']['findings']:
            if f.get('alert_id') and f['alert_id'] in seen or f['kind'] == 'data':
                continue
            out.append(risk.Finding(**{k: v for k, v in f.items() if k in risk.Finding.__dataclass_fields__}))
        for f in jr['routes'][jr['recommended']]['risk']['limitations']:
            out.append(risk.Finding(**{k: v for k, v in f.items() if k in risk.Finding.__dataclass_fields__}))
    days_ahead = (req.start - dt.date.today()).days
    if days_ahead > 15:
        out.append(risk.Finding(kind='data', severity='info', title='Too early for a forecast',
                                detail='Your trip starts beyond the 16-day forecast, so this plan uses typical '
                                       'weather from 26 years of records. Refresh the trip in the last two weeks.',
                                source='Aagah', source_kind='data', confidence='high'))
    elif fc is None:
        out.append(risk.Finding(kind='data', severity='low', title='Live forecast unavailable',
                                detail='The forecast could not be loaded; the plan uses typical weather only.',
                                source='Aagah source monitor', source_kind='data'))
    fresh = live.STORE.freshness()
    if fresh['stale'] and not any(f.title == 'Official warnings may be out of date' for f in out):
        out.append(risk.Finding(kind='data', severity='moderate', title='Official warnings may be out of date',
                                detail='We could not read the NDMA SACHET warning feed recently, so some warnings may '
                                       'be missing.', source='Aagah source monitor', source_kind='data',
                                advice='Check sachet.ndma.gov.in or the IMD Mausam app before you go.'))
    return risk.summarise(out)


def summary(plan: dict) -> dict:
    d = plan['destination']
    return {'title': f"{d['name']}, {d['district']}", 'start': plan['start'], 'end': plan['end'],
            'level': plan['signals']['level'], 'flags': plan['signals']['flags']}
