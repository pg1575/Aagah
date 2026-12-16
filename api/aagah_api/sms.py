"""Sending one-time sign-in codes by SMS.

India requires DLT registration for every business SMS: a registered entity, a sender ID and an approved
template. MSG91's OTP API takes the approved template's ID and fills in the code. Without a provider the
code is only logged, which is for development.
"""
from __future__ import annotations

import logging

from .config import settings
from .live import http

log = logging.getLogger('aagah.sms')
OUTBOX: list[tuple[str, str]] = []          # (phone, code), kept for tests


class SmsError(Exception):
    pass


def configured() -> bool:
    return settings.sms_provider == 'msg91' and bool(settings.msg91_auth_key and settings.msg91_template_id)


async def send_code(phone: str, code: str) -> None:
    OUTBOX.append((phone, code))
    del OUTBOX[:-50]
    if not configured():
        # Local testing only: the code goes to the server log, with the number masked.
        log.warning('No SMS provider set up: sign-in code for %s is %s', f'…{phone[-2:]}', code)
        return
    r = await http().post('https://control.msg91.com/api/v5/otp',
                          params={'template_id': settings.msg91_template_id, 'mobile': phone.lstrip('+'),
                                  'otp': code, 'otp_expiry': 10},
                          headers={'authkey': settings.msg91_auth_key, 'accept': 'application/json'}, timeout=15)
    body = {}
    try:
        body = r.json()
    except ValueError:
        pass
    if r.status_code >= 300 or body.get('type') == 'error':
        log.error('MSG91 refused the code for %s: %s %s', phone, r.status_code, body)
        raise SmsError('We could not send the code. Try again in a minute, or sign in with email.')
