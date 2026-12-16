"""Public endpoints: search, destinations, places, live forecast and warnings, routes, planning, emergency numbers."""
from __future__ import annotations

import datetime as dt

import numpy as np
from fastapi import APIRouter, HTTPException, Query

from . import alertlog, climate, geo, live, planner, sources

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
    return {'ok': True, 'warnings_cached': len(live.STORE.alerts), 'warnings_updated': live.STORE.updated}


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
                 shapes: bool = False, limit: int = Query(60, ge=1, le=300)):
    if not live.STORE.updated:
        await live.STORE.refresh()
    items = live.STORE.at(lat, lon) if lat is not None and lon is not None else live.STORE.active()
    return {'alerts': [a.public(with_shape=shapes) for a in items[:limit]], 'updated': live.STORE.updated,
            'source': 'NDMA SACHET (Common Alerting Protocol)'}


@router.get('/alerts/history')
def alerts_history(status: str | None = Query(None, pattern='^(all|active|updated|cancelled|expired|exercise)$'),
                   severity: list[str] | None = Query(None), event: str | None = None, sender: str | None = None,
                   q: str | None = Query(None, max_length=80), days: int = Query(7, ge=1, le=90),
                   lat: float | None = Query(None, ge=6, le=38), lon: float | None = Query(None, ge=66, le=100),
                   limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)):
    """Every warning seen in the last N days, with its lifecycle status, filters and counts."""
    out = alertlog.search(status=status, severity=severity, event=event, sender=sender, q=q, days=days,
                          lat=lat, lon=lon, limit=limit, offset=offset)
    out['updated'] = live.STORE.updated
    out['source'] = 'NDMA SACHET (Common Alerting Protocol)'
    return out


@router.get('/alerts/{ident}')
def alert_detail(ident: str):
    a = alertlog.get(ident[:40])
    if a is None:
        live_a = live.STORE.alerts.get(ident)
        if live_a is None:
            raise HTTPException(404, 'We have no record of that warning.')
        a = {**live_a.public(), 'status': 'active', 'chain': []}
    held = live.STORE.alerts.get(ident)
    a['polygons'] = held.public(with_shape=True)['polygons'] if held else []
    a['source'] = 'NDMA SACHET (Common Alerting Protocol)'
    a['source_url'] = f'https://sachet.ndma.gov.in/cap_public_website/FetchXMLFile?identifier={ident}' if ident.isdigit() else None
    return a


@router.get('/sources')
def data_sources():
    """Which outside sources Aagah uses and whether they have been answering since the server started."""
    return {'sources': sources.snapshot(), 'warnings_updated': live.STORE.updated or None}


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
