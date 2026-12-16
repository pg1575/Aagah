"""Trip planner rules, with recorded forecast and route."""
import datetime as dt


def plan(client, **kw):
    body = {'destination': 'Q83443', 'origin': '110001', 'start': '2027-07-12', 'days': 6, 'adults': 2,
            'children': 1, 'seniors': 0, 'mode': 'road', 'interests': ['nature', 'heritage', 'spiritual'],
            'pace': 'balanced', **kw}
    r = client.post('/api/plan', json=body)
    assert r.status_code == 200, r.text
    return r.json()


def test_long_drive_gets_a_night_on_the_way(client):
    p = plan(client)
    assert p['route']['duration_h'] > 9                    # adjusted for Indian hill roads
    assert p['days'][0]['kind'] == 'travel' and p['days'][1]['kind'] == 'travel'
    assert 'Stay the night' in p['days'][0]['notes'][0]
    assert any('long drive' in n.lower() for n in p['route']['notes'])


def test_monsoon_hill_trip(client):
    p = plan(client)
    flags = set(p['signals']['flags'])
    assert {'rain', 'hills', 'road', 'children'} <= flags
    stops = [s for d in p['days'] for s in d['stops']]
    assert stops and all(s['kind'] != 'destination' or s['distance_km'] >= 12 for s in stops)
    assert not any(s['name'] in ('Deo Tibba', 'Indrasan') for s in stops)       # peaks are not day stops
    keys = {i['key'] for i in p['kit']['items']}
    assert {'ors', 'poncho', 'water'} <= keys
    assert len(p['climate']['rainy']) == 52


def test_winter_leaves_out_snowbound_passes(client):
    p = plan(client, start='2026-12-20', days=5, children=0)
    stops = {s['name'] for d in p['days'] for s in d['stops']}
    assert 'Rohtang Pass' not in stops
    assert any('snowbound' in n['text'] for n in p['signals']['notes'])


def test_sleeping_at_altitude_adds_a_rest_day(client):
    p = plan(client, destination='194101', origin=None, start='2027-07-12', days=5, mode='flight')
    assert any(d['kind'] == 'rest' for d in p['days'])
    assert 'altitude' in p['signals']['flags']


def test_bad_requests(client):
    assert client.post('/api/plan', json={'destination': '999999', 'start': str(dt.date.today()), 'days': 3}).status_code == 400
    assert client.post('/api/plan', json={'destination': '175131', 'start': '2020-01-01', 'days': 3}).status_code == 400
    assert client.post('/api/plan', json={'destination': '175131', 'start': str(dt.date.today()), 'days': 0}).status_code == 422
