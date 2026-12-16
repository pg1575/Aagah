"""Emergency contacts, check-ins (email contacts when someone is overdue) and SOS messages."""
from __future__ import annotations

import asyncio
import datetime as dt
import logging

from email_validator import EmailNotValidError, validate_email
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from . import mailer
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
    note: str = Field(default='', max_length=300)
    trip_id: int | None = None
    lat: float | None = None
    lon: float | None = None


def checkin_json(c: CheckIn) -> dict:
    return {'id': c.id, 'trip_id': c.trip_id, 'note': c.note, 'due': c.due.isoformat(), 'status': c.status,
            'lat': c.lat, 'lon': c.lon, 'closed': c.closed.isoformat() if c.closed else None}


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
        for old in s.scalars(select(CheckIn).where(CheckIn.user_id == user.id, CheckIn.status == 'open')):
            old.status, old.closed = 'cancelled', now()
        c = CheckIn(user_id=user.id, trip_id=body.trip_id, note=body.note.strip(), lat=body.lat, lon=body.lon,
                    due=now() + dt.timedelta(hours=body.hours))
        s.add(c)
        s.flush()
        return checkin_json(c)


@router.post('/checkins/{cid}/done')
async def finish_checkin(cid: int, user: User = Depends(require_user)):
    with session() as s:
        c = s.get(CheckIn, cid)
        if c is None or c.user_id != user.id:
            raise HTTPException(404, 'Check-in not found.')
        was_alerted = c.status == 'alerted'
        c.status, c.closed = 'done', now()
        out = checkin_json(c)
        contacts = [x.email for x in s.scalars(select(Contact).where(Contact.user_id == user.id)) if x.email]
        name = display_name(user)
    if was_alerted:
        await asyncio.gather(*(mailer.send(e, f'{name} has checked in safely',
                                           f'{name} has now checked in on Aagah. They are safe.') for e in contacts))
    return out


class SosIn(BaseModel):
    lat: float | None = None
    lon: float | None = None
    note: str = Field(default='', max_length=300)


@router.post('/sos')
async def sos(body: SosIn, user: User = Depends(require_user)):
    """Email every contact with the location. Calling 112 and messaging happen on the phone itself."""
    with session() as s:
        emails = [c.email for c in s.scalars(select(Contact).where(Contact.user_id == user.id)) if c.email]
    if not emails:
        raise HTTPException(400, 'None of your contacts has an email address.')
    name = display_name(user)
    where = (f'https://www.openstreetmap.org/?mlat={body.lat:.5f}&mlon={body.lon:.5f}#map=15/{body.lat:.5f}/'
             f'{body.lon:.5f}') if body.lat is not None and body.lon is not None else 'Location not shared.'
    text = (f'{name} pressed SOS on Aagah and may need help.\n\nLast known location: {where}\n\n'
            f'{body.note}\n\nTry calling them. If you cannot reach them, call 112.')
    await asyncio.gather(*(mailer.send(e, f'SOS from {name}', text) for e in emails))
    return {'sent': len(emails)}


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


async def check_overdue() -> int:
    sends = []
    with session() as s:
        due = s.scalars(select(CheckIn).where(CheckIn.status == 'open', CheckIn.due < now())).all()
        for c in due:
            user = s.get(User, c.user_id)
            emails = [x.email for x in s.scalars(select(Contact).where(Contact.user_id == c.user_id)) if x.email]
            trip = s.get(Trip, c.trip_id) if c.trip_id else None
            name = display_name(user)
            where = (f'\nLast location they shared: https://www.openstreetmap.org/?mlat={c.lat:.5f}&mlon={c.lon:.5f}'
                     if c.lat is not None and c.lon is not None else '')
            trip_txt = f"\nTrip: {trip.title}, {trip.start:%d %b} to {trip.end:%d %b}." if trip else ''
            link = f"\nTrip plan: {settings.base_url}/t/{trip.share_token}" if trip and trip.share_token else ''
            text = (f'{name} planned to check in on Aagah by {c.due.astimezone(dt.timezone(dt.timedelta(hours=5.5))):%d %b, %I:%M %p} IST '
                    f'and has not done so.{trip_txt}{where}{link}\nTheir note: {c.note or "none"}\n\n'
                    f'Try calling them. If you cannot reach them and are worried, call 112.')
            for e in emails:
                sends.append((e, f'{name} has not checked in', text))
            c.status = 'alerted'
    for e, sub, text in sends:
        await mailer.send(e, sub, text)
    return len(sends)
