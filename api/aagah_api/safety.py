"""Emergency contacts, check-ins (email contacts when someone is overdue) and SOS messages."""
from __future__ import annotations

import asyncio
import datetime as dt
import logging

from email_validator import EmailNotValidError, validate_email
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from . import notify
from .auth import require_user
from .config import settings
from .db import CheckIn, Contact, Trip, User, now, session, display_name

router = APIRouter(prefix='/api')
log = logging.getLogger('aagah.safety')


class ContactIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    phone: str | None = Field(default=None, max_length=32)
    email: str | None = None


def contact_json(c: Contact) -> dict:
    return {'id': c.id, 'name': c.name, 'phone': c.phone, 'email': c.email}


@router.get('/contacts')
def contacts(user: User = Depends(require_user)):
    with session() as s:
        return {'contacts': [contact_json(c) for c in s.scalars(select(Contact).where(Contact.user_id == user.id))]}


@router.post('/contacts')
def add_contact(body: ContactIn, user: User = Depends(require_user)):
    email = None
    if body.email:
        try:
            email = validate_email(body.email, check_deliverability=False).normalized
        except EmailNotValidError:
            raise HTTPException(400, 'Enter a valid email address, or leave it empty.')
    phone = ''.join(ch for ch in (body.phone or '') if ch.isdigit() or ch == '+') or None
    if not email and not phone:
        raise HTTPException(400, 'Add a phone number or an email address.')
    with session() as s:
        if s.query(Contact).filter(Contact.user_id == user.id).count() >= 5:
            raise HTTPException(400, 'You can keep up to 5 emergency contacts.')
        c = Contact(user_id=user.id, name=body.name.strip(), phone=phone, email=email)
        s.add(c)
        s.flush()
        return contact_json(c)


@router.delete('/contacts/{cid}')
def delete_contact(cid: int, user: User = Depends(require_user)):
    with session() as s:
        c = s.get(Contact, cid)
        if c is None or c.user_id != user.id:
            raise HTTPException(404, 'Contact not found.')
        s.delete(c)
    return {'deleted': True}


class CheckInIn(BaseModel):
    hours: float = Field(gt=0, le=72)
    grace_minutes: int = Field(default=30, ge=0, le=180)    # after the reminder, before contacts are told
    note: str = Field(default='', max_length=300)
    trip_id: int | None = None
    lat: float | None = None
    lon: float | None = None


def _aware(t: dt.datetime | None) -> dt.datetime | None:
    return t if t is None or t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


def checkin_json(c: CheckIn) -> dict:
    grace = c.grace_minutes if c.grace_minutes is not None else 30
    return {'id': c.id, 'trip_id': c.trip_id, 'note': c.note, 'due': _aware(c.due).isoformat(), 'status': c.status,
            'lat': c.lat, 'lon': c.lon, 'closed': c.closed.isoformat() if c.closed else None,
            'grace_minutes': grace, 'escalate_at': (_aware(c.due) + dt.timedelta(minutes=grace)).isoformat(),
            'reminded': c.reminded.isoformat() if c.reminded else None,
            'escalated': c.escalated.isoformat() if c.escalated else None}


@router.get('/checkins')
def list_checkins(user: User = Depends(require_user)):
    with session() as s:
        rows = s.scalars(select(CheckIn).where(CheckIn.user_id == user.id).order_by(CheckIn.created.desc()).limit(20))
        return {'checkins': [checkin_json(c) for c in rows]}


@router.post('/checkins')
def start_checkin(body: CheckInIn, user: User = Depends(require_user)):
    with session() as s:
        if not s.scalars(select(Contact).where(Contact.user_id == user.id)).first():
            raise HTTPException(400, 'Add an emergency contact first, so someone hears if you are overdue.')
        if body.trip_id is not None:
            t = s.get(Trip, body.trip_id)
            if t is None or t.user_id != user.id:
                raise HTTPException(404, 'Trip not found.')
        for old in s.scalars(select(CheckIn).where(CheckIn.user_id == user.id, CheckIn.status.in_(('open', 'due')))):
            old.status, old.closed = 'cancelled', now()
        c = CheckIn(user_id=user.id, trip_id=body.trip_id, note=body.note.strip(), lat=body.lat, lon=body.lon,
                    due=now() + dt.timedelta(hours=body.hours), grace_minutes=body.grace_minutes)
        s.add(c)
        s.flush()
        return checkin_json(c)


class DoneIn(BaseModel):
    at: dt.datetime | None = None      # when "I'm OK" was pressed, if it was queued offline


@router.post('/checkins/{cid}/done')
async def finish_checkin(cid: int, body: DoneIn | None = None, user: User = Depends(require_user)):
    with session() as s:
        c = s.get(CheckIn, cid)
        if c is None or c.user_id != user.id:
            raise HTTPException(404, 'Check-in not found.')
        if c.status in ('done', 'cancelled'):
            return checkin_json(c)
        was_alerted = c.status == 'alerted'
        pressed = now()
        if body and body.at:                 # queued offline: keep the real time, within sensible bounds
            at = _aware(body.at)
            if _aware(c.created) <= at <= pressed:
                pressed = at
        c.status, c.closed = 'done', pressed
        out = checkin_json(c)
        contacts = [x.email for x in s.scalars(select(Contact).where(Contact.user_id == user.id)) if x.email]
        name = display_name(user)
    if was_alerted:
        res = await asyncio.gather(*(notify.email(user.id, 'checkin_safe', e, f'{name} has checked in',
                                                  f'{name} has now checked in on Aagah and says they are OK.',
                                                  f'checkin_safe:{cid}:{e}') for e in contacts))
        out['told_contacts'] = notify.counts(list(res))
    return out


class SosIn(BaseModel):
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)
    accuracy_m: float | None = Field(default=None, ge=0, le=100000)
    located_at: dt.datetime | None = None          # when the phone got this position (may be older than now)
    note: str = Field(default='', max_length=300)


_sos_times: dict[int, list[float]] = {}


def _sos_limit(uid: int) -> None:
    import time
    t = time.time()
    recent = [x for x in _sos_times.get(uid, []) if t - x < 600]
    if len(recent) >= 5:
        raise HTTPException(429, 'You have sent several SOS emails in the last few minutes. Call 112 if you need help now.')
    _sos_times[uid] = recent + [t]


def _emails(uid: int) -> list[str]:
    with session() as s:
        return [c.email for c in s.scalars(select(Contact).where(Contact.user_id == uid)) if c.email]


@router.post('/sos')
async def sos(body: SosIn, user: User = Depends(require_user)):
    """Email every contact with the location. Calling 112 and messaging happen on the phone itself.
    The result says how many emails the mail server accepted; that is not proof anyone has read them."""
    emails = _emails(user.id)
    if not emails:
        raise HTTPException(400, 'None of your contacts has an email address.')
    _sos_limit(user.id)
    name = display_name(user)
    if body.lat is not None and body.lon is not None:
        where = f'https://www.openstreetmap.org/?mlat={body.lat:.5f}&mlon={body.lon:.5f}#map=15/{body.lat:.5f}/{body.lon:.5f}'
        if body.accuracy_m:
            where += f' (accurate to about {body.accuracy_m:.0f} m)'
        if body.located_at:
            ist = dt.timezone(dt.timedelta(hours=5, minutes=30))
            where += f', position from {_aware(body.located_at).astimezone(ist):%d %b %I:%M %p} IST'
    else:
        where = 'Their phone could not share a location.'
    text = (f'{name} pressed SOS on Aagah and may need help.\n\nLast known location: {where}\n\n'
            f'{body.note}\n\nTry calling them now. If you cannot reach them, call 112 and give this location.')
    stamp = now().strftime('%Y%m%d%H%M%S%f')
    res = await asyncio.gather(*(notify.email(user.id, 'sos', e, f'SOS from {name}', text, f'sos:{user.id}:{stamp}:{e}')
                                 for e in emails))
    c = notify.counts(list(res))
    return {'contacts': len(emails), **c, 'sent': c['accepted'] + c['logged_only'],
            'note': 'Accepted by the mail server is not the same as read. Call your contacts too.'}


@router.post('/sos/ok')
async def sos_ok(user: User = Depends(require_user)):
    """Follow-up after an accidental or resolved SOS."""
    emails = _emails(user.id)
    name = display_name(user)
    stamp = now().strftime('%Y%m%d%H%M%S%f')
    res = await asyncio.gather(*(notify.email(user.id, 'sos_ok', e, f'{name} is OK',
                                              f'{name} says they are OK now: the SOS sent from Aagah was a false alarm '
                                              f'or has been resolved.', f'sos_ok:{user.id}:{stamp}:{e}') for e in emails))
    return {'contacts': len(emails), **notify.counts(list(res))}


async def overdue_loop(stop: asyncio.Event) -> None:
    while not stop.is_set():
        try:
            await check_overdue()
        except Exception:  # noqa: BLE001
            log.exception('check-in job failed')
        try:
            await asyncio.wait_for(stop.wait(), timeout=60)
        except asyncio.TimeoutError:
            pass


IST = dt.timezone(dt.timedelta(hours=5, minutes=30))


async def check_overdue() -> int:
    """Due check-ins: remind the traveller first (push). After the grace period, tell contacts by email.
    A missed check-in is described as missed, never as an emergency. Safe to run again: sends are deduplicated
    and failed emails are retried on the next run (up to notify.MAX_ATTEMPTS)."""
    from .push import notify_user
    t = now()
    jobs: list[tuple] = []
    with session() as s:
        rows = s.scalars(select(CheckIn).where(CheckIn.status.in_(('open', 'due', 'alerted')), CheckIn.due < t)).all()
        for c in rows:
            due = _aware(c.due)
            grace = dt.timedelta(minutes=c.grace_minutes if c.grace_minutes is not None else 30)
            if c.status == 'open':
                c.status, c.reminded = 'due', t
                jobs.append(('remind', c.id, c.user_id, None))
            if c.status in ('due', 'alerted') and t >= due + grace:
                user = s.get(User, c.user_id)
                trip = s.get(Trip, c.trip_id) if c.trip_id else None
                name = display_name(user)
                where = (f'\nLast location they shared: https://www.openstreetmap.org/?mlat={c.lat:.5f}&mlon={c.lon:.5f}'
                         if c.lat is not None and c.lon is not None else '\nThey did not share a location.')
                trip_txt = f"\nTrip: {trip.title}, {trip.start:%d %b} to {trip.end:%d %b}." if trip else ''
                live_link = trip and trip.share_token and (trip.share_expires is None or _aware(trip.share_expires) > t)
                link = f"\nTrip plan: {settings.base_url}/t/{trip.share_token}" if live_link else ''
                text = (f'{name} planned to check in on Aagah by {due.astimezone(IST):%d %b, %I:%M %p} IST and has not '
                        f'done so.{trip_txt}{where}{link}\nTheir note: {c.note or "none"}\n\n'
                        f'A missed check-in is not necessarily an emergency: phones run out of battery and lose signal. '
                        f'Try calling them. If you cannot reach them and are worried, call 112.')
                if c.status == 'due':
                    c.status, c.escalated = 'alerted', t
                for e in [x.email for x in s.scalars(select(Contact).where(Contact.user_id == c.user_id)) if x.email]:
                    jobs.append(('email', c.id, c.user_id, (e, f'{name} has not checked in', text)))
    n = 0
    from .auth import prefs_of
    for kind, cid, uid, extra in jobs:
        if kind == 'remind':
            with session() as s2:
                if not prefs_of(s2.get(User, uid))['checkin_reminders']:
                    continue
            await notify_user(uid, {'title': 'Time to check in', 'body': 'Open Aagah and tap “I am OK”. If you do not, '
                                    'your emergency contacts will be told you missed your check-in.',
                                    'url': '/trips'}, 'checkin_reminder', f'checkin_reminder:{cid}')
        else:
            e, sub, text = extra
            if await notify.email(uid, 'checkin_overdue', e, sub, text, f'checkin_overdue:{cid}:{e}') != 'skipped':
                n += 1
    return n
