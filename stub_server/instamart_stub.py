"""Local stand-in for Swiggy's Instamart MCP server. NOT Swiggy.

Swiggy's Builders Club asks builders to wire their agent against a local stub first, record the flow,
then apply for staging. This stub mirrors the documented tool names, arguments and result shapes
(structuredContent for data, a text summary in content, error envelopes with isError) and a minimal
OAuth 2.1 + PKCE + Dynamic Client Registration flow, so the same client code later points at
mcp-staging.swiggy.com by changing one setting.

Made-up catalogue and test user. Nothing is ever charged or delivered.

Run:  python -m stub_server.instamart_stub      (serves http://127.0.0.1:8765)
"""
from __future__ import annotations

import base64
import hashlib
import html
import json
import os
import secrets
import time
import urllib.parse
from datetime import datetime, timezone

from mcp.server.fastmcp import Context, FastMCP
from mcp.types import CallToolResult, TextContent
from pydantic import BaseModel
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, RedirectResponse
from starlette.routing import Route

from .catalogue import ADDRESSES, variations

HOST = os.environ.get('STUB_HOST', '127.0.0.1')
PORT = int(os.environ.get('STUB_PORT', '8765'))
BASE = os.environ.get('STUB_BASE_URL', f'http://{HOST}:{PORT}')
MIN_ORDER = 99.0
HANDLING_FEE = 9.0
FREE_DELIVERY_FROM = 199.0
DELIVERY_FEE = 30.0
PAGE = 10

# ---------------------------------------------------------------- state (in memory, test only)
CLIENTS: dict[str, dict] = {}
CODES: dict[str, dict] = {}
TOKENS: dict[str, dict] = {}      # access token -> {user, exp}
REFRESH: dict[str, dict] = {}     # refresh token -> {user, client_id}
CARTS: dict[str, dict] = {}       # user -> {addressId, lines: {spinId: qty}}
ORDERS: dict[str, list] = {}
NEW_ADDRESSES: list[dict] = []   # created through create_address, with an 'owner'
PAYMENTS: dict[str, dict] = {}   # paymentId -> {orderId, user, status, amount, ts}
FAULTS: list[dict] = []           # injected failures for tests
CATALOGUE = list(variations())
VARIANTS = {v['spinId']: (p, v) for p in CATALOGUE for v in p['variations']}


def reset_state(full: bool = False) -> None:
    """Empty carts, orders and injected faults. `full` also forgets clients and sign-ins."""
    for d in (CARTS, ORDERS, PAYMENTS):
        d.clear()
    NEW_ADDRESSES.clear()
    FAULTS.clear()
    if full:
        for d in (CLIENTS, CODES, TOKENS, REFRESH):
            d.clear()


# ---------------------------------------------------------------- helpers
def ok(data: dict, summary: str) -> CallToolResult:
    return CallToolResult(content=[TextContent(type='text', text=summary)], structuredContent=data, isError=False)


def fail(message: str) -> CallToolResult:
    env = {'success': False, 'error': {'message': message,
                                        'reportId': f'ERR-STUB-{secrets.token_hex(3).upper()}'}}
    return CallToolResult(content=[TextContent(type='text', text=json.dumps(env))], structuredContent=env,
                          isError=True)


def _user(ctx: Context) -> str:
    req = ctx.request_context.request
    token = (req.headers.get('authorization') or '')[7:] if req else ''
    return TOKENS[token]['user']


def _address(aid: str | None) -> dict | None:
    return next((a for a in ADDRESSES + NEW_ADDRESSES if a['id'] == aid), None)


def _addresses_of(user: str) -> list[dict]:
    return ADDRESSES + [a for a in NEW_ADDRESSES if a['owner'] == user]


def _public_address(a: dict) -> dict:
    return {k: a[k] for k in ('id', 'addressLine', 'phoneNumber', 'addressCategory', 'addressTag')}


def _cart_item(spin: str, qty: int) -> dict:
    p, v = VARIANTS[spin]
    return {'spinId': spin, 'storeId': 'store_demo_1', 'skuId': v['skuId'], 'productId': p['productId'],
            'itemName': v['displayName'], 'itemVariant': v['quantityDescription'], 'quantity': qty,
            'isInStockAndAvailable': v['isInStockAndAvailable'], 'mrp': v['price']['mrp'] * qty,
            'discountedFinalPrice': v['price']['offerPrice'] * qty, 'maxQuantity': v['maxQuantity'],
            'maxQuantityMessage': v['maxQuantityMessage']}


def _rupees(x: float) -> str:
    return f'₹{x:,.0f}' if float(x).is_integer() else f'₹{x:,.2f}'


def cart_view(user: str) -> dict:
    cart = CARTS.get(user) or {'addressId': None, 'lines': {}}
    addr = _address(cart['addressId'])
    items = [_cart_item(s, q) for s, q in cart['lines'].items()]
    serviceable = addr is None or addr['serviceable']
    live = items if serviceable else []
    item_total = sum(i['discountedFinalPrice'] for i in live)
    delivery = 0.0 if item_total >= FREE_DELIVERY_FROM or not live else DELIVERY_FEE
    handling = HANDLING_FEE if live else 0.0
    to_pay = item_total + delivery + handling
    view = {'cartTotalAmount': _rupees(to_pay), 'items': live,
            'billBreakdown': {'lineItems': [{'label': 'Item total', 'value': _rupees(item_total)},
                                            {'label': 'Delivery fee', 'value': _rupees(delivery)},
                                            {'label': 'Handling fee', 'value': _rupees(handling)}],
                              'toPay': {'label': 'To pay', 'value': _rupees(to_pay)}},
            'cartId': f'cart_{user}_{abs(hash(json.dumps(cart["lines"], sort_keys=True))) % 10**8}',
            'availablePaymentMethods': ['UPI', 'Cash'], 'paymentOptions': None}
    if addr:
        view['selectedAddress'] = addr['id']
        view['selectedAddressDetails'] = {'id': addr['id'], 'address': addr['addressLine'],
                                          'area': addr['addressLine'].split(',')[-2].strip(),
                                          'name': 'Test traveller', 'mobile': addr['phoneNumber'],
                                          'category': addr['addressCategory']}
    if not serviceable:
        view['addressWarning'] = 'Instamart does not deliver to this address yet.'
        view['unserviceableItems'] = items
    elif live and item_total < MIN_ORDER:
        view['cartWarning'] = {'statusCode': 412, 'message': f'Add items worth {_rupees(MIN_ORDER - item_total)} '
                                                              f'more to place this order (minimum order {_rupees(MIN_ORDER)}).'}
    if not items:
        view['cartAbsent'] = True
        view['cartAbsentReason'] = 'Your cart is empty.'
    return view


def _cart_summary(view: dict) -> str:
    n = sum(i['quantity'] for i in view['items'])
    return f"Your Instamart cart has {n} item{'s' if n != 1 else ''}. To pay: {view['billBreakdown']['toPay']['value']}."


# ---------------------------------------------------------------- MCP tools
mcp = FastMCP('Instamart (local stand-in, not Swiggy)', host=HOST, port=PORT, streamable_http_path='/im',
              stateless_http=True, json_response=True)


@mcp.tool(description='Get the signed-in user\'s saved delivery addresses, ranked, with a suggested default.')
def get_addresses(ctx: Context, page: int = 1, pageSize: int = 10, explicitAddressId: str | None = None,
                  selectedAddressId: str | None = None, latitude: float | None = None,
                  longitude: float | None = None) -> CallToolResult:
    user = _user(ctx)
    page, size = max(1, page), max(1, min(pageSize, 10))
    rows = [_public_address(a) for a in _addresses_of(user)]
    chosen = explicitAddressId or selectedAddressId
    if chosen and not _address(chosen):
        res = {'resolutionSource': 'requested_address_not_found', 'needsUserClarification': True,
               'candidateAddressIds': [a['id'] for a in rows]}
    elif chosen:
        res = {'defaultAddressId': chosen, 'needsUserClarification': False, 'candidateAddressIds': [chosen],
               'resolutionSource': 'explicit_user_address' if explicitAddressId else 'user_selected_address'}
    else:
        res = {'defaultAddressId': 'addr_home', 'resolutionSource': 'ranked_saved_address',
               'needsUserClarification': False, 'candidateAddressIds': [a['id'] for a in rows], 'scoreUsed': 0.82}
    data = {'addresses': rows[(page - 1) * size: page * size],
            'pagination': {'page': page, 'pageSize': size, 'total': len(rows),
                           'totalPages': (len(rows) + size - 1) // size, 'hasMore': page * size < len(rows)},
            'resolution': res}
    return ok(data, f'Found {len(rows)} saved addresses. Suggested address ID: {res.get("defaultAddressId")}.')


class CartLine(BaseModel):
    spinId: str
    skuId: str
    quantity: int


@mcp.tool(description='Search Instamart products at an address. Returns products with variants. ALWAYS search '
                      'first and ask the user which variant they want.')
def search_products(ctx: Context, query: str, addressId: str | None = None, latitude: float | None = None,
                    longitude: float | None = None, offset: int = 0) -> CallToolResult:
    _user(ctx)
    if not query or not query.strip():
        return fail('Missing query: search text cannot be empty.')
    if addressId and not _address(addressId):
        return fail('Invalid addressId: use an ID returned by get_addresses.')
    if not addressId and (latitude is None or longitude is None):
        return fail('Missing location: pass addressId, or latitude and longitude.')
    addr = _address(addressId)
    if addr and not addr['serviceable']:
        return ok({'nextOffset': '', 'products': []}, 'Instamart does not deliver to this address yet.')
    stop = {'and', 'with', 'for', 'the', 'of', 'a'}
    terms = [t for t in query.lower().replace(',', ' ').split() if t not in stop]
    scored = []
    for p in CATALOGUE:
        hay = f"{p['displayName']} {p['brand']} {p['keywords']}".lower()
        hits = sum(1 for t in terms if t in hay)
        if hits:
            scored.append((hits, p))
    scored.sort(key=lambda x: -x[0])
    page = [{k: v for k, v in p.items() if k != 'keywords'} | {
        'inStock': any(v['isInStockAndAvailable'] for v in p['variations']),
        'isAvail': True, 'isPromoted': False} for _, p in scored[offset: offset + PAGE]]
    nxt = str(offset + PAGE) if offset + PAGE < len(scored) else ''
    return ok({'nextOffset': nxt, 'products': page},
              f'Found {len(scored)} products for "{query}". Ask the user which variant they want.')


@mcp.tool(description='Replace the Instamart cart with these items (absolute state, not a delta).')
def update_cart(ctx: Context, items: list[CartLine], selectedAddressId: str | None = None,
                latitude: float | None = None, longitude: float | None = None) -> CallToolResult:
    user = _user(ctx)
    if not items:
        return fail('Missing items: pass at least one item, or use clear_cart.')
    addr = _address(selectedAddressId)
    if selectedAddressId and not addr:
        return fail('Invalid selectedAddressId: use an ID returned by get_addresses.')
    lines, removed, reduced = {}, [], []
    for it in items:
        if it.spinId not in VARIANTS or VARIANTS[it.spinId][1]['skuId'] != it.skuId:
            return fail(f'Invalid item: spinId {it.spinId} and skuId {it.skuId} do not match a product.')
        if it.quantity <= 0:
            continue
        p, v = VARIANTS[it.spinId]
        if not v['isInStockAndAvailable']:
            removed.append(_cart_item(it.spinId, it.quantity))
            continue
        q = it.quantity
        if q > v['maxQuantity']:
            reduced.append({'spinId': it.spinId, 'itemName': v['displayName'], 'requestedQuantity': q,
                            'cappedQuantity': v['maxQuantity'], 'reason': v['maxQuantityMessage']})
            q = v['maxQuantity']
        lines[it.spinId] = q
    CARTS[user] = {'addressId': selectedAddressId or (CARTS.get(user) or {}).get('addressId'), 'lines': lines}
    view = cart_view(user)
    if removed:
        view['removedOutOfStockItems'] = removed
    if reduced:
        view['reducedQuantityItems'] = reduced
    return ok(view, _cart_summary(view))


@mcp.tool(description='Get the current Instamart cart, bill and available payment methods.')
def get_cart(ctx: Context) -> CallToolResult:
    view = cart_view(_user(ctx))
    return ok(view, _cart_summary(view))


@mcp.tool(description='Empty the Instamart cart.')
def clear_cart(ctx: Context) -> CallToolResult:
    user = _user(ctx)
    CARTS[user] = {'addressId': None, 'lines': {}}
    return ok({'cleared': True}, 'Your Instamart cart is empty.')


@mcp.tool(description='Place and confirm the Instamart order. ALWAYS get explicit user confirmation first.')
def checkout(ctx: Context, addressId: str, paymentMethod: str | None = None, intentApp: str | None = None,
             generateUPIQR: bool | None = None, confirmDuplicate: bool | None = None) -> CallToolResult:
    user = _user(ctx)
    cart = CARTS.get(user)
    if not cart or not cart['lines']:
        return fail('Your cart is empty. Add items before checkout.')
    if cart['addressId'] != addressId:
        return fail('Invalid addressId: it does not match the address on your cart. Update the cart first.')
    addr = _address(addressId)
    if not addr['serviceable']:
        return fail('Address not serviceable: Instamart does not deliver here yet.')
    view = cart_view(user)
    if view.get('cartWarning'):
        return fail(f"Minimum order not met. {view['cartWarning']['message']}")
    method = (paymentMethod or 'Cash').strip()
    if method not in ('Cash', 'COD', 'UPI'):
        return fail(f'Invalid paymentMethod: {method}. Use one of the methods on the cart.')
    total = float(view['billBreakdown']['toPay']['value'].replace('₹', '').replace(',', ''))
    fingerprint = json.dumps(cart['lines'], sort_keys=True)
    recent = [o for o in ORDERS.get(user, []) if o['_fingerprint'] == fingerprint and time.time() - o['_ts'] < 300]
    if recent and not confirmDuplicate:
        return fail(f"This looks like a repeat of order {recent[-1]['orderId']} placed a few minutes ago. If the "
                    f"user wants it anyway, re-checkout with confirmDuplicate after they confirm.")
    now = time.time()
    upi = method == 'UPI'
    if upi and intentApp and intentApp not in UPI_APPS:
        return fail(f'Invalid intentApp: {intentApp}. Use one from get_payment_options.')
    order = {'orderId': f'IM{int(now)}{secrets.randbelow(900) + 100}', 'status': 'PAYMENT_PENDING' if upi else 'CONFIRMED',
             'paymentMethod': method, 'cartTotal': total, 'addressId': addressId,
             'deliveryAddress': addr['addressLine'], 'deliveryLabel': addr['addressTag'],
             '_fingerprint': fingerprint, '_ts': now, '_lines': dict(cart['lines'])}
    ORDERS.setdefault(user, []).append(order)
    CARTS[user] = {'addressId': None, 'lines': {}}
    public = {k: v for k, v in order.items() if not k.startswith('_')}
    if upi:
        pid = f'PAY{secrets.token_hex(5).upper()}'
        PAYMENTS[pid] = {'orderId': order['orderId'], 'user': user, 'status': 'PENDING', 'amount': total, 'ts': now}
        intent = ('upi://pay?' + urllib.parse.urlencode({'pa': 'instamart.test@stub', 'pn': 'Instamart test stand-in',
                                                          'am': f'{total:.2f}', 'cu': 'INR', 'tr': pid,
                                                          'tn': f"Order {order['orderId']}"}))
        public['payment'] = {'paymentId': pid, 'status': 'PENDING', 'amount': total, 'intentApp': intentApp,
                             'intentUrl': intent, 'qrData': intent if generateUPIQR else None,
                             'expiresAt': _iso(now + 600),
                             'testPayUrl': f'{BASE}/_test/pay?paymentId={pid}'}
        return ok(public, 'Order created. Waiting for UPI payment; it is confirmed once payment succeeds. This is '
                          'a local test order: nothing will be charged or delivered.')
    return ok(public, 'Instamart order placed successfully. This is a local test order: nothing will be '
                      'charged or delivered.')


UPI_APPS = {'gpay': 'Google Pay', 'phonepe': 'PhonePe', 'paytm': 'Paytm', 'bhim': 'BHIM'}


@mcp.tool(description='Payment methods available for the current cart, with UPI apps.')
def get_payment_options(ctx: Context) -> CallToolResult:
    user = _user(ctx)
    view = cart_view(user)
    return ok({'paymentOptions': [
        {'method': 'UPI', 'label': 'UPI', 'intentApps': [{'id': k, 'name': v} for k, v in UPI_APPS.items()], 'qr': True},
        {'method': 'Cash', 'label': 'Cash on delivery'}], 'toPay': view['billBreakdown']['toPay']['value']},
        'UPI (app or QR) and cash on delivery are available.')


@mcp.tool(description='Check whether a UPI payment for an order has gone through.')
def check_payment_status(ctx: Context, orderId: str | None = None, paymentId: str | None = None) -> CallToolResult:
    user = _user(ctx)
    pay = next(((k, v) for k, v in PAYMENTS.items() if v['user'] == user and (k == paymentId or v['orderId'] == orderId)), None)
    if not pay:
        return fail('Payment not found for this order.')
    pid, p = pay
    if p['status'] == 'PENDING' and time.time() - p['ts'] > 600:
        p['status'] = 'EXPIRED'
    return ok({'paymentId': pid, 'orderId': p['orderId'], 'status': p['status'], 'amount': p['amount']},
              f"Payment {p['status'].lower()}.")


@mcp.tool(description='Save a new delivery address for the user. Returns the new address and whether it is serviceable.')
def create_address(ctx: Context, addressLine: str, area: str, pincode: str, latitude: float, longitude: float,
                   landmark: str | None = None, addressTag: str = 'Other', name: str | None = None,
                   phoneNumber: str | None = None) -> CallToolResult:
    user = _user(ctx)
    if not addressLine.strip() or not area.strip():
        return fail('Missing address: give the house or flat and the area.')
    if not (len(pincode) == 6 and pincode.isdigit()):
        return fail('Invalid pincode.')
    if not (6 <= latitude <= 38 and 66 <= longitude <= 100):
        return fail('Invalid location: latitude and longitude must be in India.')
    a = {'id': f'addr_{secrets.token_hex(4)}', 'owner': user,
         'addressLine': ', '.join(x for x in (addressLine.strip(), (landmark or '').strip(), area.strip(), pincode) if x),
         'phoneNumber': (phoneNumber or '98xxxxxx10')[:2] + 'xxxxxx' + (phoneNumber or '98xxxxxx10')[-2:],
         'addressCategory': addressTag if addressTag in ('Home', 'Work') else 'Other', 'addressTag': addressTag[:30] or 'Other',
         'serviceable': latitude < 31.5}         # the stand-in does not deliver to the high Himalaya
    NEW_ADDRESSES.append(a)
    return ok({'address': _public_address(a), 'serviceable': a['serviceable']},
              'Address saved.' + ('' if a['serviceable'] else ' Instamart does not deliver here yet.'))


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


@mcp.tool(description='List recent Instamart orders.')
def get_orders(ctx: Context, count: int = 10, orderType: str = 'DASH', activeOnly: bool = False) -> CallToolResult:
    user = _user(ctx)
    rows = []
    for o in reversed(ORDERS.get(user, [])):
        delivered = time.time() - o['_ts'] > 12 * 60
        if activeOnly and delivered:
            continue
        items = [{'name': VARIANTS[s][1]['displayName'], 'quantity': q, 'itemId': s} for s, q in o['_lines'].items()]
        rows.append({'orderId': o['orderId'], 'status': 'DELIVERED' if delivered else o['status'],
                     'createdAt': _iso(o['_ts']), 'updatedAt': _iso(o['_ts']), 'itemCount': len(items),
                     'totalAmount': o['cartTotal'], 'paymentMethod': o['paymentMethod'], 'orderType': 'INSTAMART',
                     'isActive': not delivered, 'currentStatus': 'Delivered' if delivered else 'On the way',
                     'historyStatus': 'DELIVERED' if delivered else 'ACTIVE', 'storeName': 'Demo store',
                     'items': items})
    rows = rows[:max(1, min(count, 20))]
    return ok({'orders': rows, 'hasMore': False}, f'Found {len(rows)} orders.')


@mcp.tool(description='Get the live delivery ETA for an Instamart order.')
def get_delivery_status(ctx: Context, orderId: str, addressId: str) -> CallToolResult:
    user = _user(ctx)
    o = next((o for o in ORDERS.get(user, []) if o['orderId'] == orderId), None)
    if not o:
        return fail(f'Invalid orderId: {orderId} was not found.')
    now = time.time()
    due = o['_ts'] + 12 * 60
    mins = max(0, round((due - now) / 60))
    delivered = now >= due
    data = {'orderId': orderId, 'deliveryBy': int(due * 1000), 'serverNow': int(now * 1000),
            'etaText': 'Delivered' if delivered else f'Arriving in {mins} min', 'delivered': delivered,
            'cancelled': False, 'statusText': 'Test order: no one is on the way.', 'pollIntervalSec': 10}
    return ok(data, data['etaText'])


# ---------------------------------------------------------------- OAuth 2.1 + PKCE + DCR (test only)
def _redirect_allowed(uri: str) -> bool:
    u = urllib.parse.urlsplit(uri)
    return u.scheme == 'https' or (u.scheme == 'http' and u.hostname in ('localhost', '127.0.0.1'))


async def protected_resource(request: Request):
    return JSONResponse({'resource': f'{BASE}/im', 'authorization_servers': [BASE],
                         'scopes_supported': ['mcp:tools', 'mcp:resources', 'mcp:prompts']})


async def auth_metadata(request: Request):
    return JSONResponse({'issuer': BASE, 'authorization_endpoint': f'{BASE}/auth/authorize',
                         'token_endpoint': f'{BASE}/auth/token', 'registration_endpoint': f'{BASE}/auth/register',
                         'response_types_supported': ['code'], 'code_challenge_methods_supported': ['S256'],
                         'grant_types_supported': ['authorization_code', 'refresh_token'],
                         'token_endpoint_auth_methods_supported': ['none'],
                         'scopes_supported': ['mcp:tools', 'mcp:resources', 'mcp:prompts']})


async def register(request: Request):
    body = await request.json()
    uris = body.get('redirect_uris') or []
    if not uris or not all(_redirect_allowed(u) for u in uris):
        return JSONResponse({'error': 'invalid_redirect_uri',
                             'error_description': 'Redirect URIs must be HTTPS, or http://localhost.'}, 400)
    cid = 'client_' + secrets.token_hex(8)
    CLIENTS[cid] = {'redirect_uris': uris, 'client_name': body.get('client_name', 'unnamed')}
    return JSONResponse({'client_id': cid, 'client_id_issued_at': int(time.time()), 'redirect_uris': uris,
                         'token_endpoint_auth_method': 'none',
                         'grant_types': ['authorization_code', 'refresh_token']}, 201)


CONSENT = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Local test sign-in</title>
<style>body{{font:16px/1.5 system-ui,sans-serif;max-width:30rem;margin:3rem auto;padding:0 1rem;color:#1b2420}}
.warn{{background:#fff4d6;border:1px solid #e8a317;padding:.75rem 1rem;border-radius:6px}}
button{{font:inherit;padding:.6rem 1.2rem;border-radius:6px;border:1px solid #0f5b3a;cursor:pointer}}
.allow{{background:#0f5b3a;color:#fff}} .deny{{background:#fff;color:#0f5b3a}}</style></head><body>
<p class="warn">Local test sign-in. This is not Swiggy and asks for no phone number or OTP.</p>
<h1>Allow {client} to use your Instamart account?</h1>
<p>It will be able to see your saved addresses, search products, manage your cart and place orders that you confirm.</p>
<p>Signed in as <strong>Test traveller</strong>.</p>
<form method="post"><input type="hidden" name="q" value="{q}">
<button class="allow" name="decision" value="allow">Allow</button>
<button class="deny" name="decision" value="deny">Cancel</button></form></body></html>"""


def _authorize_error(msg: str):
    return HTMLResponse(f'<p>Sign-in request rejected: {html.escape(msg)}</p>', 400)


async def authorize(request: Request):
    if request.method == 'POST':
        form = await request.form()
        params = dict(urllib.parse.parse_qsl(form.get('q', '')))
    else:
        params = dict(request.query_params)
    cid, ruri = params.get('client_id'), params.get('redirect_uri')
    if cid not in CLIENTS:
        return _authorize_error('unknown client_id')
    if ruri not in CLIENTS[cid]['redirect_uris']:
        return _authorize_error('redirect_uri is not registered for this client (exact match required)')
    if params.get('response_type') != 'code' or params.get('code_challenge_method') != 'S256' \
            or not params.get('code_challenge'):
        return _authorize_error('PKCE with S256 and response_type=code are required')
    if request.method == 'GET':
        q = urllib.parse.urlencode(params)
        return HTMLResponse(CONSENT.format(client=html.escape(CLIENTS[cid]['client_name']), q=html.escape(q)))
    sep = '&' if '?' in ruri else '?'
    if form.get('decision') != 'allow':
        return RedirectResponse(f"{ruri}{sep}{urllib.parse.urlencode({'error': 'access_denied', 'state': params.get('state', '')})}", 302)
    code = secrets.token_urlsafe(24)
    CODES[code] = {'client_id': cid, 'redirect_uri': ruri, 'challenge': params['code_challenge'],
                   'exp': time.time() + 120, 'user': 'u_test'}
    return RedirectResponse(f"{ruri}{sep}{urllib.parse.urlencode({'code': code, 'state': params.get('state', '')})}", 302)


def _issue(user: str, client_id: str, ttl: int) -> dict:
    access, refresh = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    TOKENS[access] = {'user': user, 'exp': time.time() + ttl}
    REFRESH[refresh] = {'user': user, 'client_id': client_id}
    return {'access_token': access, 'refresh_token': refresh, 'token_type': 'Bearer', 'expires_in': ttl,
            'scope': 'mcp:tools mcp:resources mcp:prompts'}


async def token(request: Request):
    if 'json' in request.headers.get('content-type', ''):
        body = await request.json()
    else:
        body = dict(await request.form())
    grant = body.get('grant_type')
    if grant == 'authorization_code':
        c = CODES.pop(body.get('code', ''), None)
        if not c or c['exp'] < time.time():
            return JSONResponse({'error': 'invalid_grant', 'error_description': 'code expired or used'}, 400)
        if body.get('redirect_uri') != c['redirect_uri'] or body.get('client_id', c['client_id']) != c['client_id']:
            return JSONResponse({'error': 'invalid_grant', 'error_description': 'redirect_uri or client mismatch'}, 400)
        verifier = body.get('code_verifier', '')
        calc = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
        if calc != c['challenge']:
            return JSONResponse({'error': 'invalid_grant', 'error_description': 'PKCE verification failed'}, 400)
        return JSONResponse(_issue(c['user'], c['client_id'], 5 * 24 * 3600))
    if grant == 'refresh_token':
        r = REFRESH.pop(body.get('refresh_token', ''), None)   # refresh tokens rotate
        if not r:
            return JSONResponse({'error': 'invalid_grant', 'error_description': 'refresh token invalid'}, 400)
        return JSONResponse(_issue(r['user'], r['client_id'], 30 * 24 * 3600))
    return JSONResponse({'error': 'unsupported_grant_type'}, 400)


# ---------------------------------------------------------------- test hooks (stub only)
async def test_fault(request: Request):
    FAULTS.append(await request.json())
    return JSONResponse({'queued': len(FAULTS)})


async def test_expire(request: Request):
    for t in TOKENS.values():
        t['exp'] = 0
    return JSONResponse({'expired': len(TOKENS)})


async def test_reset(request: Request):
    reset_state()
    return JSONResponse({'reset': True})


async def test_pay(request: Request):
    """Plays the traveller's UPI app: approve or decline a pending payment."""
    pid = request.query_params.get('paymentId', '')
    p = PAYMENTS.get(pid)
    if not p:
        return HTMLResponse('<p>No such payment.</p>', 404)
    if request.method == 'POST':
        form = urllib.parse.parse_qs((await request.body()).decode())
        p['status'] = 'SUCCESS' if form.get('decision', [''])[0] == 'pay' else 'FAILED'
        for o in ORDERS.get(p['user'], []):
            if o['orderId'] == p['orderId']:
                o['status'] = 'CONFIRMED' if p['status'] == 'SUCCESS' else 'PAYMENT_FAILED'
        return HTMLResponse(f"<p style='font:18px system-ui;padding:2rem'>Payment {p['status'].lower()}. You can close this tab.</p>")
    return HTMLResponse(f"""<!doctype html><meta name=viewport content="width=device-width,initial-scale=1">
<title>Test UPI app</title><body style="font:18px system-ui;padding:2rem;max-width:28rem">
<p><b>Test UPI app (local stand-in, no real money)</b></p><p>Pay ₹{p['amount']:.2f} to Instamart test stand-in?</p>
<form method=post><button name=decision value=pay style="font-size:18px;padding:.6rem 1.2rem">Pay</button>
<button name=decision value=decline style="font-size:18px;padding:.6rem 1.2rem">Decline</button></form></body>""")


async def test_orders(request: Request):
    return JSONResponse({u: [o['orderId'] for o in os_] for u, os_ in ORDERS.items()})


# ---------------------------------------------------------------- auth + fault middleware for /im
class GatewayMiddleware:
    """Plays the API gateway: rejects calls without a valid Bearer token and injects test faults."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http' or not scope['path'].startswith('/im'):
            return await self.app(scope, receive, send)
        headers = {k.decode().lower(): v.decode() for k, v in scope['headers']}
        token = headers.get('authorization', '')[7:] if headers.get('authorization', '').startswith('Bearer ') else ''
        t = TOKENS.get(token)
        if not t or t['exp'] < time.time():
            return await self._reply(send, 401, {'jsonrpc': '2.0', 'id': None,
                                                 'error': {'code': -32001, 'message': 'Unauthenticated: sign in again'}},
                                     {'www-authenticate': f'Bearer resource_metadata="{BASE}/.well-known/oauth-protected-resource"'})
        body = b''
        more = True
        while more:
            msg = await receive()
            body += msg.get('body', b'')
            more = msg.get('more_body', False)
        try:
            rpc = json.loads(body or b'{}')
        except ValueError:
            rpc = {}
        tool = (rpc.get('params') or {}).get('name') if rpc.get('method') == 'tools/call' else None
        for f in list(FAULTS):
            if tool and f.get('tool') in (None, tool):
                f['count'] = f.get('count', 1) - 1
                if f['count'] <= 0:
                    FAULTS.remove(f)
                if f.get('after'):          # let the call run, then lose the response
                    await self.app(scope, self._replay(body), self._swallow(send))
                status = int(f.get('status', 500))
                code = -32000 if status == 429 else -32603
                extra = {'retry-after': str(f.get('retry_after', 1))} if status == 429 else {}
                return await self._reply(send, status, {'jsonrpc': '2.0', 'id': rpc.get('id'),
                                                        'error': {'code': code, 'message': 'Injected test fault'}}, extra)
        return await self.app(scope, self._replay(body), send)

    @staticmethod
    def _replay(body: bytes):
        sent = False

        async def receive():
            nonlocal sent
            if not sent:
                sent = True
                return {'type': 'http.request', 'body': body, 'more_body': False}
            return {'type': 'http.disconnect'}
        return receive

    @staticmethod
    def _swallow(send):
        async def _send(message):
            return None
        return _send

    @staticmethod
    async def _reply(send, status: int, payload: dict, extra: dict):
        data = json.dumps(payload).encode()
        hdrs = [(b'content-type', b'application/json'), (b'content-length', str(len(data)).encode())]
        hdrs += [(k.encode(), v.encode()) for k, v in extra.items()]
        await send({'type': 'http.response.start', 'status': status, 'headers': hdrs})
        await send({'type': 'http.response.body', 'body': data})


def build_app():
    app = mcp.streamable_http_app()
    app.router.routes.extend([
        Route('/.well-known/oauth-protected-resource', protected_resource),
        Route('/.well-known/oauth-protected-resource/im', protected_resource),
        Route('/.well-known/oauth-authorization-server', auth_metadata),
        Route('/auth/register', register, methods=['POST']),
        Route('/auth/authorize', authorize, methods=['GET', 'POST']),
        Route('/auth/token', token, methods=['POST']),
        Route('/_test/fault', test_fault, methods=['POST']),
        Route('/_test/expire-tokens', test_expire, methods=['POST']),
        Route('/_test/reset', test_reset, methods=['POST']),
        Route('/_test/orders', test_orders),
        Route('/_test/pay', test_pay, methods=['GET', 'POST']),
    ])
    app.add_middleware(GatewayMiddleware)
    return app


app = build_app()

if __name__ == '__main__':
    import uvicorn
    uvicorn.run(app, host=HOST, port=PORT, log_level='warning')
