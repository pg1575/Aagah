"""Journey risk: stretches, arrival-time forecast findings, official warnings kept with their own severity,
the worst stretch decides the trip, and no route is ever called safe."""
import datetime as dt
import json
from pathlib import Path

import pytest

from aagah_api import journey, live

FIX = Path(__file__).parent / 'fixtures'


@pytest.fixture
def fake_sources(monkeypatch):
    osrm = json.loads((FIX / 'osrm_delhi_manali.json').read_text())['routes'][0]
    route = {'distance_km': round(osrm['distance'] / 1000, 1), 'duration_h': osrm['duration'] / 3600,
             'coordinates': osrm['geometry']['coordinates']}

    async def routes(a, b):
        return [route]

    async def hourly(points):
        # dense fog at every point in the morning, clear later
        out = []
        for _ in points:
            hours = {}
            day = dt.date.today() + dt.timedelta(days=1)
            for h in range(24):
                hours[f'{day}T{h:02d}:00'] = {'temperature_2m': 12, 'precipitation': 0, 'precipitation_probability': 0,
                                              'weather_code': 45 if h < 10 else 1, 'visibility': 90 if h < 10 else 20000,
                                              'wind_gusts_10m': 10, 'snowfall': 0}
            out.append({'hours': hours, 'issued': '2026-12-16T23:00'})
        return out

    async def elevations(points):
        return [300.0 for _ in points]

    monkeypatch.setattr(journey, 'routes', routes)
    monkeypatch.setattr(journey, 'hourly', hourly)
    monkeypatch.setattr(live, 'elevations', elevations)
    return route


def test_forecast_rules():
    f = journey._forecast_findings({'rain3': 20, 'visibility': 150, 'wind_gusts_10m': 50, 'weather_code': 96,
                                    'snowfall': 0, 'temperature_2m': 10}, hill=False)
    kinds = {(k, lv) for lv, k, _ in f}
    assert ('rain', 'high') in kinds and ('fog', 'high') in kinds and ('wind', 'medium') in kinds and ('thunder', 'high') in kinds
    assert journey._forecast_findings({'rain3': 0, 'visibility': 20000, 'wind_gusts_10m': 5, 'weather_code': 0,
                                       'snowfall': 0, 'temperature_2m': 25}, hill=False) == []


def test_journey_stretches_with_arrival_time_forecast(client, fake_sources):
    day = (dt.date.today() + dt.timedelta(days=1)).isoformat()
    r = client.post('/api/journey', json={'origin': '110001', 'destination': '175131|Manali', 'date': day, 'depart': '06:00'})
    assert r.status_code == 200, r.text
    o = r.json()['options'][0]
    s = o['stretches']
    assert 6 <= len(s) <= 24 and s[0]['from_km'] == 0
    assert s[-1]['place'].startswith('Manali')
    first, last = s[0], s[-1]
    assert first['level'] == 'high' and any(f['kind'] == 'fog' for f in first['findings'])   # 07:00, fog
    assert not any(f['kind'] == 'fog' for f in last['findings'])                           # afternoon, clear
    assert o['level'] == 'high'                                                            # worst stretch, not average
    assert all('source' in f and f['source'] for x in s for f in x['findings'])
    assert any('not verified' in x for x in r.json()['not_checked'])
    assert any(st['kind'] == 'fuel' for st in o['stops']) and any(st['kind'] == 'hospital' for st in o['stops'])


def test_official_severity_is_kept(client, fake_sources, monkeypatch):
    class A:
        id, severity, headline, event, sender, expires = 'x1', 'Moderate', 'Dense fog likely', 'Fog', 'Haryana-SDMA', None
    monkeypatch.setattr(live.STORE, 'at', lambda lat, lon: [A] if lat < 29.5 else [])
    day = (dt.date.today() + dt.timedelta(days=1)).isoformat()
    s = client.post('/api/journey', json={'origin': '110001', 'destination': '175131|Manali', 'date': day,
                                          'depart': '13:00'}).json()['options'][0]['stretches']
    w = [f for x in s for f in x['findings'] if f['kind'] == 'warning']
    assert w and all(f['official_severity'] == 'Moderate' and 'Haryana-SDMA' in f['source'] for f in w)


def test_journey_refuses_bad_input(client, fake_sources):
    day = (dt.date.today() + dt.timedelta(days=1)).isoformat()
    assert client.post('/api/journey', json={'origin': '110001', 'destination': '110001', 'date': day}).status_code == 400
    past = (dt.date.today() - dt.timedelta(days=2)).isoformat()
    assert client.post('/api/journey', json={'origin': '110001', 'destination': '175131', 'date': past}).status_code == 400
    assert client.post('/api/journey', json={'origin': 'nowhere', 'destination': '175131', 'date': day}).status_code == 404


def test_journey_without_routing(client, monkeypatch):
    async def none(a, b):
        return []
    monkeypatch.setattr(journey, 'routes', none)
    day = (dt.date.today() + dt.timedelta(days=1)).isoformat()
    r = client.post('/api/journey', json={'origin': '110001', 'destination': '175131', 'date': day})
    assert r.status_code == 503 and 'not available' in r.json()['message']
