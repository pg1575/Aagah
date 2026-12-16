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


async def send(to: str, subject: str, text: str) -> None:
    OUTBOX.append({'to': to, 'subject': subject, 'text': text})
    del OUTBOX[:-50]
    if not settings.smtp_host:
        log.info('EMAIL to=%s subject=%s\n%s', to, subject, text)
        return
    await asyncio.to_thread(_send_sync, to, subject, text)
