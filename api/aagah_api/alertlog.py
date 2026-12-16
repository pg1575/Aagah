"""The alert log: every official warning seen, with its lifecycle, and the filters behind the alert centre.

Lifecycle of a warning (status):
  active      in force now: not past its expiry, not updated or cancelled by a later message
  updated     a later message from the authorities replaced it (that newer message is what counts)
  cancelled   the authorities withdrew it
  expired     its own expiry time has passed
  exercise    a test or drill message (CAP status other than Actual); never shown as a real warning

The official severity is always the one in the message. Aagah's colour group ('level') sits beside it.
"""
from __future__ import annotations

import datetime as dt
import logging

from sqlalchemy import or_, select

from . import db
from .live import LEVEL, Alert

log = logging.getLogger('aagah.alertlog')
STATUSES = ('active', 'updated', 'cancelled', 'expired', 'exercise')


def _bbox(a: Alert) -> list[float]:
    pts = [pt for ring in a.polygons for pt in ring]
    if not pts:
        return []
    lats, lons = [p[0] for p in pts], [p[1] for p in pts]
    return [round(min(lons), 4), round(min(lats), 4), round(max(lons), 4), round(max(lats), 4)]


def record(alerts: list[Alert], still_listed: set[str] | None = None) -> None:
    """Save newly seen warnings and apply any Update/Cancel they carry. Safe to call with the same message twice."""
    now = db.now()
    with db.session() as s:
        for a in alerts:
            row = s.get(db.AlertRecord, a.id)
            if row is None:
                s.add(db.AlertRecord(
                    id=a.id, cap_id=a.cap_id, msg_type=a.msg_type, cap_status=a.status, references=list(a.references),
                    event=a.event, severity=a.severity, urgency=a.urgency, certainty=a.certainty, headline=a.headline,
                    description=a.description, instruction=a.instruction, sender=a.sender, area=a.area,
                    language=a.language, sent=a.sent, effective=a.effective, expires=a.expires, bbox=_bbox(a),
                    first_seen=now, last_seen=now))
            else:
                row.last_seen = now
        s.flush()
        for a in alerts:
            if a.msg_type not in ('Update', 'Cancel') or a.status != 'Actual':
                continue
            how = 'cancelled' if a.msg_type == 'Cancel' else 'updated'
            refs = [r for r in a.references if r and r != a.cap_id]
            if not refs:
                continue
            for old in s.scalars(select(db.AlertRecord).where(db.AlertRecord.cap_id.in_(refs))):
                if old.id != a.id and old.replaced_by is None:
                    old.replaced_by, old.replaced_how = a.id, how
        if still_listed:
            for row in s.scalars(select(db.AlertRecord).where(db.AlertRecord.id.in_(list(still_listed)))):
                row.last_seen = now


def _parse(t: str | None) -> dt.datetime | None:
    if not t:
        return None
    try:
        d = dt.datetime.fromisoformat(t)
        return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)
    except ValueError:
        return None


def status_of(r: db.AlertRecord, now: dt.datetime | None = None) -> str:
    now = now or db.now()
    if r.cap_status != 'Actual':
        return 'exercise'
    if r.msg_type == 'Cancel' or r.replaced_how == 'cancelled':
        return 'cancelled'
    if r.replaced_how == 'updated':
        return 'updated'
    exp = _parse(r.expires)
    if exp is not None and exp <= now:
        return 'expired'
    return 'active'


def public(r: db.AlertRecord, now: dt.datetime | None = None) -> dict:
    return {'id': r.id, 'cap_id': r.cap_id, 'msg_type': r.msg_type, 'event': r.event, 'severity': r.severity,
            'level': LEVEL.get(r.severity, 'unknown'), 'urgency': r.urgency, 'certainty': r.certainty,
            'headline': r.headline, 'description': r.description, 'instruction': r.instruction, 'sender': r.sender,
            'area': r.area, 'language': r.language, 'sent': r.sent, 'effective': r.effective, 'expires': r.expires,
            'references': r.references or [], 'bbox': r.bbox or None,
            'first_seen': r.first_seen.isoformat() if r.first_seen else None,
            'last_seen': r.last_seen.isoformat() if r.last_seen else None,
            'replaced_by': r.replaced_by, 'replaced_how': r.replaced_how, 'status': status_of(r, now)}


def search(*, status: str | None = None, severity: list[str] | None = None, event: str | None = None,
           sender: str | None = None, q: str | None = None, days: int = 7, lat: float | None = None,
           lon: float | None = None, limit: int = 50, offset: int = 0) -> dict:
    """Filter the log. Status is worked out from the data at the time of asking, so it is never stale."""
    now = db.now()
    since = now - dt.timedelta(days=days)
    with db.session() as s:
        stmt = select(db.AlertRecord).where(db.AlertRecord.first_seen >= since)
        if severity:
            stmt = stmt.where(db.AlertRecord.severity.in_(severity))
        if event:
            stmt = stmt.where(db.AlertRecord.event == event)
        if sender:
            stmt = stmt.where(db.AlertRecord.sender == sender)
        if q:
            like = f'%{q.strip()}%'
            stmt = stmt.where(or_(db.AlertRecord.area.ilike(like), db.AlertRecord.headline.ilike(like),
                                  db.AlertRecord.event.ilike(like), db.AlertRecord.sender.ilike(like)))
        rows = list(s.scalars(stmt))
        items = [public(r, now) for r in rows]
    if lat is not None and lon is not None:
        # rough box test here; the live list does the exact polygon test for "where I am"
        items = [i for i in items if i['bbox'] and i['bbox'][0] <= lon <= i['bbox'][2] and i['bbox'][1] <= lat <= i['bbox'][3]]
    facets = {'status': _count(items, 'status'), 'severity': _count(items, 'severity'),
              'event': _count(items, 'event'), 'sender': _count(items, 'sender')}
    if status and status != 'all':
        items = [i for i in items if i['status'] == status]
    elif not status:
        items = [i for i in items if i['status'] != 'exercise']
    order = {'Extreme': 4, 'Severe': 3, 'Moderate': 2, 'Minor': 1}
    items.sort(key=lambda i: (i['status'] == 'active', order.get(i['severity'], 0), i['sent'] or ''), reverse=True)
    return {'total': len(items), 'items': items[offset:offset + limit], 'facets': facets, 'days': days,
            'statuses': STATUSES}


def _count(items: list[dict], key: str) -> dict[str, int]:
    out: dict[str, int] = {}
    for i in items:
        k = i[key] or 'Not stated'
        out[k] = out.get(k, 0) + 1
    return dict(sorted(out.items(), key=lambda kv: -kv[1]))


def get(ident: str) -> dict | None:
    """One warning with the messages before and after it (the revision chain)."""
    with db.session() as s:
        r = s.get(db.AlertRecord, ident)
        if r is None:
            return None
        out = public(r)
        chain = []
        if r.references:
            for old in s.scalars(select(db.AlertRecord).where(db.AlertRecord.cap_id.in_(r.references))):
                if old.id != r.id:
                    chain.append({**_brief(old), 'relation': 'earlier'})
        nxt = r.replaced_by
        seen = {r.id}
        while nxt and nxt not in seen:
            seen.add(nxt)
            n = s.get(db.AlertRecord, nxt)
            if n is None:
                break
            chain.append({**_brief(n), 'relation': 'later'})
            nxt = n.replaced_by
        out['chain'] = chain
        return out


def _brief(r: db.AlertRecord) -> dict:
    return {'id': r.id, 'msg_type': r.msg_type, 'severity': r.severity, 'headline': r.headline, 'sent': r.sent,
            'status': status_of(r)}
