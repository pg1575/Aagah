"""Facilities for help and journeys, with the details OpenStreetMap has: address, opening hours, public or private,
speciality, Hindi name. Writes api/aagah_api/data/facilities.sqlite.

Source: HOT export of OpenStreetMap for India (ODbL), the same files as fetch_osm.py:
  health_facilities.parquet   hospitals, clinics, doctors, health posts, pharmacies
  points_of_interest.parquet  police, fire stations, fuel, toilets, EV charging
OpenStreetMap has almost no phone numbers for Indian facilities; phone and live opening hours come from Google
Places at the moment a traveller asks (api/aagah_api/facilities.py), when a Google key is configured.

    python data/build/build_facilities.py [folder with the two parquet files]
"""
from __future__ import annotations

import datetime as dt
import sqlite3
import sys
from pathlib import Path

import pyarrow.parquet as pq
from shapely import wkb

ROOT = Path(__file__).resolve().parents[2]
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT.parents[1] / 'aagah-data' / 'raw' / 'osm'
OUT = ROOT / 'api' / 'aagah_api' / 'data' / 'facilities.sqlite'
DEFAULT_NAME = {'hospital': 'Hospital', 'police': 'Police station', 'fire': 'Fire station', 'fuel': 'Fuel station',
                'toilets': 'Public toilet', 'charging': 'EV charging'}


import re

# A police point whose name is really a mapper's note ("No entry for foreigners ...") would mislead in an emergency.
POLICE_WORDS = re.compile(r'police|thana|chowki|chauki|chowky|kotwali|station|\bps\b|\bp\.s\.|outpost|post|beat|'
                          r'traffic|पुलिस|थाना|चौकी|कोतवाली', re.I)


def clean_name(kind: str, name: str) -> str:
    if kind == 'police' and name and not POLICE_WORDS.search(name):
        return 'Police post'
    if len(name) > 80:                              # sentences, not names
        return DEFAULT_NAME.get(kind, '')
    return name


def txt(v) -> str:
    return v.strip() if isinstance(v, str) else ''


def health_kind(a: str, h: str) -> str | None:
    a, h = a.lower(), h.lower()
    if a == 'hospital' or h == 'hospital':
        return 'hospital'
    if a in ('clinic', 'doctors') or h in ('clinic', 'centre', 'doctor') or a == 'health_post':
        return 'clinic'
    if a == 'pharmacy' or h == 'pharmacy':
        return 'pharmacy'
    return None


POI_KIND = {'police': 'police', 'fire_station': 'fire', 'fuel': 'fuel', 'toilets': 'toilets',
            'charging_station': 'charging'}


def rows():
    h = pq.read_table(SRC / 'health_facilities.parquet', columns=[
        'id', 'name', 'name_en', 'name_hi', 'amenity', 'healthcare', 'healthcare_speciality', 'operator_type',
        'addr_full', 'addr_city', 'adm1_name', 'adm2_name', 'geom']).to_pandas()
    for r in h.itertuples(index=False):
        kind = health_kind(txt(r.amenity), txt(r.healthcare))
        if kind:
            yield kind, r, '', txt(r.healthcare_speciality), txt(r.operator_type)
    p = pq.read_table(SRC / 'points_of_interest.parquet', columns=[
        'id', 'name', 'name_en', 'name_hi', 'amenity', 'opening_hours', 'addr_full', 'addr_housenumber',
        'addr_street', 'addr_city', 'adm1_name', 'adm2_name', 'geom'],
        filters=[('amenity', 'in', list(POI_KIND))]).to_pandas()
    for r in p.itertuples(index=False):
        yield POI_KIND[txt(r.amenity)], r, txt(r.opening_hours), '', ''


def main() -> None:
    OUT.unlink(missing_ok=True)
    db = sqlite3.connect(OUT)
    db.executescript('''
    CREATE TABLE facilities (id INTEGER PRIMARY KEY, osm TEXT, kind TEXT, name TEXT, name_hi TEXT, lat REAL, lon REAL,
      address TEXT, hours TEXT, operator TEXT, speciality TEXT, district TEXT, state TEXT);
    CREATE INDEX fac_ll ON facilities(lat, lon);
    CREATE INDEX fac_kind ON facilities(kind, lat, lon);
    CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);''')
    out, n = [], 0
    for kind, r, hours, spec, op in rows():
        name = clean_name(kind, txt(r.name_en) or txt(r.name))
        if not name and kind in ('clinic', 'pharmacy'):
            continue                                   # unnamed clinics are no help to a traveller
        try:
            g = wkb.loads(r.geom)
        except Exception:  # noqa: BLE001
            continue
        c = g if g.geom_type == 'Point' else g.representative_point()
        if not (6 <= c.y <= 37.5 and 68 <= c.x <= 98):
            continue
        addr = txt(r.addr_full) or ', '.join(x for x in (txt(getattr(r, 'addr_housenumber', '')),
                                                          txt(getattr(r, 'addr_street', '')), txt(r.addr_city)) if x)
        n += 1
        out.append((n, txt(r.id), kind, (name or DEFAULT_NAME.get(kind, kind))[:120], txt(r.name_hi)[:120] or None,
                    round(c.y, 6), round(c.x, 6), addr[:200] or None, hours[:120] or None, op[:20] or None,
                    spec[:80] or None, txt(r.adm2_name) or None, txt(r.adm1_name) or None))
    db.executemany('INSERT INTO facilities VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)', out)
    stamp = dt.datetime.fromtimestamp((SRC / 'health_facilities.parquet').stat().st_mtime).date().isoformat()
    db.executemany('INSERT INTO meta VALUES (?,?)', [
        ('source', 'OpenStreetMap contributors (ODbL), HOT export for India'), ('downloaded', stamp),
        ('built', dt.date.today().isoformat())])
    db.commit()
    for k, c in db.execute('SELECT kind, count(*) FROM facilities GROUP BY kind'):
        print(k, c)
    db.execute('VACUUM')
    db.close()
    print('written', OUT, round(OUT.stat().st_size / 1e6, 1), 'MB')


if __name__ == '__main__':
    main()
