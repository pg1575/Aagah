"""Web push: tell travellers when an official warning covers their destination or route."""
from __future__ import annotations

import asyncio
import base64
import datetime as dt
import json
import logging
from functools import lru_cache
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from py_vapid import Vapid
from pywebpush import WebPushException, webpush
from sqlalchemy import select

from . import live
from .auth import require_user
from .config import PKG, settings
from .db import PushSub, Trip, User, session
from .trips import record_alert

router = APIRouter(prefix='/api')
log = logging.getLogger('aagah.push')
KEY_FILE = PKG.parent / 'vapid_private.pem'


@lru_cache(maxsize=1)
def vapid() -> tuple[Vapid, str]:
    if settings.vapid_private_key:
        key = settings.vapid_private_key.replace('\\n', '\n').strip()
        v = Vapid.from_pem(key.encode()) if key.startswith('-----BEGIN') else Vapid.from_string(key)
    elif KEY_FILE.exists():
        v = Vapid.from_file(str(KEY_FILE))
    else:   # development: make a key pair once and keep it next to the code
        v = Vapid()
        v.generate_keys()
        KEY_FILE.write_bytes(v.private_pem())
    raw = v.public_key.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return v, base64.urlsafe_b64encode(raw).rstrip(b'=').decode()


@router.get('/push/key')
def public_key():
    return {'key': vapid()[1]}


class SubIn(BaseModel):
    endpoint: str
    keys: dict


@router.post('/push/subscribe')
def subscribe(body: SubIn, user: User = Depends(require_user)):
    if not body.endpoint.startswith('https://'):
        raise HTTPException(400, 'Invalid push endpoint.')
    with session() as s:
        row = s.scalar(select(PushSub).where(PushSub.endpoint == body.endpoint))
        if row is None:
            s.add(PushSub(user_id=user.id, endpoint=body.endpoint, keys=body.keys))
        else:
            row.user_id, row.keys = user.id, body.keys
    return {'subscribed': True}


@router.post('/push/unsubscribe')
def unsubscribe(body: SubIn, user: User = Depends(require_user)):
    with session() as s:
        row = s.scalar(select(PushSub).where(PushSub.endpoint == body.endpoint, PushSub.user_id == user.id))
        if row:
            s.delete(row)
    return {'subscribed': False}


def _send(sub: PushSub, payload: dict) -> bool:
    try:
        webpush(subscription_info={'endpoint': sub.endpoint, 'keys': sub.keys}, data=json.dumps(payload),
                vapid_private_key=vapid()[0], vapid_claims={'sub': settings.vapid_contact}, ttl=6 * 3600)
        return True
    except WebPushException as e:
        status = getattr(e.response, 'status_code', None)
        if status in (404, 410):          # subscription gone
            with session() as s:
                row = s.get(PushSub, sub.id)
                if row:
                    s.delete(row)
        log.info('push failed (%s): %s', status, e)
        return False


async def notify_user(user_id: int, payload: dict, purpose: str = 'push', key: str | None = None) -> int:
    """Push to every device of a user; each attempt is logged. Returns how many push services accepted it."""
    from . import notify
    with session() as s:
        subs = list(s.scalars(select(PushSub).where(PushSub.user_id == user_id)))
    sent = 0
    for sub in subs:
        k = f'{key}:{sub.id}' if key else None
        if k and notify.already_done(k):
            continue
        ok = await asyncio.to_thread(_send, sub, payload)
        sent += ok
        if k:
            notify.record_push(user_id, purpose, sub.endpoint, k, bool(ok),
                               'push service accepted' if ok else 'push service refused or subscription gone')
    return sent


@router.post('/push/test')
async def push_test(user: User = Depends(require_user)):
    n = await notify_user(user.id, {'title': 'Aagah alerts are on',
                                    'body': 'You will hear from us when an official warning covers your trip.',
                                    'url': '/trips'})
    return {'sent': n}


def _trip_points(t: Trip) -> list[tuple[float, float]]:
    pts = [(t.lat, t.lon)]
    route = (t.plan or {}).get('route') or {}
    pts += [(p['lat'], p['lon']) for p in route.get('samples', [])[::3]]
    return pts


async def match_alerts() -> int:
    """Record and push every active warning that covers an upcoming or ongoing trip."""
    today = dt.date.today()
    sent = 0
    pending: list[tuple[int, int, dict]] = []
    with session() as s:
        trips = s.scalars(select(Trip).where(Trip.end >= today, Trip.start <= today + dt.timedelta(days=10))).all()
        from .auth import in_quiet_hours, prefs_of
        ist = dt.timezone(dt.timedelta(hours=5, minutes=30))
        for t in trips:
            p = prefs_of(s.get(User, t.user_id))
            t0 = dt.datetime.combine(t.start, dt.time(0), tzinfo=ist)
            t1 = dt.datetime.combine(t.end, dt.time(23, 59), tzinfo=ist)
            hits = {}
            for lat, lon in _trip_points(t):
                for a in live.STORE.at(lat, lon):
                    if a.overlaps(t0, t1):          # only warnings valid while the trip is on
                        hits[a.id] = a
            on_route = {a.id for lat, lon in _trip_points(t)[1:] for a in live.STORE.at(lat, lon)}
            for a in live.collapse(list(hits.values())):
                urgent = a.severity in ('Severe', 'Extreme')
                if not p['trip_warnings'] and not urgent:
                    continue                        # turned off (Severe and Extreme still come through)
                if in_quiet_hours(p) and not urgent:
                    continue                        # held back: matched again after quiet hours if still in force
                if record_alert(s, t, a):
                    where = 'part of your planned route' if a.id in on_route and not a.covers(t.lat, t.lon) \
                        else 'your destination'
                    pending.append((t.user_id, t.id, {
                        'title': f'{a.event or "Official warning"} ({a.severity}): {t.title}',
                        'body': f'An official warning now covers {where}. Review your journey before you go. '
                                f'{a.headline or a.description[:160]}',
                        'url': f'/trips/{t.id}', 'alert_id': a.id}))
    for uid, tid, payload in pending:
        sent += await notify_user(uid, payload, 'trip_warning', f"trip_warning:{tid}:{payload['alert_id']}")
    return len(pending)


async def alerts_push_loop(stop: asyncio.Event) -> None:
    await asyncio.sleep(30)
    while not stop.is_set():
        try:
            n = await match_alerts()
            if n:
                log.info('trip warnings recorded: %d', n)
        except Exception:  # noqa: BLE001
            log.exception('trip warning job failed')
        try:
            await asyncio.wait_for(stop.wait(), timeout=600)
        except asyncio.TimeoutError:
            pass
