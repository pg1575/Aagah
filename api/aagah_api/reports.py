"""Traveller reports: what people on the ground see (road blocked, landslide, flooding, snow, fog...).

Rules:
- Never official, and always labelled so. They never change a warning's severity or a trip's risk level.
- Nothing is shown to others until a moderator approves it.
- They expire (default 24 hours): road conditions change fast.
- Phone numbers and email addresses are removed from the text before it is stored.
"""
from __future__ import annotations

import datetime as dt
import math
import re

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from . import db, geo
from .admin import STAFF, audit
from .auth import require_user

router = APIRouter(prefix='/api')

KINDS = {
    'road_blocked': 'Road blocked', 'landslide': 'Landslide', 'flooding': 'Flooding / waterlogging',
    'snow': 'Snow on the road', 'fog': 'Dense fog', 'accident': 'Accident', 'other': 'Other',
}
HOURS = {'road_blocked': 12, 'landslide': 24, 'flooding': 12, 'snow': 24, 'fog': 6, 'accident': 6, 'other': 24}
PER_HOUR = 5
_PHONE = re.compile(r'(?:\+?91[\s-]?)?[6-9]\d(?:[\s-]?\d){8}')
_EMAIL = re.compile(r'[\w.+-]+@[\w-]+\.[\w.]+')


def scrub(text: str) -> str:
    text = _EMAIL.sub('[email removed]', text)
    return _PHONE.sub('[number removed]', text).strip()


def km(a: tuple[float, float], b: tuple[float, float]) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def public(r: db.Report, here: tuple[float, float] | None = None) -> dict:
    d = {'id': r.id, 'kind': r.kind, 'kind_label': KINDS.get(r.kind, r.kind), 'text': r.text, 'lat': r.lat,
         'lon': r.lon, 'place': r.place, 'created': r.created.isoformat(), 'expires': r.expires.isoformat(),
         'status': r.status, 'official': False,
         'label': 'Traveller report, checked by a moderator. Not an official warning.'}
    if here:
        d['distance_km'] = round(km(here, (r.lat, r.lon)), 1)
    return d


class ReportIn(BaseModel):
    kind: str
    text: str = Field(default='', max_length=500)
    lat: float = Field(ge=6, le=38)
    lon: float = Field(ge=66, le=100)


@router.get('/reports/kinds')
def kinds():
    return {'kinds': [{'key': k, 'label': v, 'hours': HOURS[k]} for k, v in KINDS.items()]}


@router.post('/reports')
def create(body: ReportIn, user: db.User = Depends(require_user)):
    if body.kind not in KINDS:
        raise HTTPException(400, 'Pick what you saw from the list.')
    text = scrub(body.text)
    if body.kind == 'other' and len(text) < 10:
        raise HTTPException(400, 'Say in a few words what you saw.')
    since = db.now() - dt.timedelta(hours=1)
    with db.session() as s:
        n = s.scalar(select(func.count(db.Report.id)).where(db.Report.user_id == user.id, db.Report.created >= since))
        if (n or 0) >= PER_HOUR:
            raise HTTPException(429, 'You have sent several reports in the last hour. Try again later.')
        try:
            spot = geo.nearest_pin(body.lat, body.lon)
            place = f'near {spot.name}, {spot.district}, {spot.state}'
        except Exception:  # noqa: BLE001
            place = ''
        r = db.Report(user_id=user.id, kind=body.kind, text=text, lat=round(body.lat, 4), lon=round(body.lon, 4),
                      place=place, expires=db.now() + dt.timedelta(hours=HOURS[body.kind]))
        s.add(r)
        s.flush()
        return {**public(r), 'message': 'Thank you. A moderator will check it before others can see it.'}


@router.get('/reports')
def near(lat: float = Query(ge=6, le=38), lon: float = Query(ge=66, le=100), radius_km: float = Query(50, gt=0, le=300)):
    """Approved reports that have not expired, within radius_km."""
    dlat = radius_km / 111
    dlon = radius_km / (111 * max(0.2, math.cos(math.radians(lat))))
    with db.session() as s:
        rows = s.scalars(select(db.Report).where(
            db.Report.status == 'approved', db.Report.expires > db.now(),
            db.Report.lat.between(lat - dlat, lat + dlat), db.Report.lon.between(lon - dlon, lon + dlon)))
        out = [public(r, (lat, lon)) for r in rows]
    out = [r for r in out if r['distance_km'] <= radius_km]
    out.sort(key=lambda r: r['distance_km'])
    return {'reports': out, 'note': 'Traveller reports are not official. Check with local authorities.'}


@router.get('/reports/mine')
def mine(user: db.User = Depends(require_user)):
    with db.session() as s:
        rows = s.scalars(select(db.Report).where(db.Report.user_id == user.id).order_by(db.Report.id.desc()).limit(20))
        return {'reports': [{**public(r), 'reason': r.reason} for r in rows]}


def along(points: list[tuple[float, float]], within_km: float = 10) -> list[dict]:
    """Approved, unexpired reports within within_km of any of the points (for the journey check)."""
    if not points:
        return []
    lats, lons = [p[0] for p in points], [p[1] for p in points]
    pad = within_km / 100
    with db.session() as s:
        rows = list(s.scalars(select(db.Report).where(
            db.Report.status == 'approved', db.Report.expires > db.now(),
            db.Report.lat.between(min(lats) - pad, max(lats) + pad),
            db.Report.lon.between(min(lons) - pad, max(lons) + pad))))
        return [public(r) for r in rows if min(km(p, (r.lat, r.lon)) for p in points) <= within_km]


# ---------------------------------------------------------------- moderation
@router.get('/admin/reports')
def queue(user: db.User = Depends(STAFF), status: str = Query('pending', pattern='^(pending|approved|rejected|resolved|all)$')):
    with db.session() as s:
        stmt = select(db.Report).order_by(db.Report.id.desc()).limit(200)
        if status != 'all':
            stmt = stmt.where(db.Report.status == status)
        return {'reports': [{**public(r), 'reason': r.reason, 'expired': r.expires <= db.now()} for r in s.scalars(stmt)]}


class ModerateIn(BaseModel):
    action: str                                   # approve, reject, resolve
    reason: str = Field(default='', max_length=300)


@router.post('/admin/reports/{rid}')
def moderate(rid: int, body: ModerateIn, user: db.User = Depends(STAFF)):
    to = {'approve': 'approved', 'reject': 'rejected', 'resolve': 'resolved'}.get(body.action)
    if to is None:
        raise HTTPException(400, 'Action must be approve, reject or resolve.')
    if to == 'rejected' and not body.reason.strip():
        raise HTTPException(400, 'Give a short reason, so the traveller knows why.')
    with db.session() as s:
        r = s.get(db.Report, rid)
        if r is None:
            raise HTTPException(404, 'No such report.')
        before = r.status
        r.status, r.moderated_by, r.moderated_at, r.reason = to, user.id, db.now(), body.reason.strip()
        out = public(r)
    audit(user, f'report_{body.action}', f'report {rid}', before=before, after=to, reason=body.reason.strip())
    return out
