"""Hospitals, clinics, pharmacies, police, fire stations, fuel, toilets and EV charging near a point.

Stored data (facilities.sqlite, built by data/build/build_facilities.py) is OpenStreetMap: name, kind, address,
opening hours where mapped, public or private, speciality. It is community data and is labelled as unverified.

Phone numbers and current opening hours: OpenStreetMap rarely has them for India. When GOOGLE_MAPS_API_KEY is set,
/api/facility/live asks Google Places at the moment the traveller taps, and shows the answer credited to Google
Maps. Google's terms do not allow storing Places content, so nothing from Google is saved.
"""
from __future__ import annotations

import logging
import math
import sqlite3
import threading
import time
from difflib import SequenceMatcher
from functools import lru_cache

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request

from . import geo, live
from .auth import current_user
from .config import PKG, settings

log = logging.getLogger('aagah.facilities')
router = APIRouter(prefix='/api')
DB = PKG / 'data' / 'facilities.sqlite'
KIND_LABEL = {'hospital': 'Hospital', 'clinic': 'Clinic', 'pharmacy': 'Pharmacy', 'police': 'Police', 'fire': 'Fire station',
              'fuel': 'Fuel', 'toilets': 'Toilets', 'charging': 'EV charging'}
_local = threading.local()

live.SOURCES['google_places'] = live.SourceHealth('google_places', 'Google Places (on request)',
                                                  'Phone numbers and opening hours when a traveller taps', 86400)


def available() -> bool:
    return DB.exists()


def _db() -> sqlite3.Connection:
    con = getattr(_local, 'con', None)
    if con is None:
        con = sqlite3.connect(f'file:{DB}?mode=ro', uri=True, check_same_thread=False)
        con.row_factory = sqlite3.Row
        _local.con = con
    return con


@lru_cache(maxsize=1)
def meta() -> dict:
    if not available():
        return {}
    return {r['key']: r['value'] for r in _db().execute('SELECT key, value FROM meta')}


def _out(r: sqlite3.Row, lat: float, lon: float) -> dict:
    d = {k: r[k] for k in ('id', 'kind', 'name', 'name_hi', 'lat', 'lon', 'address', 'hours', 'operator', 'speciality',
                           'district', 'state')}
    d['id'] = 900_000_000 + r['id']
    d['distance_km'] = round(geo.km(lat, lon, r['lat'], r['lon']), 1)
    d['osm_url'] = f"https://www.openstreetmap.org/{r['osm']}" if r['osm'] else None
    d['source'] = 'OpenStreetMap'
    d['verified'] = False
    return {k: v for k, v in d.items() if v is not None}


def near(lat: float, lon: float, kinds: list[str] | None = None, limit: int = 12, radius_km: float = 80) -> list[dict]:
    if not available():
        return []
    d = radius_km / 111
    dl = d / max(0.2, math.cos(lat * math.pi / 180))
    sql = 'SELECT * FROM facilities WHERE lat BETWEEN ? AND ? AND lon BETWEEN ? AND ?'
    args: list = [lat - d, lat + d, lon - dl, lon + dl]
    if kinds:
        sql += f" AND kind IN ({','.join('?' * len(kinds))})"
        args += kinds
    found = [_out(r, lat, lon) for r in _db().execute(sql, args)]
    found = [f for f in found if f['distance_km'] <= radius_km]
    found.sort(key=lambda f: f['distance_km'])
    return found[:limit]


# ---------------------------------------------------------------- Google Places, on request only
_calls: dict[str, list[float]] = {}


def _limit(request: Request) -> None:
    u = current_user(request)
    key = f'u{u.id}' if u else f'ip{request.client.host if request.client else "-"}'
    t = time.time()
    recent = [x for x in _calls.get(key, []) if t - x < 3600]
    if len(recent) >= (60 if u else 20):
        raise HTTPException(429, 'Too many lookups for now. Use the Google Maps link instead.')
    _calls[key] = recent + [t]


FIELDS = ('places.displayName,places.formattedAddress,places.nationalPhoneNumber,places.internationalPhoneNumber,'
          'places.location,places.businessStatus,places.currentOpeningHours.openNow,'
          'places.regularOpeningHours.weekdayDescriptions,places.googleMapsUri')


def _same(a: str, b: str) -> float:
    n = lambda s: ''.join(ch for ch in s.lower() if ch.isalnum())  # noqa: E731
    return SequenceMatcher(None, n(a), n(b)).ratio()


def pick(places: list[dict], name: str, lat: float, lon: float) -> dict | None:
    """The Google place that is this facility: within 500 m and with a similar name. Otherwise none, never a guess."""
    best, score = None, 0.0
    for p in places:
        loc = p.get('location') or {}
        if 'latitude' not in loc:
            continue
        dist = geo.km(lat, lon, loc['latitude'], loc['longitude'])
        sim = _same(name, (p.get('displayName') or {}).get('text', ''))
        if dist <= 0.5 and sim >= 0.55 and sim > score:
            best, score = p, sim
    return best


@router.get('/facility/live')
async def facility_live(request: Request, name: str = Query(min_length=2, max_length=120),
                        lat: float = Query(ge=6, le=38), lon: float = Query(ge=66, le=100)):
    """Phone and opening hours for one facility from Google Places, if configured. Nothing is stored."""
    maps = f'https://www.google.com/maps/search/?api=1&query={httpx.URL("", params={"q": name}).params["q"]}%20{lat:.5f},{lon:.5f}'
    if not settings.google_maps_api_key:
        return {'available': False, 'maps_url': maps,
                'note': 'Phone numbers come from Google Maps when Aagah has a Google Maps key. Open the map link to check.'}
    _limit(request)
    try:
        r = await live.http().post('https://places.googleapis.com/v1/places:searchText', json={
            'textQuery': name, 'languageCode': 'en', 'regionCode': 'IN', 'maxResultCount': 5,
            'locationBias': {'circle': {'center': {'latitude': lat, 'longitude': lon}, 'radius': 500.0}}},
            headers={'X-Goog-Api-Key': settings.google_maps_api_key, 'X-Goog-FieldMask': FIELDS}, timeout=10)
        r.raise_for_status()
        live.SOURCES['google_places'].ok()
        places = r.json().get('places', [])
    except (httpx.HTTPError, ValueError) as e:
        live.SOURCES['google_places'].fail(e if isinstance(e, Exception) else str(e))
        return {'available': False, 'maps_url': maps, 'note': 'Google Maps could not be reached. Open the map link.'}
    p = pick(places, name, lat, lon)
    if not p:
        return {'available': True, 'found': False, 'maps_url': maps,
                'note': 'Google Maps has no matching place here, so no phone number is shown.'}
    hours = (p.get('regularOpeningHours') or {}).get('weekdayDescriptions')
    return {'available': True, 'found': True, 'name': (p.get('displayName') or {}).get('text'),
            'phone': p.get('nationalPhoneNumber'), 'phone_intl': p.get('internationalPhoneNumber'),
            'address': p.get('formattedAddress'), 'open_now': (p.get('currentOpeningHours') or {}).get('openNow'),
            'hours': hours, 'status': p.get('businessStatus'), 'maps_url': p.get('googleMapsUri') or maps,
            'source': 'Google Maps', 'checked': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
            'note': 'From Google Maps just now. Call to confirm emergency services before you go.'}


@router.get('/facilities')
def facilities_near(lat: float = Query(ge=6, le=38), lon: float = Query(ge=66, le=100),
                    kinds: str | None = Query(None, max_length=80), limit: int = Query(12, ge=1, le=40),
                    radius_km: float = Query(40, gt=0, le=150)):
    ks = [k for k in (kinds or '').split(',') if k in KIND_LABEL] or None
    return {'facilities': near(lat, lon, ks, limit, radius_km), 'source': 'OpenStreetMap contributors (ODbL)',
            'downloaded': meta().get('downloaded'), 'verified': False}
