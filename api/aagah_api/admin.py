"""Operations page for staff: source health, warnings, notification delivery, check-ins, AI usage, audit log.

Access is by role, from AAGAH_ADMIN_EMAILS (email:role pairs); everyone else gets 404, so the page's existence is
not revealed. Nothing here shows a traveller's location, trips or contacts: only counts and masked addresses.
"""
from __future__ import annotations

import datetime as dt
from collections import Counter

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select

from . import ai, images, live
from .auth import current_user
from .config import settings
from .db import AuditLog, CheckIn, Notification, Report, Trip, User, now, session

router = APIRouter(prefix='/api/admin')
ROLES = {'super_admin', 'tech_ops', 'alert_ops', 'data_ops', 'support', 'moderator', 'auditor'}
CAN_REFRESH = {'super_admin', 'tech_ops', 'alert_ops'}
CAN_SEE_AUDIT = {'super_admin', 'auditor', 'tech_ops'}


def staff(request: Request) -> tuple[User, str]:
    u = current_user(request)
    role = settings.admins.get((u.email or '').lower()) if u and u.email else None
    if not u or role not in ROLES:
        raise HTTPException(404, 'Not found')
    return u, role


def audit(user: User, role: str, action: str, detail: str = '') -> None:
    with session() as s:
        s.add(AuditLog(actor=user.email or str(user.id), role=role, action=action, detail=detail[:500]))


@router.get('/status')
def status(who: tuple[User, str] = Depends(staff)):
    user, role = who
    t = now()
    day = t - dt.timedelta(hours=24)
    active = live.STORE.active()
    with session() as s:
        notes = s.execute(select(Notification.purpose, Notification.status, func.count())
                          .where(Notification.updated >= day).group_by(Notification.purpose, Notification.status)).all()
        failures = s.scalars(select(Notification).where(Notification.status == 'failed')
                             .order_by(Notification.updated.desc()).limit(20)).all()
        checkins = dict(s.execute(select(CheckIn.status, func.count()).where(
            CheckIn.status.in_(('open', 'due', 'alerted'))).group_by(CheckIn.status)).all())
        today = dt.date.today()
        trips_on = s.scalar(select(func.count()).select_from(Trip).where(Trip.start <= today, Trip.end >= today))
        trips_soon = s.scalar(select(func.count()).select_from(Trip).where(
            Trip.start > today, Trip.start <= today + dt.timedelta(days=16)))
        users = s.scalar(select(func.count()).select_from(User))
        reports_pending = s.scalar(select(func.count()).select_from(Report).where(Report.status == 'pending'))
        log = s.scalars(select(AuditLog).order_by(AuditLog.created.desc()).limit(30)).all() \
            if role in CAN_SEE_AUDIT else []
        failure_rows = [{'when': f.updated.isoformat(), 'channel': f.channel, 'purpose': f.purpose,
                         'target': f.target, 'attempts': f.attempts, 'detail': f.detail[:200]} for f in failures]
        audit_rows = [{'when': a.created.isoformat(), 'actor': a.actor, 'role': a.role, 'action': a.action,
                       'detail': a.detail} for a in log]
    shipped = images.static_meta()
    return {
        'you': {'email': user.email, 'role': role, 'can_refresh': role in CAN_REFRESH},
        'generated': t.isoformat(),
        'sources': [h.public() | {'error': h.error, 'calls': h.calls, 'errors_total': h.errors_total}
                    for h in live.SOURCES.values()],
        'warnings': {'active': len(active), 'cancelled': len(live.STORE.cancelled), **live.STORE.freshness(),
                     'by_severity': dict(Counter(a.severity for a in active)),
                     'by_issuer': dict(Counter(a.sender for a in active).most_common(15)),
                     'without_geometry': sum(1 for a in active if not a.has_geometry),
                     'failed_to_load': len(live.STORE.failed)},
        'notifications_24h': [{'purpose': p, 'status': st, 'count': n} for p, st, n in notes],
        'recent_failures': failure_rows,
        'checkins': {'running': checkins.get('open', 0), 'due': checkins.get('due', 0),
                     'contacts_told': checkins.get('alerted', 0)},
        'trips': {'on_now': trips_on, 'starting_16_days': trips_soon}, 'users': users,
        'reports_pending': reports_pending, 'can_moderate': role in {'super_admin', 'moderator', 'support', 'alert_ops'},
        'ai': {'enabled': ai.enabled(), 'model': settings.ai_model if ai.enabled() else None, **ai.USAGE},
        'images': {'licences_shipped': len(shipped), 'usable': sum(1 for v in shipped.values() if v)},
        'integrations': {'smtp': bool(settings.smtp_host), 'sms': settings.sms_provider or None,
                         'google_sign_in': bool(settings.google_client_id), 'push_key_set': bool(settings.vapid_private_key),
                         'instamart': 'test stub' if settings.instamart_test_mode else 'live',
                         'osrm': settings.osrm_url, 'open_meteo': settings.open_meteo_url},
        'audit': audit_rows,
    }


@router.post('/refresh-warnings')
async def refresh_warnings(who: tuple[User, str] = Depends(staff)):
    user, role = who
    if role not in CAN_REFRESH:
        raise HTTPException(403, 'Your role cannot do this.')
    n = await live.STORE.refresh()
    audit(user, role, 'refresh_warnings', f'{n} new; source {live.SOURCES["sachet"].status}')
    return {'new': n, **live.STORE.freshness()}
