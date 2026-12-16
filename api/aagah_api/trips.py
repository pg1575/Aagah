"""Saved trips and the view-only family link."""
from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from . import live, planner
from .auth import require_user
from .db import CheckIn, Trip, TripAlert, User, session, token, display_name

router = APIRouter(prefix='/api')


def trip_json(t: Trip, full: bool = True) -> dict:
    d = {'id': t.id, 'title': t.title, 'start': t.start.isoformat(), 'end': t.end.isoformat(),
         'shared': bool(t.share_token), 'share_token': t.share_token, 'level': t.plan['signals']['level'],
         'flags': t.plan['signals']['flags'], 'destination': t.plan['destination'],
         'updated': t.updated.isoformat() if t.updated else None}
    if full:
        d['plan'] = t.plan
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


@router.post('/trips/{trip_id}/refresh')
async def refresh_trip(trip_id: int, user: User = Depends(require_user)):
    """Re-run the planner with the original request: new forecast, warnings and route notes."""
    with session() as s:
        t = _own(s, trip_id, user)
        req = planner.PlanIn(**t.request)
    try:
        plan = await planner.make_plan(req)
    except ValueError as e:
        raise HTTPException(400, str(e))
    with session() as s:
        t = _own(s, trip_id, user)
        t.plan = plan
        return trip_json(t)


@router.delete('/trips/{trip_id}')
def delete_trip(trip_id: int, user: User = Depends(require_user)):
    with session() as s:
        s.delete(_own(s, trip_id, user))
    return {'deleted': True}


@router.post('/trips/{trip_id}/share')
def share_trip(trip_id: int, user: User = Depends(require_user)):
    with session() as s:
        t = _own(s, trip_id, user)
        if not t.share_token:
            t.share_token = token(18)
        return {'token': t.share_token}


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
        if t is None:
            raise HTTPException(404, 'This link is no longer shared.')
        last = s.scalar(select(CheckIn).where(CheckIn.trip_id == t.id).order_by(CheckIn.created.desc()))
        owner = s.get(User, t.user_id)
        d = trip_json(t)
        d.pop('share_token', None)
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
