"""Live data: 16-day forecasts (Open-Meteo), official warnings (NDMA SACHET, CAP), elevation, road routes (OSRM).

Everything is cached in memory. Official warnings refresh in the background every 10 minutes.
"""
from __future__ import annotations

import asyncio
import datetime as dt
import html
import logging
import re
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

import httpx
from shapely.geometry import Point, Polygon
from shapely.prepared import prep

from .config import settings

log = logging.getLogger('aagah.live')
UA = {'User-Agent': 'Aagah/0.1 (safety-first travel planner for India)'}
_http: httpx.AsyncClient | None = None


def http() -> httpx.AsyncClient:
    global _http
    if _http is None or _http.is_closed:
        _http = httpx.AsyncClient(timeout=httpx.Timeout(20, connect=10), headers=UA, follow_redirects=True)
    return _http


class _TTL:
    def __init__(self, seconds: float, size: int = 2000):
        self.seconds, self.size, self.data = seconds, size, {}

    def get(self, key):
        v = self.data.get(key)
        if v and time.time() - v[0] < self.seconds:
            return v[1]
        return None

    def put(self, key, value):
        if len(self.data) >= self.size:
            for k in sorted(self.data, key=lambda k: self.data[k][0])[: self.size // 4]:
                self.data.pop(k, None)
        self.data[key] = (time.time(), value)


# ---------------------------------------------------------------- source health
@dataclass
class SourceHealth:
    """What we know about one outside source: when it last worked and last failed. Shown to travellers (so stale
    data is never presented as current) and to operators."""
    key: str
    name: str
    data: str
    stale_after_s: int                      # older than this, the last good data counts as stale
    last_ok: float = 0
    last_error: float = 0
    error: str = ''
    failures: int = 0                       # consecutive failures
    calls: int = 0
    errors_total: int = 0

    def ok(self) -> None:
        self.last_ok, self.failures, self.calls = time.time(), 0, self.calls + 1

    def fail(self, e: BaseException | str) -> None:
        self.last_error, self.failures = time.time(), self.failures + 1
        self.calls, self.errors_total = self.calls + 1, self.errors_total + 1
        self.error = e if isinstance(e, str) else (f'{type(e).__name__}: {e}' if str(e) else type(e).__name__)

    @property
    def status(self) -> str:
        if not self.last_ok and not self.last_error:
            return 'unknown'
        if self.failures >= 3 or (self.last_ok == 0 and self.failures):
            return 'down'
        if self.failures or time.time() - self.last_ok > self.stale_after_s:
            return 'degraded'
        return 'ok'

    def public(self) -> dict:
        iso = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc).isoformat() if t else None  # noqa: E731
        return {'key': self.key, 'name': self.name, 'data': self.data, 'status': self.status,
                'last_ok': iso(self.last_ok), 'last_error': iso(self.last_error), 'failures': self.failures}


SOURCES: dict[str, SourceHealth] = {h.key: h for h in [
    SourceHealth('sachet', 'NDMA SACHET (CAP)', 'Official warnings from IMD, CWC, SDMAs and others', 30 * 60),
    SourceHealth('open_meteo', 'Open-Meteo forecast', '16-day and hourly weather forecasts', 3 * 3600),
    SourceHealth('elevation', 'Open-Meteo elevation', 'Height of points along routes', 7 * 86400),
    SourceHealth('osrm', 'OSRM (OpenStreetMap)', 'Road routes and driving times', 6 * 3600),
]}


async def _get(source: str, url: str, params: dict | None = None, tries: int = 2) -> httpx.Response:
    """GET with one quick retry for network errors and 5xx; records the outcome in SOURCES."""
    h = SOURCES[source]
    last: BaseException | None = None
    for attempt in range(tries):
        try:
            r = await http().get(url, params=params)
            if r.status_code >= 500 and attempt + 1 < tries:
                await asyncio.sleep(0.6)
                continue
            r.raise_for_status()
            h.ok()
            return r
        except httpx.HTTPStatusError as e:
            last = e
            if e.response.status_code < 500:
                break
        except httpx.HTTPError as e:
            last = e
            if attempt + 1 < tries:
                await asyncio.sleep(0.6)
    h.fail(last or 'failed')
    raise last if last else httpx.HTTPError('failed')


# ---------------------------------------------------------------- forecast
WMO = {0: 'Clear', 1: 'Mostly clear', 2: 'Partly cloudy', 3: 'Cloudy', 45: 'Fog', 48: 'Freezing fog',
       51: 'Light drizzle', 53: 'Drizzle', 55: 'Heavy drizzle', 56: 'Freezing drizzle', 57: 'Freezing drizzle',
       61: 'Light rain', 63: 'Rain', 65: 'Heavy rain', 66: 'Freezing rain', 67: 'Freezing rain', 71: 'Light snow',
       73: 'Snow', 75: 'Heavy snow', 77: 'Snow grains', 80: 'Light showers', 81: 'Showers', 82: 'Violent showers',
       85: 'Snow showers', 86: 'Heavy snow showers', 95: 'Thunderstorm', 96: 'Thunderstorm with hail',
       99: 'Thunderstorm with heavy hail'}
_forecast_cache = _TTL(3600)


def _day_flags(rain, tmax, tmin, gust, uv, code) -> list[str]:
    f = []
    if rain is not None and rain >= 115.6:
        f.append('very_heavy_rain')
    elif rain is not None and rain >= 64.5:
        f.append('heavy_rain')
    if tmax is not None and tmax >= 40:
        f.append('heat')
    if tmin is not None and tmin <= 5:
        f.append('cold')
    if gust is not None and gust >= 60:
        f.append('wind')
    if code in (95, 96, 99):
        f.append('thunder')
    if code in (71, 73, 75, 77, 85, 86):
        f.append('snow')
    if uv is not None and uv >= 8:
        f.append('uv')
    return f


async def forecast(lat: float, lon: float) -> dict | None:
    key = (round(lat, 2), round(lon, 2))
    hit = _forecast_cache.get(key)
    if hit is not None:
        return hit
    if not settings.live_enabled:
        return None
    params = {'latitude': key[0], 'longitude': key[1], 'timezone': 'Asia/Kolkata', 'forecast_days': 16,
              'daily': 'weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,'
                       'precipitation_probability_max,wind_gusts_10m_max,uv_index_max'}
    try:
        r = await _get('open_meteo', f'{settings.open_meteo_url}/v1/forecast', params)
        d = r.json()['daily']
    except (httpx.HTTPError, KeyError, ValueError) as e:
        log.warning('forecast failed: %r', e)
        return None
    days = []
    for i, day in enumerate(d['time']):
        code = d['weather_code'][i]
        row = {'date': day, 'code': code, 'label': WMO.get(code, 'Mixed'), 'tmax': d['temperature_2m_max'][i],
               'tmin': d['temperature_2m_min'][i], 'rain_mm': d['precipitation_sum'][i],
               'rain_chance': d['precipitation_probability_max'][i], 'gust_kmh': d['wind_gusts_10m_max'][i],
               'uv': d['uv_index_max'][i]}
        row['flags'] = _day_flags(row['rain_mm'], row['tmax'], row['tmin'], row['gust_kmh'], row['uv'], code)
        days.append(row)
    out = {'source': 'Open-Meteo (ECMWF, GFS and other models)',
           'fetched': dt.datetime.now(dt.timezone.utc).isoformat(), 'days': days}
    _forecast_cache.put(key, out)
    return out


# ---------------------------------------------------------------- elevation
_elev_cache = _TTL(30 * 86400, size=50000)


async def elevations(points: list[tuple[float, float]]) -> list[float | None]:
    keys = [(round(a, 3), round(b, 3)) for a, b in points]
    todo = [k for k in dict.fromkeys(keys) if _elev_cache.get(k) is None]
    for i in range(0, len(todo), 100):
        chunk = todo[i:i + 100]
        try:
            r = await _get('elevation', f'{settings.open_meteo_url}/v1/elevation',
                           {'latitude': ','.join(str(k[0]) for k in chunk),
                            'longitude': ','.join(str(k[1]) for k in chunk)})
            for k, v in zip(chunk, r.json()['elevation']):
                _elev_cache.put(k, v)
        except (httpx.HTTPError, KeyError, ValueError) as e:
            log.warning('elevation failed: %s', e)
            break
    return [_elev_cache.get(k) for k in keys]


# ---------------------------------------------------------------- official warnings (CAP)
CAP = '{urn:oasis:names:tc:emergency:cap:1.2}'
SEVERITY_ORDER = {'Extreme': 4, 'Severe': 3, 'Moderate': 2, 'Minor': 1, 'Unknown': 0}


@dataclass
class Alert:
    id: str
    event: str
    severity: str
    urgency: str
    certainty: str
    headline: str
    description: str
    instruction: str
    sender: str
    area: str
    effective: str | None
    expires: str | None
    sent: str | None
    language: str
    polygons: list = field(default_factory=list)       # list of [(lat, lon), ...]
    _shapes: list = field(default_factory=list, repr=False)
    cap_id: str = ''                                   # the CAP identifier, e.g. IN-1797424741323013_13
    msg_type: str = 'Alert'                            # Alert, Update or Cancel
    status: str = 'Actual'                             # CAP status; Test and Exercise messages are never shown
    category: str = ''
    references: list = field(default_factory=list)     # feed ids of the messages this one updates or cancels
    retrieved: str = ''                                # when Aagah fetched it (UTC)
    cancelled: str | None = None                       # set when a Cancel message for it arrives
    has_geometry: bool = False

    def public(self, with_shape: bool = False) -> dict:
        d = {k: getattr(self, k) for k in ('id', 'event', 'severity', 'urgency', 'certainty', 'headline',
                                           'description', 'instruction', 'sender', 'area', 'effective', 'expires',
                                           'sent', 'language', 'msg_type', 'category', 'retrieved', 'cancelled',
                                           'has_geometry')}
        d['source'] = 'NDMA SACHET'
        d['official_severity'] = self.severity         # never changed by Aagah
        if with_shape:
            d['polygons'] = [[[round(lon, 4), round(lat, 4)] for lat, lon in ring[:: max(1, len(ring) // 300)]]
                             for ring in self.polygons]
        return d

    def active(self, now: dt.datetime | None = None) -> bool:
        if not self.expires:
            return True
        try:
            return dt.datetime.fromisoformat(self.expires) > (now or dt.datetime.now(dt.timezone.utc))
        except ValueError:
            return True

    def covers(self, lat: float, lon: float) -> bool:
        p = Point(lon, lat)
        return any(s.contains(p) for s in self._shapes)

    def window(self) -> tuple[dt.datetime | None, dt.datetime | None]:
        def parse(x):
            try:
                return dt.datetime.fromisoformat(x) if x else None
            except ValueError:
                return None
        return parse(self.effective), parse(self.expires)

    def overlaps(self, start: dt.datetime, end: dt.datetime) -> bool:
        """Is the warning valid at any time between start and end? Unknown bounds count as open."""
        a, b = self.window()
        return (a is None or a <= end) and (b is None or b >= start)


def _group_key(a: 'Alert') -> tuple:
    return (a.sender, a.event.strip().lower(), a.expires or '')


def collapse(alerts: list['Alert']) -> list['Alert']:
    """SACHET often re-sends a warning (same issuer, hazard and expiry) with a slightly different area list.
    For one place, show only the latest of those; different issuers or hazards are all kept."""
    best: dict[tuple, Alert] = {}
    for a in alerts:
        k = _group_key(a)
        if k not in best or (a.sent or '') > (best[k].sent or ''):
            best[k] = a
    keep = {id(a) for a in best.values()}
    return [a for a in alerts if id(a) in keep]


class AlertStore:
    def __init__(self):
        self.alerts: dict[str, Alert] = {}
        self.cancelled: dict[str, Alert] = {}
        self.failed: set[str] = set()
        self.updated: float = 0
        self._lock = asyncio.Lock()

    def active(self) -> list[Alert]:
        return sorted((a for a in self.alerts.values() if a.active() and not a.cancelled),
                      key=lambda a: (SEVERITY_ORDER.get(a.severity, 0), a.sent or ''), reverse=True)

    def at(self, lat: float, lon: float) -> list[Alert]:
        return collapse([a for a in self.active() if a.covers(lat, lon)])

    def freshness(self) -> dict:
        """How far to trust the warning list. 'stale' means an empty list must not be read as 'no warnings'."""
        h = SOURCES['sachet']
        age = time.time() - self.updated if self.updated else None
        stale = self.updated == 0 or (age is not None and age > h.stale_after_s) or h.failures > 0
        return {'updated': self.updated, 'stale': stale, 'source_status': h.status,
                'last_error': h.public()['last_error']}

    def add(self, a: Alert) -> None:
        if a.status.lower() not in ('actual', ''):     # Test, Exercise, System, Draft
            return
        if a.msg_type.lower() == 'cancel':
            stamp = a.sent or dt.datetime.now(dt.timezone.utc).isoformat()
            for ref in a.references:
                old = self.alerts.pop(ref, None)
                if old:
                    old.cancelled = stamp
                    self.cancelled[ref] = old
            return
        self.alerts[a.id] = a

    async def refresh(self) -> int:
        async with self._lock:
            try:
                r = await _get('sachet', settings.sachet_feed)
            except httpx.HTTPError as e:
                log.warning('SACHET feed failed: %r', e)
                return 0
            ids = parse_feed(r.text)
            new = [i for i in ids if i not in self.alerts and i not in self.failed]
            sem = asyncio.Semaphore(4)

            async def load(ident: str):
                async with sem:
                    a = await fetch_alert(ident)
                    if a:
                        self.add(a)
                    else:
                        self.failed.add(ident)

            await asyncio.gather(*(load(i) for i in new))
            for k in [k for k, a in self.alerts.items() if not a.active()]:
                self.alerts.pop(k, None)
            for k in [k for k, a in self.cancelled.items() if not a.active()]:
                self.cancelled.pop(k, None)
            self.updated = time.time()
            return len(new)


STORE = AlertStore()
_FEED_ID = re.compile(r'FetchXMLFile\?identifier=(\d+)')


def parse_feed(text: str) -> list[str]:
    return list(dict.fromkeys(_FEED_ID.findall(text)))


def _t(el, name):
    x = el.find(CAP + name) if el is not None else None
    return html.unescape(x.text.strip()) if x is not None and x.text else ''


def parse_cap(xml_text: str, ident: str) -> Alert | None:
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return None
    infos = root.findall(CAP + 'info')
    if not infos:
        return None
    info = next((i for i in infos if _t(i, 'language').lower().startswith('en')), infos[0])
    area = info.find(CAP + 'area')
    polys = []
    if area is not None:
        for p in area.findall(CAP + 'polygon'):
            polys.append(_parse_ring(p.text or ''))
    refs = [m.group(1) for m in re.finditer(r'IN-(\d+)_\d+', _t(root, 'references'))]
    return Alert(id=ident, cap_id=_t(root, 'identifier'), msg_type=_t(root, 'msgType') or 'Alert',
                 status=_t(root, 'status') or 'Actual', category=_t(info, 'category'),
                 references=[x for x in refs if x != ident],
                 retrieved=dt.datetime.now(dt.timezone.utc).isoformat(),
                 event=_t(info, 'event'), severity=_t(info, 'severity') or 'Unknown',
                 urgency=_t(info, 'urgency'), certainty=_t(info, 'certainty'), headline=_t(info, 'headline'),
                 description=_t(info, 'description'), instruction=_t(info, 'instruction'),
                 sender=_t(root, 'sender'),
                 area=_t(area, 'areaDesc'), effective=_t(info, 'effective') or _t(info, 'onset') or None,
                 expires=_t(info, 'expires') or None, sent=_t(root, 'sent') or None,
                 language=_t(info, 'language'), polygons=[p for p in polys if len(p) >= 3])


def _parse_ring(text: str) -> list[tuple[float, float]]:
    pts = []
    for pair in text.split():
        try:
            a, b = pair.split(',')[:2]
            pts.append((float(a), float(b)))
        except ValueError:
            continue
    return pts


def parse_polygon_file(xml_text: str) -> list[list[tuple[float, float]]]:
    return [r for r in (_parse_ring(m) for m in re.findall(r'<polygon>(.*?)</polygon>', xml_text, re.S)) if len(r) >= 3]


async def fetch_alert(ident: str) -> Alert | None:
    base = settings.sachet_feed.split('/rss/')[0]
    try:
        r = await http().get(f'{base}/FetchXMLFile', params={'identifier': ident})
        r.raise_for_status()
        a = parse_cap(r.text, ident)
        if a is None:
            return None
        if not a.polygons:
            p = await http().get(f'{base}/FetchPolygonXMLFile', params={'identifier': ident})
            if p.status_code == 200:
                a.polygons = parse_polygon_file(p.text)
    except httpx.HTTPError as e:
        log.info('alert %s failed: %s', ident, e)
        return None
    shapes = []
    for ring in a.polygons:
        try:
            poly = Polygon([(lon, lat) for lat, lon in ring]).buffer(0)
            if not poly.is_empty:
                shapes.append(prep(poly))
        except (ValueError, TypeError):
            continue
    a._shapes = shapes
    a.has_geometry = bool(shapes)
    return a


async def alerts_loop(stop: asyncio.Event) -> None:
    while not stop.is_set():
        try:
            n = await STORE.refresh()
            log.info('warnings refreshed: %d new, %d active', n, len(STORE.active()))
        except Exception:  # noqa: BLE001 - never let the loop die
            log.exception('warnings refresh failed')
        try:
            await asyncio.wait_for(stop.wait(), timeout=600)
        except asyncio.TimeoutError:
            pass


# ---------------------------------------------------------------- road route
_route_cache = _TTL(6 * 3600)


async def routes(a: tuple[float, float], b: tuple[float, float], alternatives: bool = True) -> list[dict]:
    """Road routes from OSRM, fastest first; up to two alternatives where OSRM finds them."""
    key = (round(a[0], 3), round(a[1], 3), round(b[0], 3), round(b[1], 3), alternatives)
    hit = _route_cache.get(key)
    if hit is not None:
        return hit
    if not settings.live_enabled:
        return []
    url = f'{settings.osrm_url}/route/v1/driving/{a[1]},{a[0]};{b[1]},{b[0]}'
    params = {'overview': 'full', 'geometries': 'geojson', 'steps': 'false'}
    if alternatives:
        params['alternatives'] = '2'
    try:
        r = await _get('osrm', url, params)
        found = r.json()['routes']
    except (httpx.HTTPError, KeyError, IndexError, ValueError) as e:
        log.warning('route failed: %r', e)
        return []
    out = [{'distance_km': round(x['distance'] / 1000, 1), 'duration_h': round(x['duration'] / 3600, 2),
            'coordinates': x['geometry']['coordinates']} for x in found]
    _route_cache.put(key, out)
    return out


async def route(a: tuple[float, float], b: tuple[float, float]) -> dict | None:
    found = await routes(a, b, alternatives=False)
    return found[0] if found else None


# ---------------------------------------------------------------- hourly forecast at points (journeys)
_hourly_cache = _TTL(1800, size=5000)
HOURLY = 'weather_code,temperature_2m,precipitation,visibility,wind_gusts_10m,snowfall'


async def hourly(points: list[tuple[float, float]]) -> list[dict | None]:
    """Hourly forecast (16 days) and sunrise/sunset for several points in one Open-Meteo call per 50 points.
    Each result: {'time': [...local ISO hours...], <var>: [...], 'sunrise': [...], 'sunset': [...]} or None."""
    keys = [(round(a, 2), round(b, 2)) for a, b in points]
    todo = [k for k in dict.fromkeys(keys) if _hourly_cache.get(k) is None]
    if todo and settings.live_enabled:
        for i in range(0, len(todo), 50):
            chunk = todo[i:i + 50]
            try:
                r = await _get('open_meteo', f'{settings.open_meteo_url}/v1/forecast', {
                    'latitude': ','.join(str(k[0]) for k in chunk), 'longitude': ','.join(str(k[1]) for k in chunk),
                    'hourly': HOURLY, 'daily': 'sunrise,sunset', 'timezone': 'Asia/Kolkata', 'forecast_days': 16})
                j = r.json()
                j = j if isinstance(j, list) else [j]
                fetched = dt.datetime.now(dt.timezone.utc).isoformat()
                for k, one in zip(chunk, j):
                    _hourly_cache.put(k, {**one['hourly'], 'sunrise': one['daily']['sunrise'],
                                          'sunset': one['daily']['sunset'], 'fetched': fetched})
            except (httpx.HTTPError, KeyError, ValueError, TypeError) as e:
                log.warning('hourly forecast failed: %r', e)
                break
    return [_hourly_cache.get(k) for k in keys]
