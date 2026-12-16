"""Public endpoints: search, destinations, places, live forecast and warnings, routes, planning, emergency numbers."""
from __future__ import annotations

import datetime as dt

import numpy as np
from fastapi import APIRouter, HTTPException, Query

from pydantic import BaseModel, Field

from . import climate, geo, journey, live, planner

router = APIRouter(prefix='/api')

EMERGENCY = [
    {'number': '112', 'label': 'All emergencies (police, fire, ambulance)', 'primary': True},
    {'number': '108', 'label': 'Ambulance (most states)'},
    {'number': '100', 'label': 'Police'},
    {'number': '101', 'label': 'Fire'},
    {'number': '1091', 'label': 'Women helpline'},
    {'number': '1098', 'label': 'Childline'},
    {'number': '1077', 'label': 'District disaster control room'},
    {'number': '1363', 'label': 'Tourist helpline (Ministry of Tourism, 24x7, many languages)'},
]


@router.get('/health')
def health():
    return {'ok': True, 'warnings_cached': len(live.STORE.alerts), 'warnings_updated': live.STORE.updated,
            'sources': {k: h.status for k, h in live.SOURCES.items()}}


@router.get('/sources')
def sources():
    """Health of each outside source, so the app can say when data may be out of date."""
    return {'sources': [h.public() for h in live.SOURCES.values()]}


@router.get('/search')
def search(q: str = Query(min_length=1, max_length=80), limit: int = Query(10, ge=1, le=25)):
    return {'results': geo.search(q, limit)}


@router.get('/states')
def states():
    return {'states': geo.states()}


def _destination_payload(spot: geo.Spot) -> dict:
    return {
        'spot': spot.as_dict(),
        'offices': geo.offices(spot.pin),
        'climate': climate.cell_weeks(spot.cell),
        'week_labels': climate.WEEK_LABELS,
        'months': climate.months(spot.cell),
        'best_months': climate.best_months(spot.cell),
        'places': geo.places_near(spot.lat, spot.lon, radius_km=60, limit=18, exclude=spot.place_id),
        'help': geo.help_mix(spot.lat, spot.lon),
    }


@router.get('/destination/{pin}')
def destination(pin: str, name: str | None = None):
    spot = planner.resolve(f'{pin}|{name}' if name else pin)
    if spot is None:
        raise HTTPException(404, 'We could not find that PIN code.')
    return _destination_payload(spot)


@router.get('/place/{qid}')
def place(qid: str):
    p = geo.place(qid)
    if p is None:
        raise HTTPException(404, 'We could not find that place.')
    out = _destination_payload(geo.spot_for_place(p))
    out['place'] = p
    return out


@router.get('/resolve')
def resolve(ref: str):
    spot = planner.resolve(ref)
    if spot is None:
        raise HTTPException(404, 'Not found')
    return {'spot': spot.as_dict()}


@router.get('/places')
def places(month: int | None = Query(None, ge=1, le=12), state: str | None = None, kind: str | None = None,
           limit: int = Query(24, ge=1, le=100), offset: int = Query(0, ge=0)):
    rows = geo.places_ranked(state=state, kind=kind, limit=600)
    if month and rows:
        comfort = climate.month_comfort(np.array([r['cell'] for r in rows]), month - 1)
        for r, c in zip(rows, comfort):
            r['comfort'] = round(float(c))
            r['rank'] = r['score'] + float(c) * 0.35
        rows = [r for r in rows if r['comfort'] >= 45]
        rows.sort(key=lambda r: -r['rank'])
    for r in rows:
        r['best_months'] = climate.best_months(r['cell'])
    return {'places': rows[offset: offset + limit], 'total': len(rows)}


@router.get('/forecast')
async def forecast(lat: float = Query(ge=6, le=38), lon: float = Query(ge=66, le=100)):
    fc = await live.forecast(lat, lon)
    if fc is None:
        raise HTTPException(503, 'The live forecast is not available right now.')
    return fc


@router.get('/alerts')
async def alerts(lat: float | None = Query(None, ge=6, le=38), lon: float | None = Query(None, ge=66, le=100),
                 shapes: bool = False, limit: int = Query(60, ge=1, le=300),
                 status: str = Query('active', pattern='^(active|cancelled)$')):
    """Official warnings. `stale` true means the feed could not be read recently: an empty list then does NOT mean
    that no warning is in force."""
    if not live.STORE.updated:
        await live.STORE.refresh()
    if status == 'cancelled':
        items = sorted(live.STORE.cancelled.values(), key=lambda a: a.cancelled or '', reverse=True)
    elif lat is not None and lon is not None:
        items = live.STORE.at(lat, lon)
    else:
        items = live.STORE.active()
    return {'alerts': [a.public(with_shape=shapes) for a in items[:limit]], 'total': len(items),
            **live.STORE.freshness(), 'source': 'NDMA SACHET (Common Alerting Protocol)'}


@router.get('/route')
async def route(origin: str, destination: str, start: dt.date | None = None, days: int = 1):
    a, b = planner.resolve(origin), planner.resolve(destination)
    if not a or not b:
        raise HTTPException(404, 'Choose both places from the search list.')
    start = start or dt.date.today()
    weeks = sorted({climate.week_index(start + dt.timedelta(days=k)) for k in range(max(1, days))})
    r = await planner.route_with_hazards(a, b, weeks)
    if r is None:
        raise HTTPException(503, 'Road routing is not available right now.')
    return {'origin': a.as_dict(), 'destination': b.as_dict(), **r}


@router.get('/boundary')
def boundary(lat: float, lon: float):
    b = geo.boundary(lat, lon)
    if b is None:
        raise HTTPException(404, 'No boundary here')
    return b


@router.get('/help-near')
def help_near(lat: float, lon: float, kinds: str | None = None, limit: int = Query(12, ge=1, le=40), mix: bool = False):
    if mix:
        found = geo.help_mix(lat, lon, radius_km=120)
    else:
        found = geo.help_near(lat, lon, kinds.split(',') if kinds else None, limit=limit, radius_km=120)
    return {'help': found, 'source': 'OpenStreetMap contributors (ODbL), Wikidata, GeoNames',
            'spot': geo.nearest_pin(lat, lon).as_dict()}


@router.get('/emergency')
def emergency():
    return {'numbers': EMERGENCY}


@router.post('/plan')
async def plan(req: planner.PlanIn):
    if req.start < dt.date.today() - dt.timedelta(days=1):
        raise HTTPException(400, 'Pick a start date from today onwards.')
    try:
        return await planner.make_plan(req)
    except ValueError as e:
        raise HTTPException(400, str(e))


class JourneyIn(BaseModel):
    origin: str
    destination: str
    depart: dt.datetime                      # local time in India if no offset is given
    vehicle: str = Field(default='car', pattern='^(car|motorcycle)$')
    children: int = Field(default=0, ge=0, le=20)
    seniors: int = Field(default=0, ge=0, le=20)
    alternatives: bool = True


@router.post('/journey')
async def journey_risk(body: JourneyIn):
    """Risk along each road route at the times the traveller would be there."""
    a, b = planner.resolve(body.origin), planner.resolve(body.destination)
    if not a or not b:
        raise HTTPException(404, 'Choose both places from the search list.')
    if geo.km(a.lat, a.lon, b.lat, b.lon) < 5:
        raise HTTPException(400, 'Those places are too close together for a road journey.')
    depart = body.depart if body.depart.tzinfo else body.depart.replace(tzinfo=journey.IST)
    now = dt.datetime.now(journey.IST)
    if depart < now - dt.timedelta(hours=2) or depart > now + dt.timedelta(days=60):
        raise HTTPException(400, 'Pick a departure time from now to 60 days ahead.')
    r = await journey.analyse(a, b, depart, children=body.children, seniors=body.seniors, vehicle=body.vehicle,
                              alternatives=body.alternatives)
    if r is None:
        raise HTTPException(503, 'Road routing is not available right now, so the journey cannot be checked.')
    return r
