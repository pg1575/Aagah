"""Registry of the outside data sources Aagah uses, and whether each one has been answering.

Every outgoing request goes through one HTTP client whose transport records the result here, so the health shown to
travellers (and admins) is what actually happened, not a guess. Health is kept in memory: it restarts with the server.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from urllib.parse import urlsplit

import httpx


@dataclass
class Source:
    key: str
    name: str
    hosts: tuple[str, ...]
    used_for: str
    licence: str
    url: str
    official: bool = False
    ok: int = 0
    failed: int = 0
    last_ok: float | None = None
    last_error: str | None = None
    last_error_at: float | None = None
    streak: int = 0                       # failures in a row
    recent: list = field(default_factory=list)   # last 20 results, True/False

    def note(self, good: bool, detail: str | None = None) -> None:
        now = time.time()
        self.recent = (self.recent + [good])[-20:]
        if good:
            self.ok += 1
            self.last_ok = now
            self.streak = 0
        else:
            self.failed += 1
            self.last_error = (detail or 'failed')[:200]
            self.last_error_at = now
            self.streak += 1

    def status(self) -> str:
        if not self.recent:
            return 'not_checked'
        if self.streak >= 3:
            return 'down'
        if self.streak or self.recent.count(False) >= 3:
            return 'degraded'
        return 'ok'

    def public(self) -> dict:
        return {'key': self.key, 'name': self.name, 'used_for': self.used_for, 'licence': self.licence,
                'url': self.url, 'official': self.official, 'status': self.status(), 'requests_ok': self.ok,
                'requests_failed': self.failed, 'last_ok': self.last_ok, 'last_error': self.last_error,
                'last_error_at': self.last_error_at}


REGISTRY: dict[str, Source] = {s.key: s for s in [
    Source('sachet', 'NDMA SACHET (Common Alerting Protocol)', ('sachet.ndma.gov.in',),
           'Official warnings from IMD, CWC, state disaster authorities and others', 'Government of India public feed',
           'https://sachet.ndma.gov.in', official=True),
    Source('open_meteo', 'Open-Meteo forecast', ('api.open-meteo.com',),
           'Daily and hourly forecasts, elevation', 'CC BY 4.0 (free tier is for non-commercial use)',
           'https://open-meteo.com'),
    Source('osrm', 'OSRM routing (OpenStreetMap)', ('router.project-osrm.org',),
           'Road routes and travel times', 'ODbL (OpenStreetMap data); public demo server, fair use',
           'https://project-osrm.org'),
    Source('commons', 'Wikimedia Commons', ('commons.wikimedia.org',),
           'Place photos and their licences (only free licences are shown)', 'Per photo: public domain, CC0, CC BY or CC BY-SA',
           'https://commons.wikimedia.org'),
    Source('openfreemap', 'OpenFreeMap tiles', ('tiles.openfreemap.org',),
           'Background map (loaded by your browser, not checked here)', 'ODbL / OpenMapTiles', 'https://openfreemap.org'),
]}

_BY_HOST = {h: s for s in REGISTRY.values() for h in s.hosts}


def for_url(url: str) -> Source | None:
    return _BY_HOST.get(urlsplit(str(url)).hostname or '')


class RecordingTransport(httpx.AsyncBaseTransport):
    """Wraps the real transport and notes each request's outcome against its source."""

    def __init__(self, inner: httpx.AsyncBaseTransport | None = None):
        self.inner = inner or httpx.AsyncHTTPTransport(retries=0)

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        src = for_url(str(request.url))
        try:
            resp = await self.inner.handle_async_request(request)
        except Exception as e:  # noqa: BLE001 - recorded, then re-raised unchanged
            if src:
                src.note(False, type(e).__name__ + (f': {e}' if str(e) else ''))
            raise
        if src:
            src.note(resp.status_code < 400, None if resp.status_code < 400 else f'HTTP {resp.status_code}')
        return resp

    async def aclose(self) -> None:
        await self.inner.aclose()


def snapshot() -> list[dict]:
    return [s.public() for s in REGISTRY.values()]
