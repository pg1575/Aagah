"""Email: sign-in links and check-in alerts. Without SMTP settings, messages are written to the server log
(and kept in OUTBOX for tests and the dev sign-in shortcut)."""
from __future__ import annotations

import asyncio
import logging
import smtplib
from email.message import EmailMessage

from .config import settings

log = logging.getLogger('aagah.mail')
OUTBOX: list[dict] = []


def _send_sync(to: str, subject: str, text: str) -> None:
    msg = EmailMessage()
    msg['From'], msg['To'], msg['Subject'] = settings.mail_from, to, subject
    msg.set_content(text)
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as s:
        s.starttls()
        if settings.smtp_user:
            s.login(settings.smtp_user, settings.smtp_password)
        s.send_message(msg)


async def send(to: str, subject: str, text: str, *, purpose: str = 'other', user_id: int | None = None) -> str:
    """Send one email. Returns 'sent', 'failed' or 'not_sent' (no mail server set up) and records it in the
    notification log. Never raises: one bad address must not stop the others."""
    from . import notify
    OUTBOX.append({'to': to, 'subject': subject, 'text': text})
    del OUTBOX[:-50]
    if not settings.smtp_host:
        log.info('EMAIL (not sent, no SMTP set up) subject=%s\n%s', subject, text)
        status, detail = 'not_sent', 'No mail server set up; written to the server log'
    else:
        try:
            await asyncio.to_thread(_send_sync, to, subject, text)
            status, detail = 'sent', 'Handed to the mail server'
        except Exception as e:  # noqa: BLE001
            log.warning('email failed: %r', e)
            status, detail = 'failed', type(e).__name__
    notify.record('email', purpose, to, status, detail, user_id)
    return status
