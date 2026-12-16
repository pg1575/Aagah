"""Community reports and the safety profile of a place.

Reports (blocked road, waterlogging, a facility that has closed ...) are written by travellers, held for moderation,
and shown only once a moderator publishes them, always labelled as a community report (or 'verified by Aagah' if staff
checked them). They expire: road and water problems after 2 days, others after 14. Text with phone numbers or email
addresses is flagged, because reports must not expose private people.
"""
from __future__ import annotations

import datetime as dt
import re
import time

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select

from . import climate, facilities, geo, live
from .admin import audit, staff
from .auth import require_user
from .db import Report, User, now, session

router = APIRouter(prefix='/api')
KINDS = {'blocked_road': 'Road blocked', 'waterlogging': 'Waterlogging or flooding', 'disruption': 'Local disruption',
         'facility_closed': 'Facility closed or unavailable', 'wrong_listing': 'Wrong place on the map',
         'safety_issue': 'Safety concern'}
SHORT_LIVED = {'blocked_road', 'waterlogging', 'disruption'}
MODERATORS = {'super_admin', 'moderator', 'support', 'alert_ops'}
PHONE = re.compile(r'(?:\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}\b')
EMAIL = re.compile(r'[\w.+-]+@[\w-]+\.[\w.]+')
_recent: dict[int, list[float]] = {}


class ReportIn(BaseModel):
    kind: str
    lat: float = Field(ge=6, le=38)
    lon: float = Field(ge=66, le=100)
    place: str | None = Field(default=None, max_length=200)
    text: str = Field(min_length=10, max_length=600)


def public(r: Report) -> dict:
    label = 'Verified by Aagah' if r.status == 'verified' else 'Community report'
    return {'id': r.id, 'kind': r.kind, 'kind_label': KINDS.get(r.kind, r.kind), 'text': r.text, 'place': r.place,
            'lat': r.lat, 'lon': r.lon, 'created': r.created.isoformat(), 'label': label, 'status': r.status,
            'note': r.note or None, 'expires': r.expires.isoformat()}


@router.post('/reports')
def create_report(body: ReportIn, user: User = Depends(require_user)):
    if body.kind not in KINDS:
        raise HTTPException(400, 'Choose what kind of problem it is.')
    t = time.time()
    recent = [x for x in _recent.get(user.id, []) if t - x < 86400]
    if len(recent) >= 5:
        raise HTTPException(429, 'You can send up to 5 reports a day.')
    _recent[user.id] = recent + [t]
    flags = [f for f, rx in (('contains_phone', PHONE), ('contains_email', EMAIL)) if rx.search(body.text)]
    life = dt.timedelta(days=2 if body.kind in SHORT_LIVED else 14)
    with session() as s:
        r = Report(user_id=user.id, kind=body.kind, lat=body.lat, lon=body.lon, place=body.place,
                   text=body.text.strip(), flags=','.join(flags), expires=now() + life)
        s.add(r)
        s.flush()
        return {'id': r.id, 'status': 'pending',
                'message': 'Thank you. A moderator checks reports before anyone else sees them.'}


def nearby_reports(lat: float, lon: float, radius_km: float = 25) -> list[dict]:
    d = radius_km / 111
    with session() as s:
        rows = s.scalars(select(Report).where(Report.status.in_(('published', 'verified')), Report.expires > now(),
                                              Report.lat.between(lat - d, lat + d),
                                              Report.lon.between(lon - d * 1.3, lon + d * 1.3))).all()
        out = [public(r) | {'distance_km': round(geo.km(lat, lon, r.lat, r.lon), 1)} for r in rows]
    return sorted([r for r in out if r['distance_km'] <= radius_km], key=lambda r: r['distance_km'])


@router.get('/reports')
def list_reports(lat: float = Query(ge=6, le=38), lon: float = Query(ge=66, le=100),
                 radius_km: float = Query(25, gt=0, le=100)):
    return {'reports': nearby_reports(lat, lon, radius_km),
            'note': 'Reports from travellers, checked by a moderator before they appear. Not official information.'}


# ---------------------------------------------------------------- moderation
@router.get('/admin/reports')
def queue(status: str = Query('pending', pattern='^(pending|published|verified|rejected)$'),
          who: tuple[User, str] = Depends(staff)):
    if who[1] not in MODERATORS | {'auditor'}:
        raise HTTPException(403, 'Your role cannot see reports.')
    with session() as s:
        rows = s.scalars(select(Report).where(Report.status == status).order_by(Report.created.desc()).limit(100)).all()
        return {'reports': [public(r) | {'flags': [f for f in r.flags.split(',') if f], 'reviewer': r.reviewer}
                            for r in rows]}


class Decision(BaseModel):
    action: str = Field(pattern='^(publish|verify|reject)$')
    note: str = Field(default='', max_length=300)


@router.post('/admin/reports/{rid}')
def decide(rid: int, body: Decision, who: tuple[User, str] = Depends(staff)):
    user, role = who
    if role not in MODERATORS:
        raise HTTPException(403, 'Your role cannot moderate reports.')
    with session() as s:
        r = s.get(Report, rid)
        if r is None:
            raise HTTPException(404, 'Report not found.')
        if body.action != 'reject' and r.flags:
            if not body.note:
                raise HTTPException(400, 'This report contains a phone number or email address. Remove personal '
                                         'details (edit the text by rejecting and asking for a new report) or explain '
                                         'in the note why it is safe to show.')
        r.status = {'publish': 'published', 'verify': 'verified', 'reject': 'rejected'}[body.action]
        r.note, r.reviewed, r.reviewer = body.note, now(), user.email
        out = public(r)
    audit(user, role, f'report_{body.action}', f'report {rid}: {body.note}'[:300])
    return out


# ---------------------------------------------------------------- safety profile of a place
@router.get('/safety-profile')
def safety_profile(lat: float = Query(ge=6, le=38), lon: float = Query(ge=66, le=100), cell: int = Query(ge=0),
                   elevation: float | None = None):
    """Everything Aagah knows about safety at a place, each part labelled by where it comes from, and what it
    does not know."""
    def count(kind: str, km: float) -> int:
        return len(facilities.near(lat, lon, [kind], limit=40, radius_km=km)) if facilities.available() else 0

    nearest = {}
    for kind in ('hospital', 'clinic', 'pharmacy', 'police', 'fire', 'fuel'):
        f = facilities.near(lat, lon, [kind], limit=1, radius_km=60) if facilities.available() else []
        nearest[kind] = f[0] if f else None
    months = climate.months(cell)
    heavy = [m['month'] for m in months if m['heavy'] >= climate.HEAVY_WARN_PCT]
    hot = [m['month'] for m in months if m['hot'] >= climate.HOT_PCT]
    cold = [m['month'] for m in months if m['cold'] >= climate.COLD_PCT]
    terrain = []
    if elevation is not None and elevation >= climate.HIGH_ALTITUDE_M:
        terrain.append('High altitude: plan rest days to acclimatise; sun, cold and thin air are stronger.')
    elif elevation is not None and elevation >= climate.HILLS_M:
        terrain.append('Hill country: roads are slow and winding, and landslides are more likely after heavy rain.')
    warnings = [a.public() for a in live.STORE.at(lat, lon)]
    return {
        'official': {'warnings': warnings, **live.STORE.freshness(), 'label': 'Official'},
        'help': {'nearest': nearest, 'hospitals_10km': count('hospital', 10), 'police_10km': count('police', 10),
                 'label': 'From the map (unverified)', 'source': 'OpenStreetMap contributors',
                 'downloaded': facilities.meta().get('downloaded')},
        'typical': {'heavy_rain_months': heavy, 'hot_months': hot, 'cold_night_months': cold, 'terrain': terrain,
                    'label': 'Typical weather (record)', 'source': 'IMD gridded data 2000-2025; elevation'},
        'community': {'reports': nearby_reports(lat, lon, 25), 'label': 'Community reports (moderated)'},
        'unknown': ['Flood and landslide hazard maps are not connected yet.',
                    'Road closures and traffic are not checked.',
                    'Mobile signal coverage is not known.',
                    'Tourist police and helpline desks are not listed: call 112 or the tourist helpline 1363.'],
        'emergency': [{'number': '112', 'label': 'All emergencies'}, {'number': '1363', 'label': 'Tourist helpline'},
                      {'number': '1077', 'label': 'District disaster control room'}],
    }
