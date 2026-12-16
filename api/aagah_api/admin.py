"""Admin and moderation: overview, data sources, warnings, messages, users and roles, audit log.

Roles: 'admin' sees everything and grants roles; 'moderator' sees the overview and moderates community reports.
Personal data is shown masked. Every change made here is written to the audit log.
"""
from __future__ import annotations

import datetime as dt
import time

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func, or_, select

from . import ai, db, live, notify, sources
from .auth import require_role, role_of
from .config import settings

router = APIRouter(prefix='/api/admin')
ADMIN = require_role('admin')
STAFF = require_role('admin', 'moderator')


def who(u: db.User) -> str:
    return notify.mask(u.email or u.phone or f'user {u.id}')


def audit(actor: db.User | None, action: str, target: str = '', **detail) -> None:
    with db.session() as s:
        s.add(db.AuditLog(actor_id=actor.id if actor else None, actor=who(actor) if actor else 'system',
                          action=action, target=target[:80], detail=detail))


@router.get('/overview')
def overview(user: db.User = Depends(STAFF)):
    week = db.now() - dt.timedelta(days=7)
    with db.session() as s:
        count = lambda stmt: s.scalar(stmt) or 0  # noqa: E731
        users = count(select(func.count(db.User.id)))
        trips = count(select(func.count(db.Trip.id)))
        upcoming = count(select(func.count(db.Trip.id)).where(db.Trip.end >= dt.date.today()))
        shared = count(select(func.count(db.Trip.id)).where(db.Trip.share_token.is_not(None)))
        ci = dict(s.execute(select(db.CheckIn.status, func.count()).group_by(db.CheckIn.status)).all())
        notes = dict(s.execute(select(db.NotificationLog.status, func.count())
                               .where(db.NotificationLog.created >= week).group_by(db.NotificationLog.status)).all())
        logged = count(select(func.count(db.AlertRecord.id)))
        reports = dict(s.execute(select(db.Report.status, func.count()).group_by(db.Report.status)).all())
    ai_calls = sum(len([t for t in v if time.time() - t < 86400]) for v in ai._used.values())
    return {
        'users': users, 'trips': trips, 'upcoming_trips': upcoming, 'family_links': shared,
        'checkins': {'running': ci.get('open', 0) + ci.get('reminded', 0), 'overdue_now': ci.get('alerted', 0),
                     'all': sum(ci.values())},
        'messages_7d': notes,
        'warnings': {'in_force': len(live.STORE.active()), 'logged': logged, 'checked': live.STORE.updated or None},
        'ai': {'enabled': ai.enabled(), 'calls_24h': ai_calls},
        'reports': reports,
        'sources': sources.snapshot(),
        'role': role_of(user),
    }


@router.get('/notifications')
def notifications(user: db.User = Depends(ADMIN), limit: int = Query(100, ge=1, le=500)):
    return {'items': notify.recent(None, limit)}


@router.get('/audit')
def audit_log(user: db.User = Depends(ADMIN), limit: int = Query(100, ge=1, le=500)):
    with db.session() as s:
        rows = s.scalars(select(db.AuditLog).order_by(db.AuditLog.id.desc()).limit(limit))
        return {'items': [{'id': r.id, 'created': r.created.isoformat(), 'actor': r.actor, 'action': r.action,
                           'target': r.target, 'detail': r.detail} for r in rows]}


@router.get('/users')
def users(user: db.User = Depends(ADMIN), q: str | None = Query(None, max_length=80),
          limit: int = Query(50, ge=1, le=200)):
    with db.session() as s:
        stmt = select(db.User).order_by(db.User.id.desc()).limit(limit)
        if q:
            stmt = stmt.where(or_(db.User.email.ilike(f'%{q.strip()}%'), db.User.phone.ilike(f'%{q.strip()}%')))
        out = []
        for u in s.scalars(stmt):
            n = s.scalar(select(func.count(db.Trip.id)).where(db.Trip.user_id == u.id)) or 0
            out.append({'id': u.id, 'who': who(u), 'role': role_of(u), 'role_from_settings': bool(u.email and u.email.lower() in settings.admin_emails),
                'created': u.created.isoformat() if u.created else None, 'trips': n})
        return {'items': out}


class RoleIn(BaseModel):
    role: str | None = None


@router.post('/users/{uid}/role')
def set_role(uid: int, body: RoleIn, user: db.User = Depends(ADMIN)):
    if body.role not in (None, 'moderator', 'admin'):
        raise HTTPException(400, 'Role must be admin, moderator or none.')
    with db.session() as s:
        target = s.get(db.User, uid)
        if target is None:
            raise HTTPException(404, 'No such user.')
        before = role_of(target)
        if target.id == user.id and body.role != 'admin':
            others = [u for u in s.scalars(select(db.User).where(db.User.id != user.id)) if role_of(u) == 'admin']
            if not others:
                raise HTTPException(400, 'You are the only admin. Make someone else an admin first.')
        target.role = body.role
        label = who(target)
    audit(user, 'role_change', f'user {uid} ({label})', before=before, after=body.role)
    return {'id': uid, 'role': body.role}
