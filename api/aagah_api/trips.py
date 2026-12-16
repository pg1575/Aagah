"""Saved trips and the view-only family link."""
from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from . import live, planner
from .auth import require_user
from .db import CheckIn, Trip, TripAlert, User, now, session, token, display_name

router = APIRouter(prefix='/api')


IST = dt.timezone(dt.timedelta(hours=5, minutes=30))


def _aware(x: dt.datetime | None) -> dt.datetime | None:
    return x if x is None or x.tzinfo else x.replace(tzinfo=dt.timezone.utc)


def share_live(t: Trip) -> bool:
    return bool(t.share_token) and (t.share_expires is None or _aware(t.share_expires) > now())


def trip_json(t: Trip, full: bool = True) -> dict:
    hist = t.plan_history or {}
    d = {'id': t.id, 'title': t.title, 'start': t.start.isoformat(), 'end': t.end.isoformat(),
         'shared': share_live(t), 'share_token': t.share_token if share_live(t) else None,
         'share_expires': _aware(t.share_expires).isoformat() if t.share_expires else None,
         'versions': len(hist.get('versions', [])), 'level': t.plan['signals']['level'],
         'flags': t.plan['signals']['flags'], 'destination': t.plan['destination'],
         'updated': t.updated.isoformat() if t.updated else None}
    if full:
        d['plan'] = t.plan
        d['proposal'] = hist.get('pending')
        d['alerts'] = [{'id': a.alert_id, 'headline': a.headline, 'severity': a.severity,
                        'created': a.created.isoformat()} for a in sorted(t.alerts, key=lambda a: a.created,
                                                                           reverse=True)[:20]]
    return d


class TripIn(BaseModel):
    plan: dict
    title: str | None = None


@router.get('/trips')
def list_trips(user: User = Depends(require_user)):
    with session() as s:
        rows = s.scalars(select(Trip).where(Trip.user_id == user.id).order_by(Trip.start)).all()
        return {'trips': [trip_json(t, full=False) for t in rows]}


@router.post('/trips')
def save_trip(body: TripIn, user: User = Depends(require_user)):
    p = body.plan
    try:
        start, end = dt.date.fromisoformat(p['start']), dt.date.fromisoformat(p['end'])
        dest = p['destination']
        title = (body.title or f"{dest['name']}, {dest['district']}").strip()[:200]
    except (KeyError, TypeError, ValueError):
        raise HTTPException(400, 'That plan is incomplete. Make the plan again, then save it.')
    with session() as s:
        t = Trip(user_id=user.id, title=title, request=p.get('request') or {}, plan=p, start=start, end=end,
                 lat=dest['lat'], lon=dest['lon'])
        s.add(t)
        s.flush()
        return trip_json(t)


def _own(s, trip_id: int, user: User) -> Trip:
    t = s.get(Trip, trip_id)
    if t is None or t.user_id != user.id:
        raise HTTPException(404, 'Trip not found.')
    return t


@router.get('/trips/{trip_id}')
def get_trip(trip_id: int, user: User = Depends(require_user)):
    with session() as s:
        return trip_json(_own(s, trip_id, user))


class TripPatch(BaseModel):
    title: str | None = None


@router.patch('/trips/{trip_id}')
def patch_trip(trip_id: int, body: TripPatch, user: User = Depends(require_user)):
    with session() as s:
        t = _own(s, trip_id, user)
        if body.title:
            t.title = body.title.strip()[:200]
        return trip_json(t)


def _shape(plan: dict) -> list:
    """What makes a change material: which days travel or rest, and which stops each day has, and the route."""
    route = plan.get('route') or {}
    return [[(d['kind'], tuple(x['id'] for x in d['stops'])) for d in plan.get('days', [])],
            round(route.get('distance_km') or 0, -1)]


def changes(old: dict, new: dict) -> list[str]:
    out = []
    lv = {'low': 0, 'medium': 1, 'high': 2}
    a, b = old['signals']['level'], new['signals']['level']
    if a != b:
        out.append(f"Risk went {'up' if lv[b] > lv[a] else 'down'} from {a} to {b}.")
    old_ids = {f.get('alert_id') for f in (old.get('risk') or {}).get('findings', []) if f.get('alert_id')}
    for f in (new.get('risk') or {}).get('findings', []):
        if f.get('alert_id') and f['alert_id'] not in old_ids:
            out.append(f"New official warning: {f['title']} ({f.get('official_severity')}) at {f.get('where')}.")
    for i, (x, y) in enumerate(zip(old.get('days', []), new.get('days', []))):
        xs, ys = {s['name'] for s in x['stops']}, {s['name'] for s in y['stops']}
        if x['kind'] != y['kind'] or xs != ys:
            gone, added = sorted(xs - ys), sorted(ys - xs)
            bits = [f"Day {i + 1}: now {y['title'] or y['kind']}"]
            if gone:
                bits.append('drops ' + ', '.join(gone))
            if added:
                bits.append('adds ' + ', '.join(added))
            why = [n for n in y['notes'] if 'rain' in n.lower() or 'storm' in n.lower()][:1]
            out.append('; '.join(bits) + ('. ' + why[0] if why else '.'))
    ro, rn = old.get('route') or {}, new.get('route') or {}
    if ro and rn and abs((ro.get('duration_h') or 0) - (rn.get('duration_h') or 0)) >= 0.5:
        out.append(f"Driving time changed from about {ro['duration_h']:.1f} h to {rn['duration_h']:.1f} h.")
    return out


def _keep_version(t: Trip) -> dict:
    hist = dict(t.plan_history or {})
    hist['versions'] = ([{'saved': now().isoformat(), 'plan': t.plan}] + hist.get('versions', []))[:5]
    return hist


@router.post('/trips/{trip_id}/refresh')
async def refresh_trip(trip_id: int, user: User = Depends(require_user)):
    """Re-run the planner with the original request. New forecast, warnings and journey checks are applied at once;
    if the itinerary itself would change (stops, travel or rest days, route), it is offered as a proposal and the
    current plan stays until the traveller accepts it."""
    with session() as s:
        t = _own(s, trip_id, user)
        req = planner.PlanIn(**t.request)          # same dates and choices as when the trip was planned
    try:
        plan = await planner.make_plan(req)
    except ValueError as e:
        raise HTTPException(400, str(e))
    with session() as s:
        t = _own(s, trip_id, user)
        diff = changes(t.plan, plan)
        if _shape(plan) == _shape(t.plan):
            t.plan_history = _keep_version(t)
            t.plan = plan
            hist = dict(t.plan_history)
            hist.pop('pending', None)
            t.plan_history = hist
        else:
            hist = dict(t.plan_history or {})
            hist['pending'] = {'plan': plan, 'changes': diff, 'made': now().isoformat()}
            t.plan_history = hist
        out = trip_json(t)
        out['changes'] = diff
        return out


@router.post('/trips/{trip_id}/proposal/accept')
def accept_proposal(trip_id: int, user: User = Depends(require_user)):
    with session() as s:
        t = _own(s, trip_id, user)
        pending = (t.plan_history or {}).get('pending')
        if not pending:
            raise HTTPException(409, 'There is no proposed change to accept. Refresh the trip first.')
        hist = _keep_version(t)
        hist.pop('pending', None)
        t.plan_history, t.plan = hist, pending['plan']
        return trip_json(t)


@router.delete('/trips/{trip_id}/proposal')
def discard_proposal(trip_id: int, user: User = Depends(require_user)):
    with session() as s:
        t = _own(s, trip_id, user)
        hist = dict(t.plan_history or {})
        hist.pop('pending', None)
        t.plan_history = hist
        return trip_json(t)


@router.delete('/trips/{trip_id}')
def delete_trip(trip_id: int, user: User = Depends(require_user)):
    with session() as s:
        s.delete(_own(s, trip_id, user))
    return {'deleted': True}


class ShareIn(BaseModel):
    hours: int | None = None          # None: until two days after the trip ends


@router.post('/trips/{trip_id}/share')
def share_trip(trip_id: int, body: ShareIn | None = None, user: User = Depends(require_user)):
    """A view-only family link. It always expires: by default two days after the trip ends (at most 90 days)."""
    hours = body.hours if body else None
    if hours is not None and not 1 <= hours <= 24 * 90:
        raise HTTPException(400, 'Choose between 1 hour and 90 days.')
    with session() as s:
        t = _own(s, trip_id, user)
        if not share_live(t):
            t.share_token = token(18)          # a new link after expiry or revocation; old links stay dead
        end = dt.datetime.combine(t.end + dt.timedelta(days=2), dt.time(23, 59), tzinfo=IST)
        t.share_expires = now() + dt.timedelta(hours=hours) if hours else min(max(end, now() + dt.timedelta(hours=1)),
                                                                                now() + dt.timedelta(days=90))
        return {'token': t.share_token, 'expires': t.share_expires.isoformat()}


@router.delete('/trips/{trip_id}/share')
def unshare_trip(trip_id: int, user: User = Depends(require_user)):
    with session() as s:
        _own(s, trip_id, user).share_token = None
    return {'shared': False}


@router.get('/shared/{share_token}')
def shared_trip(share_token: str):
    """What family sees: the plan, warnings in force at the destination, and check-in status. No contact details."""
    with session() as s:
        t = s.scalar(select(Trip).where(Trip.share_token == share_token))
        if t is None or not share_live(t):
            raise HTTPException(404, 'This link has expired or is no longer shared. Ask the traveller for a new one.')
        last = s.scalar(select(CheckIn).where(CheckIn.trip_id == t.id).order_by(CheckIn.created.desc()))
        owner = s.get(User, t.user_id)
        d = trip_json(t)
        d.pop('share_token', None)
        d.pop('proposal', None)
        d['traveller'] = display_name(owner) if owner else 'Traveller'
        d['checkin'] = None if last is None else {'status': last.status, 'due': last.due.isoformat(),
                                                 'note': last.note,
                                                 'closed': last.closed.isoformat() if last.closed else None}
        d['alerts_now'] = [a.public() for a in live.STORE.at(t.lat, t.lon)]
        d['alerts_fresh'] = live.STORE.freshness()
        return d


def record_alert(s, trip: Trip, alert) -> bool:
    exists = s.scalar(select(TripAlert).where(TripAlert.trip_id == trip.id, TripAlert.alert_id == alert.id))
    if exists:
        return False
    s.add(TripAlert(trip_id=trip.id, alert_id=alert.id, headline=alert.headline or alert.event,
                    severity=alert.severity))
    return True
