"""Swiggy Instamart MCP client for the trip kit.

Follows the Builders Club docs:
- One MCP session per traveller, reused across calls (no new handshake per tool call).
- Data is read from `structuredContent`, falling back to the JSON envelope in `content`.
- Reads and cart updates are retried: 429 waits for Retry-After, 5xx and network errors back off
  (0.5 s, 1 s, 2 s), all within a 30-second budget. A 401 refreshes the token once.
- `checkout` is never retried. If its result is lost, we look at `get_orders` and otherwise tell the
  traveller to check the Swiggy app before trying again. `confirmDuplicate` is never set by this code.
- No AI model sees Swiggy data. Product choice is rule-based (see matching.py).
"""
from __future__ import annotations

import asyncio
import json
import logging
import random
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.shared._httpx_utils import create_mcp_http_client
from mcp.shared.exceptions import McpError

from .oauth import NeedsSignIn, TokenStore

log = logging.getLogger('aagah.instamart')

READS = {'get_addresses', 'search_products', 'get_cart', 'get_orders', 'get_delivery_status', 'track_order',
         'get_payment_options', 'your_go_to_items', 'check_payment_status'}
CART = {'update_cart', 'clear_cart'}          # set absolute state, so the same call is safe to repeat
ORDER = {'checkout', 'create_address'}        # never retried: each call creates something
BUDGET_S = 30.0


class InstamartError(Exception):
    """A failure the traveller should see, in plain words."""


class ToolFailed(InstamartError):
    def __init__(self, message: str, report_id: str | None = None):
        super().__init__(message)
        self.report_id = report_id


class AuthExpired(InstamartError):
    pass


class RateLimited(InstamartError):
    def __init__(self, retry_after: float):
        super().__init__('Instamart is busy right now.')
        self.retry_after = retry_after


class Upstream(InstamartError):
    def __init__(self, status: int | None, detail: str = ''):
        super().__init__(f'Instamart did not respond properly ({status or "network"}). {detail}'.strip())
        self.status = status


class OrderUnknown(InstamartError):
    """Checkout failed in a way that leaves it unclear whether an order was placed."""


@dataclass
class ToolResult:
    data: dict | list
    summary: str | None  # human-readable text from `content`, e.g. the order confirmation message


def read_tool_data(result) -> ToolResult:
    structured = result.structuredContent
    text = next((b.text for b in result.content or [] if getattr(b, 'type', None) == 'text'), None)
    envelope = None
    if text:
        try:
            envelope = json.loads(text)
        except json.JSONDecodeError:
            pass

    def failed(p):
        return isinstance(p, dict) and p.get('success') is False and p.get('error') is not None

    if result.isError or failed(structured) or failed(envelope):
        error = (structured or {}).get('error') or (envelope or {}).get('error')
        message = error.get('message') if isinstance(error, dict) else error
        report_id = error.get('reportId') if isinstance(error, dict) else None
        raise ToolFailed(message or text or 'The request did not go through.', report_id)
    summary = text if envelope is None else (envelope.get('message') if isinstance(envelope, dict) else None)
    if structured:
        return ToolResult(structured, summary)
    if isinstance(envelope, dict):
        siblings = {k: v for k, v in envelope.items() if k not in ('success', 'message', 'data')}
        if 'data' not in envelope:
            return ToolResult(siblings, summary)
        data = envelope['data']
        return ToolResult({**siblings, **data} if isinstance(data, dict) else data, summary)
    raise ToolFailed('Instamart sent a reply this app could not read.')


def _leaves(exc: BaseException):
    if isinstance(exc, BaseExceptionGroup):
        for e in exc.exceptions:
            yield from _leaves(e)
    else:
        yield exc


def classify(exc: BaseException) -> InstamartError:
    """Map transport and protocol errors to the buckets in Swiggy's error guide."""
    for e in _leaves(exc):
        if isinstance(e, InstamartError):
            return e
        if isinstance(e, httpx.HTTPStatusError):
            code = e.response.status_code
            if code in (401, 419):
                return AuthExpired('Your Instamart sign-in has expired.')
            if code == 403:
                return AuthExpired('Instamart refused access for this sign-in.')
            if code == 429:
                try:
                    wait = float(e.response.headers.get('Retry-After', 30))
                except ValueError:
                    wait = 30.0
                return RateLimited(wait)
            if code >= 500:
                return Upstream(code)
            return ToolFailed(f'Instamart rejected the request ({code}).')
        if isinstance(e, McpError):
            code, msg = e.error.code, e.error.message or ''
            if code == -32001:
                return AuthExpired('Your Instamart sign-in has expired.')
            if code == -32000 and any(w in msg.lower() for w in ('too many', 'rate')):
                return RateLimited(30.0)
            if code in (-32603, -32000, 408):
                return Upstream(None, msg)
            return ToolFailed(msg or 'The request did not go through.')
        if isinstance(e, (httpx.TransportError, TimeoutError, ConnectionError, OSError)):
            return Upstream(None)
    return Upstream(None, type(exc).__name__)


class InstamartConnection:
    """One long-lived MCP session for one traveller.

    anyio cancel scopes belong to the task that opened them, so the session is opened and closed by a
    dedicated owner task; web requests hand it calls through a queue.
    """

    def __init__(self, url: str, tokens: TokenStore, *, call_timeout_s: float = 30.0):
        self.url, self.tokens, self.call_timeout_s = url, tokens, call_timeout_s
        self._task: asyncio.Task | None = None
        self._queue: asyncio.Queue | None = None
        self._token: str | None = None
        self._lock = asyncio.Lock()

    @property
    def is_open(self) -> bool:
        return self._task is not None and not self._task.done()

    async def _ensure(self) -> None:
        async with self._lock:
            token = await self.tokens.access_token()
            if self.is_open and token == self._token:
                return
            await self._close_locked()
            self._token, self._queue = token, asyncio.Queue()
            ready = asyncio.get_running_loop().create_future()
            self._task = asyncio.create_task(self._owner(token, self._queue, ready))
            await ready

    async def _owner(self, token: str, queue: asyncio.Queue, ready: asyncio.Future) -> None:
        current = None
        try:
            http = create_mcp_http_client(headers={'Authorization': f'Bearer {token}'},
                                          timeout=httpx.Timeout(self.call_timeout_s, read=self.call_timeout_s))
            async with http, streamable_http_client(self.url, http_client=http) as (read, write, _), \
                    ClientSession(read, write) as session:
                await session.initialize()
                ready.set_result(True)
                while True:
                    current = await queue.get()
                    if current is None:
                        return
                    tool, args, fut = current
                    try:
                        res = await session.call_tool(tool, args,
                                                      read_timeout_seconds=timedelta(seconds=self.call_timeout_s))
                        if not fut.done():
                            fut.set_result(res)
                    except McpError as e:   # protocol-level error; the session itself is still usable
                        if not fut.done():
                            fut.set_exception(classify(e))
                    current = None
        except BaseException as e:  # noqa: BLE001 - the transport tears down with an exception group
            err = classify(e) if not isinstance(e, asyncio.CancelledError) else Upstream(None, 'Connection closed.')
            if not ready.done():
                ready.set_exception(err)
            if current is not None and not current[2].done():
                current[2].set_exception(err)
            while not queue.empty():
                job = queue.get_nowait()
                if job and not job[2].done():
                    job[2].set_exception(err)
            if isinstance(e, asyncio.CancelledError):
                raise

    async def _close_locked(self) -> None:
        if self._task and not self._task.done() and self._queue is not None:
            self._queue.put_nowait(None)
            try:
                await asyncio.wait_for(asyncio.shield(self._task), timeout=5)
            except (asyncio.TimeoutError, Exception):  # noqa: BLE001
                self._task.cancel()
        self._task = None

    async def close(self) -> None:
        async with self._lock:
            await self._close_locked()

    async def _call_once(self, tool: str, args: dict) -> ToolResult:
        await self._ensure()
        fut = asyncio.get_running_loop().create_future()
        self._queue.put_nowait((tool, args, fut))
        cid = uuid.uuid4().hex[:12]
        t0 = time.monotonic()
        try:
            res = await fut
            out = read_tool_data(res)
            log.info('mcp_tool_call tool=%s correlation_id=%s duration_ms=%d status=ok',
                     tool, cid, (time.monotonic() - t0) * 1000)
            return out
        except BaseException as e:
            log.info('mcp_tool_call tool=%s correlation_id=%s duration_ms=%d status=%s',
                     tool, cid, (time.monotonic() - t0) * 1000, type(e).__name__)
            raise

    async def call(self, tool: str, args: dict | None = None) -> ToolResult:
        args = args or {}
        deadline = time.monotonic() + BUDGET_S
        attempt, refreshed = 0, False
        while True:
            try:
                return await self._call_once(tool, args)
            except AuthExpired:
                if tool in ORDER:
                    raise AuthExpired('Your Instamart sign-in expired before the order was sent. Nothing was '
                                      'ordered. Connect again, then place the order.')
                if refreshed:
                    raise
                refreshed = True
                await self.tokens.refresh()   # raises NeedsSignIn if the refresh token is no good
            except RateLimited as e:
                if tool in ORDER or time.monotonic() + e.retry_after > deadline:
                    raise
                await asyncio.sleep(e.retry_after)
            except Upstream:
                if tool in ORDER:
                    raise
                attempt += 1
                wait = 0.5 * 2 ** (attempt - 1) * (1 + 0.3 * random.random())
                if attempt >= 4 or time.monotonic() + wait > deadline:
                    raise
                await asyncio.sleep(wait)


async def place_order(conn: InstamartConnection, address_id: str, payment_method: str,
                      cart_total: float | None, extra: dict | None = None) -> ToolResult:
    """Call checkout exactly once. Must only run after the traveller has confirmed items, total and address."""
    started = time.time()
    try:
        return await conn.call('checkout', {'addressId': address_id, 'paymentMethod': payment_method, **(extra or {})})
    except (Upstream, RateLimited) as e:
        if isinstance(e, RateLimited):   # the gateway turned the call away; no order was created
            raise InstamartError('Instamart is busy. Nothing was ordered. Please try again in a minute.')
        await asyncio.sleep(3)
        try:
            recent = await find_recent_order(conn, started, cart_total)
        except InstamartError:
            recent = None
        if recent:
            return ToolResult(recent, None)
        raise OrderUnknown('We could not confirm whether your order went through. Please check your orders '
                           'in the Swiggy app before trying again, so you are not charged twice.')


async def find_recent_order(conn: InstamartConnection, since: float, cart_total: float | None) -> dict | None:
    data = (await conn.call('get_orders', {'count': 10, 'orderType': 'INSTAMART', 'activeOnly': True})).data
    for o in data.get('orders', []):
        try:
            when = datetime.fromisoformat((o.get('createdAt') or '').replace('Z', '+00:00'))
        except ValueError:
            continue
        ts = (when if when.tzinfo else when.replace(tzinfo=timezone.utc)).timestamp()
        if ts >= since - 120 and (cart_total is None or abs(float(o.get('totalAmount', 0)) - cart_total) < 1):
            return {'orderId': o['orderId'], 'status': o.get('status'), 'recovered': True}
    return None


__all__ = ['InstamartConnection', 'InstamartError', 'ToolFailed', 'AuthExpired', 'RateLimited', 'Upstream',
           'OrderUnknown', 'NeedsSignIn', 'read_tool_data', 'place_order']
