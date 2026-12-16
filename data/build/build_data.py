"""Build every data file the Aagah app ships with.

Inputs (made earlier from IMD, GeoNames, Wikidata, DataMeet):
  TRIPKIT/cell_calendar.csv, cell_rainy_days.csv, cell_hot_days.csv, cell_cold_nights.csv, pin_summary.csv
  RAW/geonames_IN.zip (postal codes), RAW/gn_dump/IN.zip (gazetteer), RAW/wikidata/places.jsonl
  DATAMEET/Districts/Census_2011/2011_Dist.shp

Outputs:
  api/aagah_api/data/climate.npz    weekly climate arrays for every grid cell
  api/aagah_api/data/aagah.sqlite   PIN codes, post offices, districts, places, help points, boundaries, search index
  web/public/data/india-rain.bin    compact arrays for the 3D monsoon scene
  web/public/data/india-cells.json  district names for the 3D scene's tooltips
  web/public/data/india-outline.geojson  India's outline (from Census district boundaries) for maps

Elevations come from the 'dem' field of the GeoNames gazetteer (SRTM3 / GTOPO30), inverse-distance weighted.
"""
from __future__ import annotations

import io
import json
import math
import re
import sqlite3
import struct
import time
import zipfile
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[2]
TRIPKIT = Path('/home/claude/aagah-tripkit/data')
RAW = Path('/home/claude/aagah-data/raw')
DATAMEET = Path('/home/claude/aagah-data/datameet-maps')
OUT_API = ROOT / 'api' / 'aagah_api' / 'data'
OUT_WEB = ROOT / 'web' / 'public' / 'data'

STATE_FIX = {'Jammu & Kashmir': 'Jammu and Kashmir', 'Pondicherry': 'Puducherry',
             'Andaman & Nicobar Islands': 'Andaman and Nicobar Islands'}
DISTRICT_FIX = {('Gurgaon', None): 'Gurugram', ('Allahabad', None): 'Prayagraj', ('Faizabad', None): 'Ayodhya',
                ('Hoshangabad', None): 'Narmadapuram', ('Aurangabad', 'Maharashtra'): 'Chhatrapati Sambhajinagar',
                ('Osmanabad', None): 'Dharashiv', ('Ahmednagar', None): 'Ahilyanagar'}
LADAKH = {'Leh', 'Kargil'}
KIND_WEIGHT = {'destination': 6, 'nature': 4, 'heritage': 4, 'spiritual': 3, 'museum': 2, 'garden': 1}
HELP_CODES = {'HSP': 'hospital', 'HSPC': 'clinic', 'HSPD': 'clinic', 'PP': 'police', 'RSTN': 'rail',
              'AIRP': 'airport', 'BUSTN': 'bus'}


def fix_admin(district: str, state: str) -> tuple[str, str]:
    state = STATE_FIX.get(state, state)
    if district in LADAKH:
        state = 'Ladakh'
    district = DISTRICT_FIX.get((district, state), DISTRICT_FIX.get((district, None), district))
    return district, state


def weekly(name: str) -> pd.DataFrame:
    df = pd.read_csv(TRIPKIT / name)
    return df.set_index('cell_id')[[c for c in df.columns if c.startswith('wk_')]]


# ---------------------------------------------------------------- elevation (GeoNames DEM)
_DEM = {}


def _dem_tree():
    """Every GeoNames feature in India carries a 'dem' value (SRTM3, about 90 m, or GTOPO30). With 660,000
    features, the nearest one is usually within a few kilometres of any point, so it gives a local elevation."""
    if 'tree' not in _DEM:
        lat, lon, dem = [], [], []
        with zipfile.ZipFile(RAW / 'gn_dump' / 'IN.zip') as z, z.open('IN.txt') as f:
            for line in io.TextIOWrapper(f, encoding='utf-8'):
                r = line.rstrip('\n').split('\t')
                try:
                    v = int(r[16])
                except ValueError:
                    continue
                if v < -100 or v > 8900:
                    continue
                lat.append(float(r[4])); lon.append(float(r[5])); dem.append(v)
        lat, lon = np.array(lat), np.array(lon)
        _DEM['tree'] = cKDTree(np.c_[lat, lon * np.cos(np.radians(lat))])
        _DEM['dem'] = np.array(dem, dtype=float)
        print('DEM points', len(dem))
    return _DEM['tree'], _DEM['dem']


def elevations(points: list[tuple[float, float]]) -> list[float | None]:
    tree, dem = _dem_tree()
    pts = np.array(points, dtype=float)
    q = np.c_[pts[:, 0], pts[:, 1] * np.cos(np.radians(pts[:, 0]))]
    dist, idx = tree.query(q, k=4)
    w = 1 / np.maximum(dist, 1e-4)
    vals = (dem[idx] * w).sum(axis=1) / w.sum(axis=1)
    near = dist[:, 0] < 0.15          # about 15 km
    return [round(float(v)) if ok else None for v, ok in zip(vals, near)]


# ---------------------------------------------------------------- climate
def build_climate() -> tuple[pd.DataFrame, dict]:
    rainy, heavy = weekly('cell_rainy_days.csv'), weekly('cell_calendar.csv')
    hot, cold = weekly('cell_hot_days.csv'), weekly('cell_cold_nights.csv')
    cells = pd.read_csv(TRIPKIT / 'cell_calendar.csv', usecols=['cell_id', 'lat', 'lon'])
    rainy, heavy = rainy.loc[cells.cell_id], heavy.loc[cells.cell_id]
    hot_ll = np.array([[float(x) for x in k.split('_')] for k in hot.index])
    cold_ll = np.array([[float(x) for x in k.split('_')] for k in cold.index])
    pts = cells[['lat', 'lon']].to_numpy()
    hot_idx = cKDTree(hot_ll).query(pts)[1]
    cold_idx = cKDTree(cold_ll).query(pts)[1]
    cell_elev = elevations([(a, b) for a, b in pts])
    arrays = {
        'cell_lat': pts[:, 0].astype(np.float32), 'cell_lon': pts[:, 1].astype(np.float32),
        'rainy': np.rint(rainy.to_numpy()).astype(np.uint8), 'heavy': np.rint(heavy.to_numpy()).astype(np.uint8),
        'hot': np.rint(hot.to_numpy()[hot_idx]).astype(np.uint8),
        'cold': np.rint(cold.to_numpy()[cold_idx]).astype(np.uint8),
        'elev': np.array([-9999 if e is None else e for e in cell_elev], dtype=np.int16),
    }
    OUT_API.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OUT_API / 'climate.npz', **arrays)
    print('climate cells', len(cells))
    return cells, arrays


# ---------------------------------------------------------------- PINs and post offices
def build_pins(cells: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    pins = pd.read_csv(TRIPKIT / 'pin_summary.csv', dtype={'pin': str})
    fixed = [fix_admin(d, s) for d, s in zip(pins.district, pins.state)]
    pins['district'], pins['state'] = [f[0] for f in fixed], [f[1] for f in fixed]
    cell_index = {c: i for i, c in enumerate(cells.cell_id)}
    pins['cell'] = pins.cell_id.map(cell_index).astype(int)
    pins['example_place'] = pins.example_place.str.replace(r'\s+(B\.?O|S\.?O|H\.?O|G\.?P\.?O)\.?$', '', regex=True).str.strip()
    pins['elevation'] = elevations(list(zip(pins.lat, pins.lon)))
    cols = ['country', 'pin', 'office', 'state', 'state_code', 'district', 'dcode', 'sub', 'scode', 'lat', 'lon', 'acc']
    with zipfile.ZipFile(RAW / 'geonames_IN.zip') as z, z.open('IN.txt') as f:
        offices = pd.read_csv(io.TextIOWrapper(f, encoding='utf-8'), sep='\t', names=cols, dtype={'pin': str},
                              usecols=['pin', 'office', 'district', 'state', 'lat', 'lon'])
    offices = offices[offices.pin.isin(set(pins.pin)) & offices.office.notna()].copy()
    offices['raw'] = offices.office
    offices['office'] = offices.office.str.replace(r'\s+(B\.?O|S\.?O|H\.?O|G\.?P\.?O)\.?$', '', regex=True).str.strip()
    offices = offices.drop_duplicates(['pin', 'office'])
    meta = pins.set_index('pin')[['district', 'state']]
    offices['district'] = offices.pin.map(meta.district)
    offices['state'] = offices.pin.map(meta.state)
    print('pins', len(pins), 'post offices', len(offices))
    return pins, offices


# ---------------------------------------------------------------- places (Wikidata) and help points (GeoNames)
def build_places(pins: pd.DataFrame, arrays: dict) -> pd.DataFrame:
    rows = [json.loads(l) for l in open(RAW / 'wikidata' / 'places.jsonl', encoding='utf-8')]
    pl = pd.DataFrame(rows)
    tree = cKDTree(pins[['lat', 'lon']].to_numpy())
    dist, idx = tree.query(pl[['lat', 'lon']].to_numpy())
    pl = pl[dist < 0.6].copy()          # drop points far from any PIN (outside India's postal area)
    idx = idx[dist < 0.6]
    pl['district'] = pins.district.to_numpy()[idx]
    pl['state'] = pins.state.to_numpy()[idx]
    ctree = cKDTree(np.c_[arrays['cell_lat'], arrays['cell_lon']])
    pl['cell'] = ctree.query(pl[['lat', 'lon']].to_numpy())[1]
    pl['elevation'] = elevations(list(zip(pl.lat, pl.lon)))
    unesco = pl.heritage.apply(lambda h: any('World Heritage' in x for x in h))
    national = pl.heritage.apply(lambda h: any('national importance' in x.lower() or 'national monument' in x.lower()
                                               for x in h))
    pl['score'] = (np.log1p(pl.sitelinks) * 10 + pl.kind.map(KIND_WEIGHT).fillna(0)
                   + unesco * 15 + national * 4).round(2)
    pl['heritage'] = pl.heritage.apply(lambda h: '|'.join(h))
    print('places', len(pl), pl.kind.value_counts().to_dict())
    return pl


OSM_DIR = RAW / 'osm'   # HOT exports of OpenStreetMap for India (ODbL), fetched by fetch_osm.py


def osm_help() -> pd.DataFrame:
    """Hospitals, clinics, pharmacies, police and fire stations across India from OpenStreetMap."""
    import pyarrow.parquet as pq
    from shapely import wkb
    out = []
    txt = lambda v: v.strip() if isinstance(v, str) else ''   # parquet gives NaN for missing tags

    def take(path, kind_of, columns):
        if not path.exists():
            return
        t = pq.read_table(path, columns=columns + ['id', 'name', 'name_en', 'geom']).to_pandas()
        for r in t.itertuples(index=False):
            kind = kind_of(r)
            if not kind:
                continue
            name = txt(r.name_en) or txt(r.name)
            if not name and kind in ('clinic', 'pharmacy'):
                continue                       # an unnamed clinic is no use to a traveller
            name = name or {'hospital': 'Hospital', 'police': 'Police station', 'fire': 'Fire station', 'fuel': 'Fuel station'}[kind]
            try:
                g = wkb.loads(r.geom)
            except Exception:  # noqa: BLE001
                continue
            c = g if g.geom_type == 'Point' else g.representative_point()
            out.append((800_000_000 + len(out), kind, name[:120], round(c.y, 6), round(c.x, 6)))

    def health_kind(r):
        a, h = txt(r.amenity).lower(), txt(r.healthcare).lower()
        if a == 'hospital' or h == 'hospital':
            return 'hospital'
        if a in ('clinic', 'doctors') or h in ('clinic', 'centre', 'doctor'):
            return 'clinic'
        if a == 'pharmacy' or h == 'pharmacy':
            return 'pharmacy'
        return None

    def poi_kind(r):
        a = txt(r.amenity).lower()
        return {'police': 'police', 'fire_station': 'fire', 'fuel': 'fuel'}.get(a)

    take(OSM_DIR / 'health.parquet', health_kind, ['amenity', 'healthcare'])
    take(OSM_DIR / 'poi.parquet', poi_kind, ['amenity'])
    df = pd.DataFrame(out, columns=['id', 'kind', 'name', 'lat', 'lon'])
    df = df[(df.lat.between(6, 37.5)) & (df.lon.between(68, 98))]
    print('osm help', len(df), df.kind.value_counts().to_dict())
    return df


def build_help(pins: pd.DataFrame) -> pd.DataFrame:
    cols = ['geonameid', 'name', 'asciiname', 'alternatenames', 'lat', 'lon', 'fclass', 'fcode', 'country', 'cc2',
            'admin1', 'admin2', 'admin3', 'admin4', 'population', 'elevation', 'dem', 'timezone', 'modified']
    keep = []
    with zipfile.ZipFile(RAW / 'gn_dump' / 'IN.zip') as z, z.open('IN.txt') as f:
        for line in io.TextIOWrapper(f, encoding='utf-8'):
            r = line.rstrip('\n').split('\t')
            if r[6] == 'S' and r[7] in HELP_CODES:
                keep.append((int(r[0]), HELP_CODES[r[7]], r[1], float(r[4]), float(r[5])))
    wd = RAW / 'wikidata' / 'help.jsonl'
    if wd.exists():                       # hospitals and police stations from Wikidata
        for k, line in enumerate(open(wd, encoding='utf-8')):
            r = json.loads(line)
            keep.append((900_000_000 + k, r['kind'], r['name'], r['lat'], r['lon']))
    hp = pd.DataFrame(keep, columns=['id', 'kind', 'name', 'lat', 'lon'])
    osm = osm_help()
    if len(osm):
        # OpenStreetMap is the main list; keep a Wikidata or GeoNames point only where OSM has nothing of that kind within 300 m
        drop = np.zeros(len(hp), bool)
        for kind in hp.kind.unique():
            o = osm[osm.kind == kind]
            m = (hp.kind == kind).to_numpy()
            if len(o) and m.any():
                d, _ = cKDTree(o[['lat', 'lon']].to_numpy()).query(hp.loc[m, ['lat', 'lon']].to_numpy())
                drop[np.where(m)[0][d < 0.003]] = True
        hp = pd.concat([osm, hp[~drop]], ignore_index=True)
    dist, idx = cKDTree(pins[['lat', 'lon']].to_numpy()).query(hp[['lat', 'lon']].to_numpy())
    hp = hp[dist < 0.6].copy()
    idx = idx[dist < 0.6]
    hp['district'] = pins.district.to_numpy()[idx]
    hp['state'] = pins.state.to_numpy()[idx]
    print('help points', len(hp), hp.kind.value_counts().to_dict())
    return hp


# ---------------------------------------------------------------- boundaries
def build_boundaries():
    g = gpd.read_file(DATAMEET / 'Districts' / 'Census_2011' / '2011_Dist.shp').to_crs(4326)
    g['geometry'] = g.geometry.buffer(0).simplify(0.004, preserve_topology=True)
    rows = []
    for _, r in g.iterrows():
        minx, miny, maxx, maxy = r.geometry.bounds
        rows.append((r.DISTRICT, r.ST_NM, minx, miny, maxx, maxy, json.dumps(r.geometry.__geo_interface__)))
    outline = unary_union(list(g.geometry.buffer(0.002))).buffer(-0.002).simplify(0.01, preserve_topology=True)
    OUT_WEB.mkdir(parents=True, exist_ok=True)
    (OUT_WEB / 'india-outline.geojson').write_text(json.dumps(
        {'type': 'FeatureCollection', 'features': [{'type': 'Feature', 'properties': {'name': 'India'},
                                                    'geometry': outline.__geo_interface__}]}))
    print('boundaries', len(rows))
    return rows


# ---------------------------------------------------------------- web files for the 3D scene
def build_web(cells: pd.DataFrame, arrays: dict, pins: pd.DataFrame) -> None:
    i = np.rint((arrays['cell_lat'] - 6.5) / 0.25).astype(np.uint16)
    j = np.rint((arrays['cell_lon'] - 66.5) / 0.25).astype(np.uint16)
    n = len(i)
    blob = struct.pack('<I', n) + i.tobytes() + j.tobytes()
    for key in ('rainy', 'heavy', 'hot', 'cold'):
        blob += arrays[key].astype(np.uint8).tobytes()          # row-major: cell, then 52 weeks
    elev = np.clip(arrays['elev'], 0, 9000).astype(np.uint16)
    blob += elev.tobytes()
    OUT_WEB.mkdir(parents=True, exist_ok=True)
    (OUT_WEB / 'india-rain.bin').write_bytes(blob)
    # district name per cell: most common among PINs in the cell, else nearest PIN's
    by_cell = pins.groupby('cell').apply(lambda d: (d.district + ', ' + d.state).mode().iloc[0], include_groups=False)
    tree = cKDTree(pins[['lat', 'lon']].to_numpy())
    _, near = tree.query(np.c_[arrays['cell_lat'], arrays['cell_lon']])
    labels = []
    for k in range(n):
        labels.append(by_cell.get(k) or f'{pins.district.iloc[near[k]]}, {pins.state.iloc[near[k]]}')
    names = sorted(set(labels))
    pos = {nm: x for x, nm in enumerate(names)}
    (OUT_WEB / 'india-cells.json').write_text(json.dumps({'names': names, 'cell': [pos[l] for l in labels]},
                                                         ensure_ascii=False))
    print('web scene bytes', len(blob), 'names', len(names))


# ---------------------------------------------------------------- sqlite
def write_sqlite(pins, offices, places, help_pts, boundaries) -> None:
    path = OUT_API / 'aagah.sqlite'
    if path.exists():
        path.unlink()
    db = sqlite3.connect(path)
    db.executescript("""
    CREATE TABLE pins (pin TEXT PRIMARY KEY, place TEXT, district TEXT, state TEXT, lat REAL, lon REAL,
                       cell INTEGER, elevation REAL);
    CREATE TABLE offices (pin TEXT, office TEXT, lat REAL, lon REAL);
    CREATE TABLE districts (id INTEGER PRIMARY KEY, name TEXT, state TEXT, lat REAL, lon REAL, pin TEXT, n_pins INTEGER);
    CREATE TABLE places (id TEXT PRIMARY KEY, kind TEXT, cls TEXT, name TEXT, name_hi TEXT, description TEXT,
                         lat REAL, lon REAL, sitelinks INTEGER, heritage TEXT, image TEXT, state TEXT, district TEXT,
                         cell INTEGER, elevation REAL, score REAL);
    CREATE INDEX places_state ON places(state, score DESC);
    CREATE INDEX places_cell ON places(cell);
    CREATE TABLE help (id INTEGER PRIMARY KEY, kind TEXT, name TEXT, lat REAL, lon REAL, district TEXT, state TEXT);
    CREATE INDEX help_ll ON help(lat, lon);
    CREATE TABLE boundaries (id INTEGER PRIMARY KEY, name TEXT, state TEXT, minx REAL, miny REAL, maxx REAL,
                             maxy REAL, geojson TEXT);
    CREATE VIRTUAL TABLE search USING fts5(label, sub, kind UNINDEXED, ref UNINDEXED, weight UNINDEXED,
                                           tokenize = 'unicode61 remove_diacritics 2');
    CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
    """)
    db.executemany('INSERT INTO pins VALUES (?,?,?,?,?,?,?,?)',
                   pins[['pin', 'example_place', 'district', 'state', 'lat', 'lon', 'cell', 'elevation']]
                   .itertuples(index=False))
    db.executemany('INSERT INTO offices VALUES (?,?,?,?)',
                   offices[['pin', 'office', 'lat', 'lon']].itertuples(index=False))
    d = pins.groupby(['district', 'state']).agg(lat=('lat', 'mean'), lon=('lon', 'mean'), n=('pin', 'size'),
                                                 pin=('pin', 'first')).reset_index()
    db.executemany('INSERT INTO districts (name, state, lat, lon, pin, n_pins) VALUES (?,?,?,?,?,?)',
                   d[['district', 'state', 'lat', 'lon', 'pin', 'n']].itertuples(index=False))
    db.executemany('INSERT INTO places VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                   places[['id', 'kind', 'class', 'name', 'name_hi', 'description', 'lat', 'lon', 'sitelinks',
                           'heritage', 'image', 'state', 'district', 'cell', 'elevation', 'score']]
                   .itertuples(index=False))
    db.executemany('INSERT INTO help VALUES (?,?,?,?,?,?,?)',
                   help_pts[['id', 'kind', 'name', 'lat', 'lon', 'district', 'state']].itertuples(index=False))
    db.executemany('INSERT INTO boundaries (name, state, minx, miny, maxx, maxy, geojson) VALUES (?,?,?,?,?,?,?)',
                   boundaries)
    rows = []
    for r in pins.itertuples():
        rows.append((r.pin, f'{r.example_place}, {r.district}, {r.state}', 'pin', r.pin, 1.0))
    for r in d.itertuples():
        rows.append((r.district, f'District, {r.state}', 'district', r.pin, 50.0 + min(r.n, 100) / 10))
    seen = set()
    for r in offices.itertuples():
        key = (r.office.lower(), r.district)
        if key in seen:
            continue
        seen.add(key)
        rows.append((r.office, f'{r.district}, {r.state}, {r.pin}', 'town', r.pin, 5.0))
    for r in places.itertuples():
        sub = f'{r.kind.title()}, {r.district}, {r.state}'
        rows.append((r.name, sub, 'place', r.id, float(r.score)))
        if isinstance(r.name_hi, str) and r.name_hi:
            rows.append((r.name_hi, sub, 'place', r.id, float(r.score)))
    db.executemany('INSERT INTO search VALUES (?,?,?,?,?)', rows)
    db.execute("INSERT INTO meta VALUES ('built', ?)", (time.strftime('%Y-%m-%d'),))
    db.commit()
    db.execute('VACUUM')
    db.close()
    print('sqlite rows: search', len(rows), 'size MB', round(path.stat().st_size / 1e6, 1))


def name_pins(pins: pd.DataFrame, offices: pd.DataFrame, places: pd.DataFrame) -> None:
    """Show each PIN by its best-known office: one named like a nearby town on Wikidata, else the head office."""
    towns = places[places.kind == 'destination']
    tree = cKDTree(towns[['lat', 'lon']].to_numpy())
    norm = lambda x: re.sub(r'[^a-z]', '', re.sub(r'\(.*?\)', '', str(x).lower()))
    by_pin = offices.groupby('pin').office.apply(list).to_dict()
    raw = offices.groupby('pin').raw.apply(list).to_dict()
    names = []
    for r in pins.itertuples():
        cands = by_pin.get(r.pin, [])
        best = None
        near = tree.query_ball_point([r.lat, r.lon], 0.15)
        town_names = {norm(towns.name.iloc[k]) for k in near}
        for o in cands:
            if norm(o) in town_names:
                best = o
                break
        if best is None:
            for o, ro in zip(cands, raw.get(r.pin, [])):
                if re.search(r'(H\.?O|G\.?P\.?O)\.?$', str(ro)):
                    best = o
                    break
        names.append(re.sub(r'\s*\(.*?\)\s*', ' ', best).strip() if best else r.example_place)
    pins['example_place'] = names


def main():
    cells, arrays = build_climate()
    pins, offices = build_pins(cells)
    places = build_places(pins, arrays)
    name_pins(pins, offices, places)
    help_pts = build_help(pins)
    boundaries = build_boundaries()
    build_web(cells, arrays, pins)
    write_sqlite(pins, offices, places, help_pts, boundaries)


if __name__ == '__main__':
    main()
