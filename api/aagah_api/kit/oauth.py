"""OAuth 2.1 with PKCE for Swiggy MCP, as described on the Builders Club "Authenticate" page.

- Discovery: /.well-known/oauth-protected-resource on the MCP host names the authorization server,
  whose /.well-known/oauth-authorization-server lists the endpoints. Falls back to the documented
  paths (/auth/authorize, /auth/token, /auth/register).
- Dynamic Client Registration (RFC 7591): no client secret, nothing to apply for.
- Token requests are JSON bodies, as in Swiggy's examples.
- Tokens live in server memory only. They are never logged or written to disk.
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import secrets
import time
import urllib.parse
from dataclasses import dataclass

import httpx

SCOPE = 'mcp:tools'
REFRESH_EARLY_S = 60


class NeedsSignIn(Exception):
    """The refresh token is expired or revoked: the traveller must sign in again."""


@dataclass
class AuthServer:
    authorization_endpoint: str
    token_endpoint: str
    registration_endpoint: str


@dataclass
class Tokens:
    access_token: str
    refresh_token: str | None
    expires_at: float
    scope: str | None = None

    @classmethod
    def from_response(cls, body: dict, old_refresh: str | None = None) -> 'Tokens':
        return cls(access_token=body['access_token'], refresh_token=body.get('refresh_token') or old_refresh,
                   expires_at=time.time() + float(body.get('expires_in') or 3600), scope=body.get('scope'))

    def __repr__(self) -> str:  # keep tokens out of logs and tracebacks
        return f'Tokens(expires_in={int(self.expires_at - time.time())}s)'


def _origin(url: str) -> str:
    u = urllib.parse.urlsplit(url)
    return f'{u.scheme}://{u.netloc}'


async def discover(mcp_url: str, http: httpx.AsyncClient) -> AuthServer:
    origin = _origin(mcp_url)
    issuer = origin
    try:
        r = await http.get(f'{origin}/.well-known/oauth-protected-resource')
        if r.status_code == 200 and r.json().get('authorization_servers'):
            issuer = r.json()['authorization_servers'][0].rstrip('/')
    except (httpx.HTTPError, ValueError):
        pass
    meta = {}
    try:
        r = await http.get(f'{_origin(issuer)}/.well-known/oauth-authorization-server')
        if r.status_code == 200:
            meta = r.json()
    except (httpx.HTTPError, ValueError):
        pass
    base = _origin(issuer)
    return AuthServer(authorization_endpoint=meta.get('authorization_endpoint', f'{base}/auth/authorize'),
                      token_endpoint=meta.get('token_endpoint', f'{base}/auth/token'),
                      registration_endpoint=meta.get('registration_endpoint', f'{base}/auth/register'))


async def register_client(server: AuthServer, redirect_uri: str, client_name: str, http: httpx.AsyncClient) -> str:
    r = await http.post(server.registration_endpoint, json={
        'client_name': client_name, 'redirect_uris': [redirect_uri],
        'grant_types': ['authorization_code', 'refresh_token'], 'response_types': ['code'],
        'token_endpoint_auth_method': 'none', 'scope': SCOPE})
    r.raise_for_status()
    return r.json()['client_id']


def pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
    return verifier, challenge


def authorize_url(server: AuthServer, client_id: str, redirect_uri: str, challenge: str, state: str) -> str:
    q = urllib.parse.urlencode({'response_type': 'code', 'client_id': client_id, 'redirect_uri': redirect_uri,
                                'code_challenge': challenge, 'code_challenge_method': 'S256', 'state': state,
                                'scope': SCOPE})
    return f'{server.authorization_endpoint}?{q}'


async def exchange_code(server: AuthServer, client_id: str, code: str, verifier: str, redirect_uri: str,
                        http: httpx.AsyncClient) -> Tokens:
    r = await http.post(server.token_endpoint, json={
        'grant_type': 'authorization_code', 'code': code, 'code_verifier': verifier,
        'redirect_uri': redirect_uri, 'client_id': client_id})
    if r.status_code != 200:
        raise NeedsSignIn(f'Sign-in failed ({r.status_code}). Please try again.')
    return Tokens.from_response(r.json())


class TokenStore:
    """Holds one traveller's tokens and refreshes them before they expire."""

    def __init__(self, server: AuthServer, tokens: Tokens, http: httpx.AsyncClient):
        self.server, self._tokens, self._http = server, tokens, http
        self._lock = asyncio.Lock()

    async def access_token(self) -> str:
        if self._tokens.expires_at - time.time() <= REFRESH_EARLY_S:
            await self.refresh(force=False)
        return self._tokens.access_token

    async def refresh(self, force: bool = True) -> None:
        stale = self._tokens.access_token
        async with self._lock:
            if self._tokens.access_token != stale:   # another request refreshed already
                return
            if not force and self._tokens.expires_at - time.time() > REFRESH_EARLY_S:
                return
            if not self._tokens.refresh_token:
                raise NeedsSignIn('Your Instamart sign-in has expired.')
            for attempt in range(3):
                r = await self._http.post(self.server.token_endpoint, json={
                    'grant_type': 'refresh_token', 'refresh_token': self._tokens.refresh_token})
                if r.status_code == 200:
                    self._tokens = Tokens.from_response(r.json(), old_refresh=self._tokens.refresh_token)
                    return
                if r.status_code >= 500 and attempt < 2:
                    await asyncio.sleep(0.5 * 2 ** attempt)
                    continue
                raise NeedsSignIn('Your Instamart sign-in has expired.')
