"""The notification log: record each attempt to reach someone, with an honest status."""
from __future__ import annotations

import logging

from sqlalchemy import select

from . import db

log = logging.getLogger('aagah.notify')


def mask(to: str) -> str:
    to = (to or '').strip()
    if '@' in to:
        name, dom = to.split('@', 1)
        return f'{name[:1]}•••@{dom}'
    digits = ''.join(ch for ch in to if ch.isdigit())
    return f'•••{digits[-2:]}' if digits else (to[:12] + '…' if len(to) > 12 else to)


def record(channel: str, purpose: str, to: str, status: str, detail: str = '', user_id: int | None = None) -> None:
    try:
        with db.session() as s:
            s.add(db.NotificationLog(channel=channel, purpose=purpose, to_masked=mask(to), status=status,
                                     detail=(detail or '')[:300], user_id=user_id))
    except Exception:  # noqa: BLE001 - logging a message must never stop the message itself
        log.exception('could not write the notification log')


def recent(user_id: int | None = None, limit: int = 50) -> list[dict]:
    with db.session() as s:
        stmt = select(db.NotificationLog).order_by(db.NotificationLog.id.desc()).limit(limit)
        if user_id is not None:
            stmt = stmt.where(db.NotificationLog.user_id == user_id)
        return [{'id': n.id, 'created': n.created.isoformat(), 'channel': n.channel, 'purpose': n.purpose,
                 'to': n.to_masked, 'status': n.status, 'detail': n.detail} for n in s.scalars(stmt)]
