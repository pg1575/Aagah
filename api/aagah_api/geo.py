"""Read-only access to the shipped data: PIN codes, districts, places, help points, boundaries, search.

The SQLite file is built by data/build/build_data.py and opened read-only, one connection per thread.
"""
from __future__ import annotations

import json
import math
import re
import sqlite3
import threading
from dataclasses import dataclass

from .config import settings

_local = threading.local()


def db() -> sqlite3.Connection:
    con = getattr(_local, 'con', None)
    if con is None:
        con = sqlite3.connect(f'file:{settings.static_db}?mode=ro', uri=True, check_same_thread=False)
        con.row_factory = sqlite3.Row
        _local.con = con
    return con


def km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p = math.pi / 180
    a = (math.sin((lat2 - lat1) * p / 2) ** 2
         + math.cos(lat1 * p) * math.cos(lat2 * p) * math.sin((lon2 - lon1) * p / 2) ** 2)
    return 12742 * math.asin(math.sqrt(a))


@dataclass
class Spot:
    """A destination anchored to a PIN code (every place resolves to its nearest PIN)."""
    pin: str
    name: str
    district: str
    state: str
    lat: float
    lon: float
    cell: int
    elevation: float | None
    place_id: str | None = None

    def as_dict(self) -> dict:
        return {'pin': self.pin, 'name': self.name, 'district': self.district, 'state': self.state,
                'lat': self.lat, 'lon': self.lon, 'cell': self.cell, 'elevation': self.elevation,
                'place_id': self.place_id}


def pin(code: str) -> Spot | None:
    r = db().execute('SELECT * FROM pins WHERE pin = ?', (str(code).strip(),)).fetchone()
    if not r:
        return None
    return Spot(r['pin'], r['place'], r['district'], r['state'], r['lat'], r['lon'], r['cell'], r['elevation'])


def nearest_pin(lat: float, lon: float) -> Spot:
    box = 0.3
    while True:
        rows = db().execute('SELECT * FROM pins WHERE lat BETWEEN ? AND ? AND lon BETWEEN ? AND ?',
                            (lat - box, lat + box, lon - box, lon + box)).fetchall()
        if rows or box > 8:
            break
        box *= 2
    if not rows:
        rows = db().execute('SELECT * FROM pins').fetchall()
    r = min(rows, key=lambda r: (r['lat'] - lat) ** 2 + ((r['lon'] - lon) * math.cos(lat * math.pi / 180)) ** 2)
    return Spot(r['pin'], r['place'], r['district'], r['state'], r['lat'], r['lon'], r['cell'], r['elevation'])


def place(qid: str) -> dict | None:
    r = db().execute('SELECT * FROM places WHERE id = ?', (qid,)).fetchone()
    return dict(r) if r else None


def spot_for_place(p: dict) -> Spot:
    s = nearest_pin(p['lat'], p['lon'])
    return Spot(s.pin, p['name'], p['district'] or s.district, p['state'] or s.state, p['lat'], p['lon'],
                p['cell'], p['elevation'] if p['elevation'] is not None else s.elevation, p['id'])


def offices(code: str, limit: int = 12) -> list[str]:
    return [r['office'] for r in db().execute('SELECT office FROM offices WHERE pin = ? LIMIT ?', (code, limit))]


_FTS_SAFE = re.compile(r'[^\w\s]', re.UNICODE)


def search(q: str, limit: int = 12) -> list[dict]:
    q = q.strip()
    if not q:
        return []
    if q.isdigit():
        rows = db().execute("SELECT pin, place, district, state FROM pins WHERE pin LIKE ? ORDER BY pin LIMIT ?",
                            (q + '%', limit)).fetchall()
        return [{'kind': 'pin', 'label': r['pin'], 'sub': f"{r['place']}, {r['district']}, {r['state']}",
                 'ref': r['pin']} for r in rows]
    words = _FTS_SAFE.sub(' ', q).split()
    if not words:
        return []
    ql0 = q.lower()
    state_hits = [{'kind': 'state', 'label': st, 'sub': 'State or union territory', 'ref': f'state:{st}'}
                  for st in states() if st.lower().startswith(ql0) or (len(ql0) >= 4 and ql0 in st.lower())][:2]
    match = ' '.join(f'"{w}"*' for w in words)
    rows = db().execute(
        'SELECT label, sub, kind, ref, weight, bm25(search) AS rank FROM search WHERE search MATCH ? '
        'ORDER BY (rank - weight / 20.0) LIMIT ?', (f'label : ({match})', limit * 4)).fetchall()
    out, seen = [], set()
    ql = q.lower()
    scored = sorted(rows, key=lambda r: (not r['label'].lower().startswith(ql), r['rank'] - r['weight'] / 20.0))
    for r in scored:
        key = (r['label'].lower(), r['sub'])
        if key in seen:
            continue
        seen.add(key)
        ref = f"{r['ref']}|{r['label']}" if r['kind'] == 'town' else r['ref']
        out.append({'kind': r['kind'], 'label': r['label'], 'sub': r['sub'], 'ref': ref})
        if len(out) >= limit:
            break
    if state_hits:
        out = (state_hits + out)[:limit]
    if len(q) >= 3:
        from . import fuzzy
        seen_ = {(o['label'].lower(), o['sub']) for o in out}
        # a well-known place spelt another way (Kulu -> Kullu, Simla -> Shimla) goes first, unless it was typed exactly
        top = [h for h in fuzzy.same_sound(q) if (h['label'].lower(), h['sub']) not in seen_]
        if top and not (out and out[0]['label'].lower() == q.lower()):
            out = (top[:2] + out)[:limit]
            seen_ |= {(h['label'].lower(), h['sub']) for h in top[:2]}
        if len(out) < min(3, limit):                         # misspelt: forgiving search fills the list
            out += fuzzy.search(q, limit - len(out), exclude=seen_)
    return out


def places_near(lat: float, lon: float, radius_km: float = 60, limit: int = 24, kinds: list[str] | None = None,
                exclude: str | None = None) -> list[dict]:
    d = radius_km / 111
    dl = d / max(0.2, math.cos(lat * math.pi / 180))
    sql = 'SELECT * FROM places WHERE lat BETWEEN ? AND ? AND lon BETWEEN ? AND ?'
    args: list = [lat - d, lat + d, lon - dl, lon + dl]
    if kinds:
        sql += f" AND kind IN ({','.join('?' * len(kinds))})"
        args += kinds
    rows = [dict(r) for r in db().execute(sql, args)]
    for r in rows:
        r['distance_km'] = round(km(lat, lon, r['lat'], r['lon']), 1)
    rows = [r for r in rows if r['distance_km'] <= radius_km and r['id'] != exclude]
    rows.sort(key=lambda r: -(r['score'] - r['distance_km'] / 6))
    return dedupe(rows)[:limit]


def _norm(name: str) -> str:
    return re.sub(r'[^a-z]', '', name.lower())


def dedupe(rows: list[dict]) -> list[dict]:
    """Wikidata sometimes has two items for one place (Bhrigu Lake, Brighu Lake). Keep the better-known one."""
    from difflib import SequenceMatcher
    kept: list[dict] = []
    for r in rows:                      # rows arrive best first
        n = _norm(r['name'])
        dup = False
        for k in kept:
            if km(r['lat'], r['lon'], k['lat'], k['lon']) < 3:
                m = _norm(k['name'])
                if n == m or SequenceMatcher(None, n, m).ratio() >= 0.8:
                    dup = True
                    break
        if not dup:
            kept.append(r)
    return kept


def places_ranked(state: str | None = None, kind: str | None = None, limit: int = 400) -> list[dict]:
    sql, args = 'SELECT * FROM places WHERE 1=1', []
    if state:
        sql += ' AND state = ?'
        args.append(state)
    if kind:
        sql += ' AND kind = ?'
        args.append(kind)
    sql += ' ORDER BY score DESC LIMIT ?'
    args.append(limit)
    return [dict(r) for r in db().execute(sql, args)]


def states() -> list[str]:
    return [r[0] for r in db().execute('SELECT DISTINCT state FROM pins ORDER BY state')]


def help_near(lat: float, lon: float, kinds: list[str] | None = None, limit: int = 12, radius_km: float = 80) -> list[dict]:
    d = radius_km / 111
    dl = d / max(0.2, math.cos(lat * math.pi / 180))
    sql = 'SELECT * FROM help WHERE lat BETWEEN ? AND ? AND lon BETWEEN ? AND ?'
    args: list = [lat - d, lat + d, lon - dl, lon + dl]
    if kinds:
        sql += f" AND kind IN ({','.join('?' * len(kinds))})"
        args += kinds
    rows = [dict(r) for r in db().execute(sql, args)]
    for r in rows:
        r['distance_km'] = round(km(lat, lon, r['lat'], r['lon']), 1)
    rows.sort(key=lambda r: r['distance_km'])
    return [r for r in rows if r['distance_km'] <= radius_km][:limit]


# what a traveller needs nearby, nearest first within each kind
HELP_MIX = {'hospital': 3, 'police': 2, 'clinic': 2, 'pharmacy': 2, 'fire': 1, 'rail': 1, 'airport': 1}


def help_mix(lat: float, lon: float, radius_km: float = 80, mix: dict[str, int] | None = None) -> list[dict]:
    """The nearest few of each kind of help, so a list is not all clinics in a city. Medical, police and fire come
    from the facilities file (with address and hours) when it is installed; rail and airports from GeoNames."""
    from . import facilities
    out: list[dict] = []
    for kind, n in (mix or HELP_MIX).items():
        r = radius_km if kind not in ('airport', 'rail') else 200
        found = facilities.near(lat, lon, [kind], limit=n, radius_km=r) if (
            facilities.available() and kind in facilities.KIND_LABEL) else []
        out += found or help_near(lat, lon, [kind], limit=n, radius_km=r)
    out.sort(key=lambda r: r['distance_km'])
    return out


def boundary(lat: float, lon: float) -> dict | None:
    from shapely.geometry import Point, shape
    rows = db().execute('SELECT name, state, geojson FROM boundaries WHERE ? BETWEEN minx AND maxx AND ? BETWEEN miny '
                        'AND maxy', (lon, lat)).fetchall()
    pt = Point(lon, lat)
    for r in rows:
        geom = json.loads(r['geojson'])
        if shape(geom).contains(pt):
            return {'type': 'Feature', 'properties': {'name': r['name']}, 'geometry': geom}
    return None
