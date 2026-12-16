"""Shipped data, climate rules and official-warning parsing. No network."""
import datetime as dt
from pathlib import Path

from aagah_api import climate, geo, live

FIX = Path(__file__).resolve().parent / 'fixtures'


def test_search_finds_pins_towns_and_places():
    assert geo.search('1751')[0]['label'].startswith('1751')
    names = [r['label'] for r in geo.search('manali')]
    assert 'Manali' in names
    taj = geo.search('taj mahal')[0]
    assert taj['kind'] == 'place' and taj['ref'].startswith('Q')


def test_ladakh_and_new_names_are_current():
    assert geo.pin('194101').state == 'Ladakh'
    assert any(r['label'] == 'Gurugram' for r in geo.search('gurugram'))


def test_pins_and_towns_keep_recognisable_names(client):
    from aagah_api import planner
    assert geo.pin('175131').name == 'Manali'                  # not its first branch office
    town = next(r for r in geo.search('gangtok') if r['kind'] == 'town')
    assert town['ref'].split('|')[1] == town['label']
    assert planner.resolve('175131|Manali (Kullu)').name == 'Manali'
    d = client.get('/api/destination/175131', params={'name': 'Purani Manali'}).json()
    assert d['spot']['name'] == 'Purani Manali' and d['spot']['pin'] == '175131'


def test_destination_endpoint(client):
    d = client.get('/api/destination/175131').json()
    assert d['spot']['district'] == 'Kullu' and len(d['climate']['rainy']) == 52
    assert {m['month'] for m in d['months']} == set(climate.MONTHS)
    assert d['places'] and d['places'][0]['distance_km'] < 60
    assert client.get('/api/destination/000000').status_code == 404


def test_month_labels_follow_the_record():
    cell = geo.pin('175131').cell                      # Manali
    months = {m['month']: m for m in climate.months(cell)}
    assert months['Jan']['label'] == 'Cold nights'
    assert months['Jul']['label'] in ('Rainy', 'Heavy rain likely')
    assert 'Oct' in climate.best_months(cell)


def test_trip_signals():
    goa = climate.trip_signals(geo.pin('403001').cell, dt.date(2027, 7, 5), 4)
    assert {'rain', 'heavy_rain'} <= set(goa['flags']) and goa['level'] == 'high'
    delhi = climate.trip_signals(geo.pin('110001').cell, dt.date(2027, 5, 15), 3)
    assert 'heat' in delhi['flags']
    leh = geo.pin('194101')
    s = climate.trip_signals(leh.cell, dt.date(2027, 7, 12), 6, elevation=leh.elevation)
    assert 'altitude' in s['flags'] and 'heat' not in s['flags']


def test_places_by_month_skip_uncomfortable_weather(client):
    r = client.get('/api/places?month=7&limit=30').json()
    assert r['places'] and all(p['comfort'] >= 45 for p in r['places'])


def test_boundary_contains_point(client):
    b = client.get('/api/boundary?lat=32.245&lon=77.188').json()
    assert b['geometry']['type'] in ('Polygon', 'MultiPolygon')


def test_parse_feed_and_cap():
    ids = live.parse_feed((FIX / 'feed.html').read_text())
    assert ids and all(i.isdigit() for i in ids)
    a = live.parse_cap((FIX / 'cap_avalanche.xml').read_text(), '1796292301714011')
    assert a.event == 'Avalanche' and a.severity == 'Minor' and 'Ganderbal' in a.area and a.expires
    rings = live.parse_polygon_file((FIX / 'polygon_ganderbal.xml').read_text())
    assert rings and len(rings[0]) > 100


def test_alert_covers_points_inside_its_polygon():
    from shapely.geometry import Polygon
    from shapely.prepared import prep
    a = live.parse_cap((FIX / 'cap_avalanche.xml').read_text(), 'x')
    a.polygons = live.parse_polygon_file((FIX / 'polygon_ganderbal.xml').read_text())
    poly = Polygon([(lon, lat) for lat, lon in a.polygons[0]]).buffer(0)
    a._shapes = [prep(poly)]
    c = poly.representative_point()
    assert a.covers(c.y, c.x)
    assert not a.covers(28.61, 77.21)                     # Delhi
