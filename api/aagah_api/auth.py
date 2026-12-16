"""Sign-in with Google, an email link or an SMS code. Sessions are random tokens in an httpOnly cookie."""
from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import re
import secrets
import time
import urllib.parse

import httpx
from email_validator import EmailNotValidError, validate_email
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from itsdangerous import BadSignature, URLSafeTimedSerializer
from pydantic import BaseModel, Field
from sqlalchemy import delete, select

from . import mailer, sms
from .config import settings
from .db import LoginToken, PhoneCode, SessionRow, User, get_or_create_phone_user, get_or_create_user, now, session

router = APIRouter(prefix='/api')
COOKIE = 'aagah_session'
LINK_MINUTES = 20
_signer = URLSafeTimedSerializer(settings.google_client_secret or 'aagah-dev-secret', salt='google-state')
_sent: dict[str, list[float]] = {}


def _safe_next(url: str | None) -> str:
    return url if url and url.startswith('/') and not url.startswith('//') else '/'


def current_user(request: Request) -> User | None:
    sid = request.cookies.get(COOKIE)
    if not sid:
        return None
    with session() as s:
        row = s.get(SessionRow, sid)
        if row is None or row.expires.replace(tzinfo=row.expires.tzinfo or dt.timezone.utc) < now():
            return None
        return s.get(User, row.user_id)


def require_user(request: Request) -> User:
    u = current_user(request)
    if u is None:
        raise HTTPException(401, 'Sign in to continue.')
    return u


def _start_session(resp, user_id: int):
    with session() as s:
        row = SessionRow(user_id=user_id, expires=now() + dt.timedelta(days=settings.session_days))
        s.add(row)
        s.flush()
        sid = row.id
    resp.set_cookie(COOKIE, sid, max_age=settings.session_days * 86400, httponly=True, samesite='lax',
                    secure=settings.secure_cookies, path='/')
    return resp


def user_json(u: User | None) -> dict | None:
    if u is None:
        return None
    return {'id': u.id, 'email': u.email, 'phone': u.phone, 'name': u.name, 'language': u.language}


@router.get('/me')
def me(request: Request):
    return {'user': user_json(current_user(request)), 'google': bool(settings.google_client_id),
            'dev': settings.dev_mode}


class MePatch(BaseModel):
    name: str | None = None
    language: str | None = None


@router.patch('/me')
def update_me(body: MePatch, user: User = Depends(require_user)):
    with session() as s:
        u = s.get(User, user.id)
        if body.name is not None:
            u.name = body.name.strip()[:200] or None
        if body.language in ('en', 'hi'):
            u.language = body.language
        return {'user': user_json(u)}


DEFAULT_PREFS = {'trip_warnings': True, 'checkin_reminders': True, 'quiet': False, 'quiet_start': 22, 'quiet_end': 7}


def prefs_of(u: User | None) -> dict:
    return {**DEFAULT_PREFS, **((u.prefs if u else None) or {})}


def in_quiet_hours(p: dict, at: dt.datetime | None = None) -> bool:
    """Quiet hours in India time. They hold back non-urgent warnings only; check-in reminders and Severe or
    Extreme warnings always go through."""
    if not p.get('quiet'):
        return False
    h = (at or now()).astimezone(dt.timezone(dt.timedelta(hours=5, minutes=30))).hour
    a, b = int(p['quiet_start']), int(p['quiet_end'])
    return (a <= h or h < b) if a > b else (a <= h < b)


class PrefsIn(BaseModel):
    trip_warnings: bool | None = None
    checkin_reminders: bool | None = None
    quiet: bool | None = None
    quiet_start: int | None = Field(default=None, ge=0, le=23)
    quiet_end: int | None = Field(default=None, ge=0, le=23)


@router.get('/me/prefs')
def get_prefs(user: User = Depends(require_user)):
    return prefs_of(user)


@router.patch('/me/prefs')
def set_prefs(body: PrefsIn, user: User = Depends(require_user)):
    with session() as s:
        u = s.get(User, user.id)
        u.prefs = {**prefs_of(u), **body.model_dump(exclude_none=True)}
        return prefs_of(u)


@router.delete('/me')
def delete_me(user: User = Depends(require_user)):
    with session() as s:
        s.delete(s.get(User, user.id))
    resp = JSONResponse({'deleted': True})
    resp.delete_cookie(COOKIE, path='/')
    return resp


class EmailIn(BaseModel):
    email: str
    next: str | None = '/'


@router.post('/auth/email')
async def email_link(body: EmailIn):
    try:
        email = validate_email(body.email, check_deliverability=False).normalized.lower()
    except EmailNotValidError:
        raise HTTPException(400, 'Enter a valid email address.')
    recent = [t for t in _sent.get(email, []) if time.time() - t < 3600]
    if recent and time.time() - recent[-1] < 30 or len(recent) >= 10:
        raise HTTPException(429, 'We just sent a link. Check your inbox, or try again in a minute.')
    _sent[email] = recent + [time.time()]
    with session() as s:
        t = LoginToken(email=email, next_url=_safe_next(body.next))
        s.add(t)
        s.flush()
        link = f'{settings.base_url}/api/auth/email/verify?token={t.id}'
    await mailer.send(email, 'Your Aagah sign-in link',
                      f'Open this link to sign in to Aagah:\n\n{link}\n\nIt works once and expires in {LINK_MINUTES} '
                      f'minutes. If you did not ask for it, ignore this email.')
    out = {'sent': True}
    if settings.dev_mode and not settings.smtp_host:
        out['dev_link'] = link       # local development only: no mail server configured
    return out


PHONE_RE = re.compile(r'^[6-9]\d{9}$')
CODE_MINUTES = 10
MAX_TRIES = 5
_texted: dict[str, list[float]] = {}
_texted_ip: dict[str, list[float]] = {}


def normal_phone(raw: str) -> str | None:
    """Indian mobile numbers only: 10 digits starting 6 to 9, with or without +91 or a leading 0."""
    d = re.sub(r'[\s\-()]', '', raw or '')
    d = re.sub(r'^(\+?91|0)(?=\d{10}$)', '', d)
    return f'+91{d}' if PHONE_RE.match(d) else None


def _hash(salt: str, code: str) -> str:
    return hashlib.sha256(f'{salt}:{code}'.encode()).hexdigest()


class PhoneIn(BaseModel):
    phone: str
    next: str | None = '/'


@router.post('/auth/phone')
async def phone_code(body: PhoneIn, request: Request):
    phone = normal_phone(body.phone)
    if not phone:
        raise HTTPException(400, 'Enter a 10-digit Indian mobile number.')
    ip = request.client.host if request.client else '-'
    t = time.time()
    recent = [x for x in _texted.get(phone, []) if t - x < 3600]
    by_ip = [x for x in _texted_ip.get(ip, []) if t - x < 3600]
    if recent and t - recent[-1] < 30 or len(recent) >= 5 or len(by_ip) >= 20:
        raise HTTPException(429, 'We just sent a code. Wait a minute before asking for another.')
    _texted[phone], _texted_ip[ip] = recent + [t], by_ip + [t]
    code = f'{secrets.randbelow(1_000_000):06d}'
    salt = secrets.token_hex(8)
    with session() as s:
        for old in s.scalars(select(PhoneCode).where(PhoneCode.phone == phone, PhoneCode.used.is_(False))):
            old.used = True                     # only the newest code works
        s.add(PhoneCode(phone=phone, salt=salt, code_hash=_hash(salt, code), next_url=_safe_next(body.next)))
    try:
        await sms.send_code(phone, code)
    except sms.SmsError as e:
        raise HTTPException(502, str(e))
    out = {'sent': True, 'phone': f'{phone[:3]} {phone[3:8]} {phone[8:]}', 'minutes': CODE_MINUTES}
    if settings.dev_mode and not sms.configured():
        out['dev_code'] = code                  # local development only: no SMS provider set up
    return out


class PhoneVerifyIn(BaseModel):
    phone: str
    code: str


@router.post('/auth/phone/verify')
def phone_verify(body: PhoneVerifyIn):
    phone = normal_phone(body.phone)
    code = re.sub(r'\D', '', body.code or '')
    if not phone or len(code) != 6:
        raise HTTPException(400, 'Enter the 6-digit code from the SMS.')
    with session() as s:
        row = s.scalar(select(PhoneCode).where(PhoneCode.phone == phone, PhoneCode.used.is_(False))
                       .order_by(PhoneCode.id.desc()))
        created = row.created.replace(tzinfo=row.created.tzinfo or dt.timezone.utc) if row else None
        if row is None or now() - created > dt.timedelta(minutes=CODE_MINUTES) or row.attempts >= MAX_TRIES:
            raise HTTPException(400, 'That code has expired. Ask for a new one.')
        row.attempts += 1
        if not hmac.compare_digest(row.code_hash, _hash(row.salt, code)):
            left = MAX_TRIES - row.attempts
            s.commit()
            raise HTTPException(400, f'That code is not right. {left} tries left.' if left else
                                'That code is not right. Ask for a new one.')
        row.used = True
        u = get_or_create_phone_user(s, phone)
        uid, nxt = u.id, row.next_url
    return _start_session(JSONResponse({'signed_in': True, 'next': nxt}), uid)


@router.get('/auth/email/verify')
def email_verify(token: str):
    with session() as s:
        t = s.get(LoginToken, token)
        fresh = t and not t.used and (now() - t.created.replace(tzinfo=t.created.tzinfo or dt.timezone.utc)
                                      < dt.timedelta(minutes=LINK_MINUTES))
        if not fresh:
            return RedirectResponse('/signin?error=expired', 303)
        t.used = True
        u = get_or_create_user(s, t.email)
        uid, nxt = u.id, t.next_url
    return _start_session(RedirectResponse(nxt, 303), uid)


@router.get('/auth/google/start')
def google_start(next: str | None = '/'):
    if not settings.google_client_id:
        return RedirectResponse('/signin?error=google_off', 303)
    state = _signer.dumps({'next': _safe_next(next)})
    q = urllib.parse.urlencode({'client_id': settings.google_client_id, 'response_type': 'code',
                                'redirect_uri': f'{settings.base_url}/api/auth/google/callback',
                                'scope': 'openid email profile', 'state': state, 'prompt': 'select_account'})
    return RedirectResponse(f'https://accounts.google.com/o/oauth2/v2/auth?{q}', 303)


@router.get('/auth/google/callback')
async def google_callback(code: str | None = None, state: str | None = None, error: str | None = None):
    if error or not code or not state:
        return RedirectResponse('/signin?error=google_cancelled', 303)
    try:
        nxt = _signer.loads(state, max_age=900)['next']
    except BadSignature:
        return RedirectResponse('/signin?error=google_state', 303)
    async with httpx.AsyncClient(timeout=20) as c:
        tok = await c.post('https://oauth2.googleapis.com/token', data={
            'code': code, 'client_id': settings.google_client_id, 'client_secret': settings.google_client_secret,
            'redirect_uri': f'{settings.base_url}/api/auth/google/callback', 'grant_type': 'authorization_code'})
        if tok.status_code != 200:
            return RedirectResponse('/signin?error=google_token', 303)
        info = await c.get('https://openidconnect.googleapis.com/v1/userinfo',
                           headers={'Authorization': f"Bearer {tok.json()['access_token']}"})
    data = info.json() if info.status_code == 200 else {}
    if not data.get('email') or not data.get('email_verified'):
        return RedirectResponse('/signin?error=google_email', 303)
    with session() as s:
        u = get_or_create_user(s, data['email'], data.get('name'), data.get('sub'))
        uid = u.id
    return _start_session(RedirectResponse(nxt, 303), uid)


@router.post('/auth/logout')
def logout(request: Request):
    sid = request.cookies.get(COOKIE)
    if sid:
        with session() as s:
            s.execute(delete(SessionRow).where(SessionRow.id == sid))
    resp = JSONResponse({'ok': True})
    resp.delete_cookie(COOKIE, path='/')
    return resp


@router.post('/auth/logout-all')
def logout_all(user: User = Depends(require_user)):
    """Sign out of every device: deletes all of this account's sessions, including this one."""
    with session() as s:
        n = s.execute(delete(SessionRow).where(SessionRow.user_id == user.id)).rowcount
    resp = JSONResponse({'ok': True, 'sessions_ended': n})
    resp.delete_cookie(COOKIE, path='/')
    return resp


def prune_sessions() -> None:
    with session() as s:
        s.execute(delete(SessionRow).where(SessionRow.expires < now()))
        s.execute(delete(LoginToken).where(LoginToken.created < now() - dt.timedelta(days=1)))
