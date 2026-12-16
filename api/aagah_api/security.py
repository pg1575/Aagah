"""Request limits, security headers (CSP, HSTS) and data retention.

Limits are per client IP and in memory (one process). Behind a proxy, run uvicorn with --proxy-headers so the
client IP is the real one (the Dockerfile does). With several instances, put the same limits in the proxy too.
"""
from __future__ import annotations

import asyncio
import base64
import datetime as dt
import hashlib
import logging
import re
import time
from collections import defaultdict, deque

from fastapi import Request
from fastapi.responses import JSONResponse
from sqlalchemy import delete

from .config import settings
from .db import AuditLog, CheckIn, LoginToken, Notification, PhoneCode, SessionRow, now, session

log = logging.getLogger('aagah.security')

# (path prefix, methods, requests, per seconds). First match wins; anything under /api/ gets the last rule.
RULES = [
    ('/api/health', None, 0, 0),                                  # never limited (load balancer checks)
    ('/api/auth/', None, 20, 600),                                # sign-in attempts
    ('/api/sos', None, 20, 600),                                  # the endpoint has its own stricter limit too
    ('/api/', {'POST', 'PATCH', 'DELETE', 'PUT'}, 60, 60),        # changes
    ('/api/', None, 240, 60),                                     # reads
]
_hits: dict[tuple, deque] = defaultdict(deque)
_last_sweep = 0.0


def _client(request: Request) -> str:
    return request.client.host if request.client else '-'


def check(request: Request) -> JSONResponse | None:
    global _last_sweep
    path, method = request.url.path, request.method
    if not path.startswith('/api/'):
        return None
    for i, (prefix, methods, n, per) in enumerate(RULES):
        if path.startswith(prefix) and (methods is None or method in methods):
            if n == 0:
                return None
            t = time.time()
            q = _hits[(i, _client(request))]
            while q and t - q[0] > per:
                q.popleft()
            if len(q) >= n:
                wait = int(per - (t - q[0])) + 1
                return JSONResponse({'message': 'Too many requests. Please wait a moment and try again.'},
                                    status_code=429, headers={'Retry-After': str(wait)})
            q.append(t)
            if t - _last_sweep > 300:                         # forget idle clients
                _last_sweep = t
                for k in [k for k, v in _hits.items() if not v or t - v[-1] > 900]:
                    _hits.pop(k, None)
            return None
    return None


# ---------------------------------------------------------------- headers
_inline_hashes: list[str] | None = None


def _hashes() -> list[str]:
    """CSP hashes of the inline scripts in the built index.html (the theme script that runs before first paint)."""
    global _inline_hashes
    if _inline_hashes is None:
        try:
            html = (settings.web_dist / 'index.html').read_text()
            scripts = re.findall(r'<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>', html, re.S)
            _inline_hashes = ["'sha256-" + base64.b64encode(hashlib.sha256(s.encode()).digest()).decode() + "'"
                              for s in scripts]
        except OSError:
            _inline_hashes = []
    return _inline_hashes


def csp() -> str:
    tiles = 'https://tiles.openfreemap.org'
    return '; '.join([
        "default-src 'self'",
        "script-src 'self' " + ' '.join(_hashes()),
        "style-src 'self' 'unsafe-inline'",                  # React style attributes and MapLibre
        "img-src 'self' data: blob: https:",                 # Commons photos, map sprites, shop product images
        f"connect-src 'self' {tiles}",
        "font-src 'self'",
        "worker-src 'self' blob:",                           # service worker, MapLibre workers
        "manifest-src 'self'",
        "frame-ancestors 'none'",
        "base-uri 'self'",
        "form-action 'self'",
        "object-src 'none'",
    ])


def headers(request: Request, resp) -> None:
    resp.headers.setdefault('X-Frame-Options', 'DENY')
    if settings.secure_cookies:
        resp.headers.setdefault('Strict-Transport-Security', 'max-age=31536000; includeSubDomains')
    ctype = resp.headers.get('content-type', '')
    if ctype.startswith('text/html'):
        resp.headers.setdefault('Content-Security-Policy', csp())


# ---------------------------------------------------------------- retention
KEEP = {'notifications_days': 90, 'closed_checkins_days': 365, 'audit_days': 730}


def retention() -> dict:
    t = now()
    with session() as s:
        n1 = s.execute(delete(Notification).where(Notification.updated < t - dt.timedelta(days=KEEP['notifications_days']))).rowcount
        n2 = s.execute(delete(CheckIn).where(CheckIn.status.in_(('done', 'cancelled', 'alerted')),
                                            CheckIn.created < t - dt.timedelta(days=KEEP['closed_checkins_days']))).rowcount
        n3 = s.execute(delete(AuditLog).where(AuditLog.created < t - dt.timedelta(days=KEEP['audit_days']))).rowcount
        n4 = s.execute(delete(PhoneCode).where(PhoneCode.created < t - dt.timedelta(days=1))).rowcount
        n5 = s.execute(delete(LoginToken).where(LoginToken.created < t - dt.timedelta(days=1))).rowcount
        n6 = s.execute(delete(SessionRow).where(SessionRow.expires < t)).rowcount
    return {'notifications': n1, 'checkins': n2, 'audit': n3, 'phone_codes': n4, 'login_links': n5, 'sessions': n6}


async def retention_loop(stop: asyncio.Event) -> None:
    while not stop.is_set():
        try:
            log.info('retention: %s', await asyncio.to_thread(retention))
        except Exception:  # noqa: BLE001
            log.exception('retention job failed')
        try:
            await asyncio.wait_for(stop.wait(), timeout=86400)
        except asyncio.TimeoutError:
            pass
