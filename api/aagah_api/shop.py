"""Trip kit through Swiggy Instamart (MCP). Same rules as the prototype: the traveller reviews every product,
confirms items, total and address before checkout, checkout is never retried, and no AI model sees Swiggy data.

UPI goes straight from the traveller's UPI app to Swiggy: Aagah shows Swiggy's payment link or QR and checks the
payment status, and never holds money. New addresses are saved in the traveller's Swiggy account.

The argument names for get_payment_options, check_payment_status and create_address follow the local stand-in;
check them against Swiggy's tool schemas (tools/list) in staging before going live."""
from __future__ import annotations

import io
import secrets
from types import SimpleNamespace

import segno

import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy import select

from . import geo, live
from .auth import current_user, require_user
from .config import settings
from .db import Trip, User, session
from .kit import oauth
from .kit.instamart import (AuthExpired, InstamartConnection, InstamartError, OrderUnknown, ToolFailed, place_order)
from .kit.kit_rules import build_kit
from .kit.matching import pick

router = APIRouter(prefix='/api/shop')
SHOP: dict[int, dict] = {}
_auth: dict = {'server': None, 'client_id': None}
REDIRECT = f'{settings.base_url}/api/shop/callback'
SUPPORTED_PAYMENT = {'UPI': 'UPI', 'Cash': 'Cash on delivery', 'COD': 'Cash on delivery'}


def _state(uid: int) -> dict:
    return SHOP.setdefault(uid, {})


async def _client() -> tuple[oauth.AuthServer, str]:
    if _auth['server'] is None:
        _auth['server'] = await oauth.discover(settings.instamart_mcp_url, live.http())
    if _auth['client_id'] is None:
        _auth['client_id'] = await oauth.register_client(_auth['server'], REDIRECT, 'Aagah trip kit', live.http())
    return _auth['server'], _auth['client_id']


def _trip(trip_id: int, user: User) -> Trip:
    with session() as s:
        t = s.get(Trip, trip_id)
        if t is None or t.user_id != user.id:
            raise HTTPException(404, 'Trip not found.')
        return t


def _kit_items(t: Trip):
    sig = t.plan['signals']
    ns = SimpleNamespace(people=sig['people'], days=sig['days'], flags=set(sig['flags']),
                         notes=[n['text'] for n in sig['notes']], seniors=sig.get('seniors', 0),
                         children=sig.get('children', 0))
    return build_kit(ns).items


def _err(e: Exception):
    if isinstance(e, (oauth.NeedsSignIn, AuthExpired)):
        return HTTPException(401, {'code': 'instamart_signin', 'message': 'Connect Instamart again. Nothing was ordered.'})
    if isinstance(e, OrderUnknown):
        return HTTPException(502, {'code': 'order_unknown', 'message': str(e)})
    if isinstance(e, ToolFailed):
        return HTTPException(409, {'code': 'instamart_refused', 'message': str(e)})
    return HTTPException(502, {'code': 'instamart_down', 'message': f'{e} Nothing was ordered.'})


@router.get('/status')
def status(user: User | None = Depends(current_user)):
    st = SHOP.get(user.id, {}) if user else {}
    return {'connected': bool(st.get('conn')), 'test_mode': settings.instamart_test_mode}


@router.get('/connect')
async def connect(trip_id: int, user: User = Depends(require_user)):
    _trip(trip_id, user)
    try:
        server, client_id = await _client()
    except httpx.HTTPError:
        return RedirectResponse(f'/trips/{trip_id}/kit?error=instamart_unreachable', 303)
    verifier, challenge = oauth.pkce_pair()
    st = _state(user.id)
    st['pending'] = {'state': secrets.token_urlsafe(16), 'verifier': verifier, 'trip_id': trip_id}
    return RedirectResponse(oauth.authorize_url(server, client_id, REDIRECT, challenge, st['pending']['state']), 303)


@router.get('/callback')
async def callback(code: str | None = None, state: str | None = None, error: str | None = None,
                   user: User = Depends(require_user)):
    st = _state(user.id)
    pending = st.pop('pending', None)
    trip_id = pending['trip_id'] if pending else None
    back = f'/trips/{trip_id}/kit' if trip_id else '/trips'
    if error or not code or not pending or not secrets.compare_digest(state or '', pending['state']):
        return RedirectResponse(f'{back}?error=instamart_cancelled', 303)
    server, client_id = await _client()
    try:
        tokens = await oauth.exchange_code(server, client_id, code, pending['verifier'], REDIRECT, live.http())
    except (oauth.NeedsSignIn, httpx.HTTPError):
        return RedirectResponse(f'{back}?error=instamart_signin', 303)
    if st.get('conn'):
        await st['conn'].close()
    st.clear()
    st['conn'] = InstamartConnection(settings.instamart_mcp_url, oauth.TokenStore(server, tokens, live.http()))
    return RedirectResponse(back, 303)


@router.post('/disconnect')
async def disconnect(user: User = Depends(require_user)):
    st = SHOP.pop(user.id, {})
    if st.get('conn'):
        await st['conn'].close()
    return {'connected': False}


class MatchIn(BaseModel):
    trip_id: int
    address_id: str | None = None


def _choice(c) -> dict:
    return {'spin_id': c.spin_id, 'sku_id': c.sku_id, 'label': c.label, 'price': c.price, 'mrp': c.mrp,
            'eta': c.eta, 'max_quantity': c.max_quantity}


@router.post('/match')
async def match(body: MatchIn, user: User = Depends(require_user)):
    st = _state(user.id)
    conn: InstamartConnection | None = st.get('conn')
    if conn is None:
        raise HTTPException(401, {'code': 'instamart_signin', 'message': 'Connect Instamart first.'})
    t = _trip(body.trip_id, user)
    try:
        if 'addresses' not in st:      # one get_addresses per session
            data = (await conn.call('get_addresses', {})).data
            st['addresses'], st['resolution'] = data.get('addresses', []), data.get('resolution', {})
        ids = {a['id'] for a in st['addresses']}
        addr = body.address_id if body.address_id in ids else st.get('address_id')
        if not addr:
            res = st['resolution']
            if res.get('defaultAddressId') in ids and not res.get('needsUserClarification'):
                addr = res['defaultAddressId']
        if not addr:
            return {'needs_address': True, 'addresses': st['addresses']}
        if st.get('address_id') and addr != st['address_id']:
            await conn.call('clear_cart', {})       # clear before switching address
        st['address_id'] = addr
        matches = []
        for item in _kit_items(t):                  # one search at a time
            res = await conn.call('search_products', {'query': item.query, 'addressId': addr})
            matches.append(pick(item, res.data))
    except (InstamartError, oauth.NeedsSignIn) as e:
        raise _err(e)
    st['matches'] = matches
    address = next(a for a in st['addresses'] if a['id'] == addr)
    return {'address': address, 'addresses': st['addresses'], 'test_mode': settings.instamart_test_mode,
            'items': [{'key': m.item.key, 'name': m.item.name, 'why': m.item.why, 'group': m.item.group,
                       'caution': m.item.caution, 'include': m.include, 'quantity': m.quantity, 'note': m.note,
                       'options': [_choice(c) for c in m.options()]} for m in matches]}


class CartLine(BaseModel):
    key: str
    spin_id: str
    sku_id: str
    quantity: int = Field(ge=1, le=50)


class CartIn(BaseModel):
    items: list[CartLine]


def _payments(cart: dict) -> list[dict]:
    seen, out = set(), []
    for m in cart.get('availablePaymentMethods') or []:
        label = SUPPORTED_PAYMENT.get(m)
        if label and label not in seen:
            seen.add(label)
            out.append({'value': m, 'label': label})
    return out


def _blockers(cart: dict) -> list[str]:
    out = []
    if cart.get('addressWarning'):
        out.append(cart['addressWarning'])
    if (cart.get('cartWarning') or {}).get('message'):
        out.append(cart['cartWarning']['message'])
    if not cart.get('items'):
        out.append('Your cart is empty.')
    if not _payments(cart):
        out.append('None of the payment methods on this cart are supported here yet.')
    return out


def _cart_out(cart: dict, notes: dict | None = None, upi_apps: list | None = None) -> dict:
    return {'cart': cart, 'notes': notes or {}, 'payments': _payments(cart), 'blockers': _blockers(cart),
            'upi_apps': upi_apps or [], 'test_mode': settings.instamart_test_mode}


def _qr_svg(text: str) -> str:
    buf = io.BytesIO()
    segno.make(text, error='m').save(buf, kind='svg', scale=6, border=2, dark='#1b2420', light='#ffffff', xmldecl=False)
    return buf.getvalue().decode()


@router.post('/cart')
async def build_cart(body: CartIn, user: User = Depends(require_user)):
    st = _state(user.id)
    conn = st.get('conn')
    if conn is None or 'matches' not in st:
        raise HTTPException(409, {'code': 'no_match', 'message': 'Load the products first.'})
    allowed = {(c.spin_id, c.sku_id) for m in st['matches'] for c in m.options()}
    items = [{'spinId': l.spin_id, 'skuId': l.sku_id, 'quantity': l.quantity} for l in body.items
             if (l.spin_id, l.sku_id) in allowed]
    if not items:
        raise HTTPException(400, {'code': 'empty', 'message': 'Tick at least one item to add to your cart.'})
    try:
        updated = (await conn.call('update_cart', {'items': items, 'selectedAddressId': st['address_id']})).data
        cart = (await conn.call('get_cart', {})).data
    except (InstamartError, oauth.NeedsSignIn) as e:
        raise _err(e)
    st['cart'] = cart
    st['upi_apps'] = await _upi_apps(conn)
    notes = {'removed': updated.get('removedOutOfStockItems') or [], 'reduced': updated.get('reducedQuantityItems') or []}
    return _cart_out(cart, notes, st['upi_apps'])


async def _upi_apps(conn) -> list[dict]:
    try:
        opts = (await conn.call('get_payment_options', {})).data.get('paymentOptions') or []
    except InstamartError:
        return []
    upi = next((o for o in opts if str(o.get('method')).upper() == 'UPI'), {})
    return [{'id': a['id'], 'name': a['name']} for a in upi.get('intentApps') or [] if a.get('id')]


class CheckoutIn(BaseModel):
    cart_id: str
    to_pay: str
    payment: str
    confirm: bool
    upi_app: str | None = None


@router.post('/checkout')
async def checkout(body: CheckoutIn, user: User = Depends(require_user)):
    st = _state(user.id)
    conn, cart = st.get('conn'), st.get('cart')
    if conn is None or cart is None:
        raise HTTPException(409, {'code': 'no_cart', 'message': 'Build your cart first.'})
    if not body.confirm or body.cart_id != str(cart.get('cartId')) or body.to_pay != cart['billBreakdown']['toPay']['value']:
        raise HTTPException(409, {'code': 'confirm', 'message': 'Review the cart and confirm the order again.'})
    if body.payment not in {p['value'] for p in _payments(cart)}:
        raise HTTPException(400, {'code': 'payment', 'message': 'Choose a payment method shown on the cart.'})
    try:
        fresh = (await conn.call('get_cart', {})).data       # refresh before the irreversible step
        if fresh.get('cartId') != cart.get('cartId') or \
                fresh['billBreakdown']['toPay']['value'] != cart['billBreakdown']['toPay']['value']:
            st['cart'] = fresh
            raise HTTPException(409, {'code': 'changed', 'message': 'Your cart changed on Instamart. Check it again.',
                                      **_cart_out(fresh)})
        if _blockers(fresh):
            raise HTTPException(409, {'code': 'blocked', 'message': _blockers(fresh)[0]})
        total = float(fresh['billBreakdown']['toPay']['value'].replace('₹', '').replace(',', ''))
        extra = {}
        if body.payment == 'UPI':
            apps = {a['id'] for a in st.get('upi_apps') or []}
            if body.upi_app and body.upi_app not in apps:
                raise HTTPException(400, {'code': 'payment', 'message': 'Choose a UPI app from the list.'})
            extra = {'intentApp': body.upi_app} if body.upi_app else {}
            extra['generateUPIQR'] = True           # a QR as well, for paying from another phone
        result = await place_order(conn, st['address_id'], body.payment, total, extra)
    except (InstamartError, oauth.NeedsSignIn) as e:
        raise _err(e)
    data = result.data
    stores = data.get('orders') or []
    order = {'data': data, 'message': result.summary or 'Instamart order placed successfully',
             'ids': [data['orderId']] if data.get('orderId') else [o['orderId'] for o in stores if o.get('orderId')],
             'failed': [o.get('error') or 'One store could not take its part of the order.'
                        for o in stores if not o.get('orderId') or o.get('error')],
             'to_pay': fresh['billBreakdown']['toPay']['value'],
             'address': (fresh.get('selectedAddressDetails') or {}).get('address'), 'address_id': st['address_id']}
    pay = data.get('payment')
    if pay:
        link = pay.get('intentUrl') or ''
        order['payment'] = {'id': pay.get('paymentId'), 'status': pay.get('status', 'PENDING'), 'amount': pay.get('amount'),
                            'app': pay.get('intentApp'), 'intent_url': link if link.startswith('upi://') else None,
                            'qr_svg': _qr_svg(pay.get('qrData') or link) if (pay.get('qrData') or link).startswith('upi://') else None,
                            'expires': pay.get('expiresAt'),
                            'test_pay_url': pay.get('testPayUrl') if settings.instamart_test_mode else None}
    st['order'] = order
    st.pop('cart', None)
    st.pop('matches', None)
    return order


@router.get('/payment')
async def payment(user: User = Depends(require_user)):
    """Has the UPI payment for the last order gone through? The page asks every few seconds while it waits."""
    st = _state(user.id)
    o, conn = st.get('order'), st.get('conn')
    if not o or not o.get('payment'):
        raise HTTPException(404, 'No payment is waiting.')
    p = o['payment']
    if p['status'] == 'PENDING' and conn is not None:
        try:
            data = (await conn.call('check_payment_status', {'orderId': o['ids'][0] if o['ids'] else None,
                                                             'paymentId': p['id']})).data
            p['status'] = str(data.get('status', 'PENDING')).upper()
        except (InstamartError, oauth.NeedsSignIn) as e:
            raise _err(e)
    return {'status': p['status'], 'paid': p['status'] == 'SUCCESS',
            'over': p['status'] in ('SUCCESS', 'FAILED', 'EXPIRED', 'CANCELLED')}


class AddressIn(BaseModel):
    house: str = Field(min_length=1, max_length=120)       # flat, house, building
    area: str = Field(min_length=2, max_length=160)        # street, locality
    landmark: str | None = Field(default=None, max_length=120)
    pin: str = Field(pattern=r'^\d{6}$')
    label: str = Field(default='Other', max_length=30)    # Home, Work, Hotel...
    lat: float | None = Field(default=None, ge=6, le=38)
    lon: float | None = Field(default=None, ge=66, le=100)


@router.post('/address')
async def add_address(body: AddressIn, user: User = Depends(require_user)):
    """Save a delivery address in the traveller's Swiggy account, e.g. their hotel for the trip."""
    st = _state(user.id)
    conn = st.get('conn')
    if conn is None:
        raise HTTPException(401, {'code': 'instamart_signin', 'message': 'Connect Instamart first.'})
    spot = geo.pin(body.pin)
    if spot is None:
        raise HTTPException(400, {'code': 'pin', 'message': 'We do not know that PIN code. Check it and try again.'})
    lat, lon = (body.lat, body.lon) if body.lat is not None and body.lon is not None else (spot.lat, spot.lon)
    if geo.km(lat, lon, spot.lat, spot.lon) > 60:
        raise HTTPException(400, {'code': 'pin', 'message': 'The map pin is far from that PIN code. Check both.'})
    args = {'addressLine': body.house.strip(), 'area': body.area.strip(), 'landmark': (body.landmark or '').strip() or None,
            'pincode': body.pin, 'latitude': round(lat, 6), 'longitude': round(lon, 6), 'addressTag': body.label.strip() or 'Other'}
    try:
        made = (await conn.call('create_address', args)).data
        data = (await conn.call('get_addresses', {})).data
    except (InstamartError, oauth.NeedsSignIn) as e:
        raise _err(e)
    st['addresses'], st['resolution'] = data.get('addresses', []), data.get('resolution', {})
    new = made.get('address') or {}
    return {'address': new, 'serviceable': made.get('serviceable', True), 'addresses': st['addresses']}


@router.get('/order')
async def order(user: User = Depends(require_user)):
    st = _state(user.id)
    o = st.get('order')
    if not o:
        raise HTTPException(404, 'No order yet.')
    deliveries = []
    for oid in o['ids'] if st.get('conn') else []:
        try:
            deliveries.append((await st['conn'].call('get_delivery_status', {'orderId': oid,
                                                                             'addressId': o['address_id']})).data)
        except InstamartError:
            pass
    return {**o, 'deliveries': deliveries}
