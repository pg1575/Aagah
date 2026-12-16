"""Test setup: a throwaway user database, no background jobs, live services replaced by recorded responses."""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
import pytest

HERE = Path(__file__).resolve().parent
FIX = HERE / 'fixtures'
ROOT = HERE.parent.parent
_tmp = tempfile.mkdtemp(prefix='aagah-test-')
os.environ['AAGAH_DATABASE_URL'] = f'sqlite:///{_tmp}/user.sqlite'
os.environ['AAGAH_JOBS'] = '0'
os.environ['AAGAH_DEV'] = '1'
os.environ['AAGAH_BASE_URL'] = 'http://localhost:8000'
os.environ['AAGAH_WEB_DIST'] = f'{_tmp}/no-web'
sys.path.insert(0, str(HERE.parent))


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


STUB_PORT = _free_port()
os.environ['INSTAMART_MCP_URL'] = f'http://127.0.0.1:{STUB_PORT}/im'

from aagah_api import live, mailer, planner, security  # noqa: E402
from aagah_api.main import app  # noqa: E402


class _Hourly:
    """Test fixture, not real weather: a calm 16-day hourly series from today, with optional fog hours."""
    def reset(self):
        self.fog_hours = set()      # local hour-of-day values with dense fog (visibility 80 m)
        self.missing = False

    def series(self):
        import datetime as dt
        if self.missing:
            return None
        day0 = dt.date.today()
        times, vis = [], []
        for d in range(16):
            for h in range(24):
                times.append(f'{day0 + dt.timedelta(days=d)}T{h:02d}:00')
                vis.append(80.0 if h in self.fog_hours else 20000.0)
        n = len(times)
        return {'time': times, 'visibility': vis, 'precipitation': [0.0] * n, 'temperature_2m': [15.0] * n,
                'wind_gusts_10m': [10.0] * n, 'snowfall': [0.0] * n, 'weather_code': [1] * n,
                'sunrise': [f'{day0 + dt.timedelta(days=d)}T06:45' for d in range(16)],
                'sunset': [f'{day0 + dt.timedelta(days=d)}T17:40' for d in range(16)], 'fetched': 'test fixture'}


HOURLY_FAKE = _Hourly()


@pytest.fixture(autouse=True)
def recorded_live(monkeypatch):
    """Forecast, routes and elevations come from files recorded from the real services."""
    fc = json.loads((FIX / 'openmeteo_manali.json').read_text())['daily']

    async def forecast(lat, lon):
        days = []
        for i, d in enumerate(fc['time']):
            row = {'date': d, 'code': fc['weather_code'][i], 'label': live.WMO.get(fc['weather_code'][i], 'Mixed'),
                   'tmax': fc['temperature_2m_max'][i], 'tmin': fc['temperature_2m_min'][i],
                   'rain_mm': fc['precipitation_sum'][i], 'rain_chance': fc['precipitation_probability_max'][i],
                   'gust_kmh': fc['wind_gusts_10m_max'][i], 'uv': fc['uv_index_max'][i]}
            row['flags'] = live._day_flags(row['rain_mm'], row['tmax'], row['tmin'], row['gust_kmh'], row['uv'], row['code'])
            days.append(row)
        return {'source': 'recorded', 'fetched': 'test', 'days': days}

    osrm = json.loads((FIX / 'osrm_delhi_manali.json').read_text())['routes'][0]

    async def route(a, b):
        return {'distance_km': round(osrm['distance'] / 1000, 1), 'duration_h': round(osrm['duration'] / 3600, 2),
                'coordinates': osrm['geometry']['coordinates']}

    async def routes(a, b, alternatives=True):
        return [await route(a, b)]

    async def hourly(points):
        return [HOURLY_FAKE.series() for _ in points]

    async def elevations(points):
        # rises from the plains to about 2,000 m over the last third of the route
        n = len(points)
        return [200 if i < n * 0.66 else 200 + (i - n * 0.66) / (n * 0.34) * 1800 for i in range(n)]

    monkeypatch.setattr(live, 'forecast', forecast)
    monkeypatch.setattr(live, 'route', route)
    monkeypatch.setattr(live, 'routes', routes)
    monkeypatch.setattr(live, 'hourly', hourly)
    monkeypatch.setattr(live, 'elevations', elevations)
    HOURLY_FAKE.reset()
    live.STORE.alerts.clear()
    live.STORE.updated = time.time()
    mailer.OUTBOX.clear()
    security._hits.clear()            # each test starts with fresh request limits
    yield


@pytest.fixture
def client():
    from fastapi.testclient import TestClient
    with TestClient(app, base_url='http://localhost:8000') as c:
        yield c


@pytest.fixture
def signed_in(client):
    r = client.post('/api/auth/email', json={'email': f'user{time.time_ns()}@example.com', 'next': '/trips'})
    assert r.status_code == 200
    link = r.json()['dev_link']
    r = client.get(link.replace('http://localhost:8000', ''), follow_redirects=False)
    assert r.status_code == 303 and 'aagah_session' in r.cookies
    return client


@pytest.fixture(scope='session')
def instamart_stub():
    proc = subprocess.Popen([sys.executable, '-m', 'stub_server.instamart_stub'], cwd=ROOT,
                            env={**os.environ, 'STUB_PORT': str(STUB_PORT)}, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)
    base = f'http://127.0.0.1:{STUB_PORT}'
    for _ in range(100):
        try:
            httpx.get(f'{base}/.well-known/oauth-authorization-server', timeout=1)
            break
        except httpx.HTTPError:
            time.sleep(0.2)
    yield base
    proc.terminate()
    proc.wait(5)
