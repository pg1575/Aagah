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
        from .sources import RecordingTransport
        _http = httpx.AsyncClient(timeout=httpx.Timeout(20, connect=10), headers=UA, follow_redirects=True,
                                  transport=RecordingTransport())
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
    d = None
    for attempt in (1, 2):   # one retry: Open-Meteo sometimes times out once and answers a second later
        try:
            r = await http().get(f'{settings.open_meteo_url}/v1/forecast', params=params)
            r.raise_for_status()
            d = r.json()['daily']
            break
        except (httpx.HTTPError, KeyError, ValueError) as e:
            log.warning('forecast failed (try %d): %r', attempt, e)
    if d is None:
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
    out = {'source': 'Open-Meteo (ECMWF, GFS and other models)', 'fetched': dt.datetime.now().isoformat(),
           'days': days}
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
            r = await http().get(f'{settings.open_meteo_url}/v1/elevation',
                                 params={'latitude': ','.join(str(k[0]) for k in chunk),
                                         'longitude': ','.join(str(k[1]) for k in chunk)})
            r.raise_for_status()
            for k, v in zip(chunk, r.json()['elevation']):
                _elev_cache.put(k, v)
        except (httpx.HTTPError, KeyError, ValueError) as e:
            log.warning('elevation failed: %s', e)
            break
    return [_elev_cache.get(k) for k in keys]


# ---------------------------------------------------------------- official warnings (CAP)
CAP = '{urn:oasis:names:tc:emergency:cap:1.2}'
SEVERITY_ORDER = {'Extreme': 4, 'Severe': 3, 'Moderate': 2, 'Minor': 1, 'Unknown': 0}
# How Aagah groups official severities for colour. The official word is always shown as issued, never changed.
LEVEL = {'Extreme': 'high', 'Severe': 'high', 'Moderate': 'medium', 'Minor': 'low'}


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
    cap_id: str = ''                 # the CAP <identifier>, e.g. IN-1796292301714011_11 (references use it)
    msg_type: str = 'Alert'          # CAP msgType: Alert, Update or Cancel
    status: str = 'Actual'           # CAP status: Actual, Exercise, System, Test, Draft
    references: list = field(default_factory=list)   # identifiers of earlier messages this one updates or cancels
    polygons: list = field(default_factory=list)       # list of [(lat, lon), ...]
    _shapes: list = field(default_factory=list, repr=False)

    def public(self, with_shape: bool = False) -> dict:
        d = {k: getattr(self, k) for k in ('id', 'event', 'severity', 'urgency', 'certainty', 'headline',
                                           'description', 'instruction', 'sender', 'area', 'effective', 'expires',
                                           'sent', 'language', 'msg_type', 'references', 'cap_id')}
        d['level'] = LEVEL.get(self.severity, 'unknown')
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


class AlertStore:
    def __init__(self):
        self.alerts: dict[str, Alert] = {}
        self.failed: set[str] = set()
        self.updated: float = 0
        self._lock = asyncio.Lock()

    def replaced(self) -> set[str]:
        """CAP identifiers that a later Update or Cancel refers to: no longer in force as issued."""
        return {r for a in self.alerts.values() if a.msg_type in ('Update', 'Cancel') for r in a.references if r != a.cap_id}

    def active(self) -> list[Alert]:
        gone = self.replaced()
        return sorted((a for a in self.alerts.values()
                       if a.active() and a.status == 'Actual' and a.msg_type != 'Cancel' and (not a.cap_id or a.cap_id not in gone)),
                      key=lambda a: (SEVERITY_ORDER.get(a.severity, 0), a.sent or ''), reverse=True)

    def at(self, lat: float, lon: float) -> list[Alert]:
        return [a for a in self.active() if a.covers(lat, lon)]

    async def refresh(self) -> int:
        async with self._lock:
            try:
                r = await http().get(settings.sachet_feed)
                r.raise_for_status()
            except httpx.HTTPError as e:
                log.warning('SACHET feed failed: %s', e)
                return 0
            ids = parse_feed(r.text)
            new = [i for i in ids if i not in self.alerts and i not in self.failed]
            fresh: list[Alert] = []
            sem = asyncio.Semaphore(4)

            async def load(ident: str):
                async with sem:
                    a = await fetch_alert(ident)
                    if a:
                        self.alerts[ident] = a
                        fresh.append(a)
                    else:
                        self.failed.add(ident)

            await asyncio.gather(*(load(i) for i in new))
            try:
                from . import alertlog
                alertlog.record(fresh, still_listed=set(ids))
            except Exception:  # noqa: BLE001 - the live list must keep working even if the log cannot be written
                log.exception('could not save warnings to the alert log')
            for k in [k for k, a in self.alerts.items() if not a.active()]:
                self.alerts.pop(k, None)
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
    return Alert(id=ident, event=_t(info, 'event'), severity=_t(info, 'severity') or 'Unknown',
                 urgency=_t(info, 'urgency'), certainty=_t(info, 'certainty'), headline=_t(info, 'headline'),
                 description=_t(info, 'description'), instruction=_t(info, 'instruction'),
                 sender=_t(root, 'sender'),
                 area=_t(area, 'areaDesc'), effective=_t(info, 'effective') or _t(info, 'onset') or None,
                 expires=_t(info, 'expires') or None, sent=_t(root, 'sent') or None,
                 language=_t(info, 'language'), cap_id=_t(root, 'identifier'), msg_type=_t(root, 'msgType') or 'Alert',
                 status=_t(root, 'status') or 'Actual', references=parse_references(_t(root, 'references')),
                 polygons=[p for p in polys if len(p) >= 3])


def parse_references(text: str) -> list[str]:
    """CAP references: space-separated 'sender,identifier,sent' triples. Returns the identifiers."""
    out = []
    for triple in text.split():
        parts = triple.split(',')
        if len(parts) >= 2 and parts[1]:
            out.append(parts[1])
    return out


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
        log.info('alert %s failed: %r', ident, e)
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


async def route(a: tuple[float, float], b: tuple[float, float]) -> dict | None:
    key = (round(a[0], 3), round(a[1], 3), round(b[0], 3), round(b[1], 3))
    hit = _route_cache.get(key)
    if hit is not None:
        return hit
    if not settings.live_enabled:
        return None
    url = f'{settings.osrm_url}/route/v1/driving/{a[1]},{a[0]};{b[1]},{b[0]}'
    try:
        r = await http().get(url, params={'overview': 'full', 'geometries': 'geojson', 'steps': 'false'})
        r.raise_for_status()
        j = r.json()
        best = j['routes'][0]
    except (httpx.HTTPError, KeyError, IndexError, ValueError) as e:
        log.warning('route failed: %s', e)
        return None
    out = {'distance_km': round(best['distance'] / 1000, 1), 'duration_h': round(best['duration'] / 3600, 2),
           'coordinates': best['geometry']['coordinates']}
    _route_cache.put(key, out)
    return out
