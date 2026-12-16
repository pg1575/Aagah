"""Sending messages and recording what happened to each one.

Rules: every attempt is written to `notifications`; a message with the same dedup key is never sent twice once it
was accepted (jobs can retry safely); a failed send is retried by the next job run, at most MAX_ATTEMPTS times.
'accepted' means the mail server or push service took the message. It does not mean anyone has read it.
"""
from __future__ import annotations

import logging

from sqlalchemy import select

from . import mailer
from .config import settings
from .db import Notification, session

log = logging.getLogger('aagah.notify')
MAX_ATTEMPTS = 3


def mask(addr: str) -> str:
    if '@' in addr:
        name, dom = addr.split('@', 1)
        return f'{name[:2]}…@{dom}'
    if addr.startswith('http'):
        return addr.split('/')[2]
    return addr[:3] + '…' + addr[-2:] if len(addr) > 6 else '…'


def _record(user_id, channel, purpose, target, key, status, detail) -> None:
    with session() as s:
        row = s.scalar(select(Notification).where(Notification.dedup_key == key))
        if row is None:
            s.add(Notification(user_id=user_id, channel=channel, purpose=purpose, target=mask(target),
                               dedup_key=key, status=status, detail=detail[:500]))
        else:
            row.status, row.detail, row.attempts = status, detail[:500], row.attempts + 1


def already_done(key: str) -> bool:
    with session() as s:
        row = s.scalar(select(Notification).where(Notification.dedup_key == key))
        return row is not None and (row.status in ('accepted', 'logged_only') or row.attempts >= MAX_ATTEMPTS)


async def email(user_id: int | None, purpose: str, to: str, subject: str, text: str, key: str) -> str:
    """Send one email unless this key was already sent. Returns accepted, logged_only, failed or skipped."""
    if already_done(key):
        return 'skipped'
    try:
        await mailer.send(to, subject, text)
        status = 'accepted' if settings.smtp_host else 'logged_only'
        detail = 'SMTP server accepted the message' if settings.smtp_host else 'No mail server set up: written to log'
    except Exception as e:  # noqa: BLE001 - any SMTP failure is recorded, never raised into the job
        status, detail = 'failed', f'{type(e).__name__}: {e}'
        log.warning('email %s to %s failed: %s', purpose, mask(to), detail)
    _record(user_id, 'email', purpose, to, key, status, detail)
    return status


def record_push(user_id: int, purpose: str, endpoint: str, key: str, ok: bool, detail: str) -> None:
    _record(user_id, 'push', purpose, endpoint, key, 'accepted' if ok else 'failed', detail)


def counts(statuses: list[str]) -> dict:
    out = {'accepted': 0, 'logged_only': 0, 'failed': 0, 'skipped': 0}
    for x in statuses:
        out[x] = out.get(x, 0) + 1
    return out
