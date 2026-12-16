"""Trip kit through the local Instamart stand-in: sign-in, products, cart, explicit confirmation, order."""
import urllib.parse

import httpx


def test_kit_order_flow(signed_in, instamart_stub):
    c = signed_in
    plan = c.post('/api/plan', json={'destination': '403001', 'start': '2027-07-05', 'days': 4, 'mode': 'road'}).json()
    trip = c.post('/api/trips', json={'plan': plan}).json()
    assert c.post('/api/shop/match', json={'trip_id': trip['id']}).status_code == 401      # not connected yet

    r = c.get(f"/api/shop/connect?trip_id={trip['id']}", follow_redirects=False)
    auth = r.headers['location']
    assert auth.startswith(instamart_stub) and 'code_challenge_method=S256' in auth
    approve = httpx.post(auth.split('?')[0], data={'q': auth.split('?', 1)[1], 'decision': 'allow'})
    back = urllib.parse.urlsplit(approve.headers['location'])
    r = c.get(f'{back.path}?{back.query}', follow_redirects=False)
    assert r.headers['location'] == f"/trips/{trip['id']}/kit"

    m = c.post('/api/shop/match', json={'trip_id': trip['id']}).json()
    items = {i['key']: i for i in m['items']}
    assert items['ors']['options'][0]['label'].startswith('DemoCare ORS')          # never the energy drink
    lines = [{'key': i['key'], 'spin_id': i['options'][0]['spin_id'], 'sku_id': i['options'][0]['sku_id'],
              'quantity': max(1, i['quantity'])} for i in m['items'] if i['include'] and i['options']]
    cart = c.post('/api/shop/cart', json={'items': lines}).json()
    assert not cart['blockers'] and {'UPI', 'Cash'} <= {p['value'] for p in cart['payments']}

    to_pay = cart['cart']['billBreakdown']['toPay']['value']
    cid = str(cart['cart']['cartId'])
    assert c.post('/api/shop/checkout', json={'cart_id': cid, 'to_pay': to_pay, 'payment': 'Cash',
                                              'confirm': False}).status_code == 409     # no confirmation, no order
    assert c.post('/api/shop/checkout', json={'cart_id': 'stale', 'to_pay': to_pay, 'payment': 'Cash',
                                              'confirm': True}).status_code == 409
    order = c.post('/api/shop/checkout', json={'cart_id': cid, 'to_pay': to_pay, 'payment': 'Cash',
                                               'confirm': True}).json()
    assert order['message'].startswith('Instamart order placed successfully') and order['ids']
    status = c.get('/api/shop/order').json()
    assert status['deliveries'][0]['pollIntervalSec'] >= 10


def _connect(c, trip_id):
    r = c.get(f"/api/shop/connect?trip_id={trip_id}", follow_redirects=False)
    auth = r.headers['location']
    approve = httpx.post(auth.split('?')[0], data={'q': auth.split('?', 1)[1], 'decision': 'allow'})
    back = urllib.parse.urlsplit(approve.headers['location'])
    c.get(f'{back.path}?{back.query}', follow_redirects=False)


def test_new_address_and_upi_payment(signed_in, instamart_stub):
    httpx.post(f'{instamart_stub}/_test/reset')        # the earlier test's identical order would look like a repeat
    c = signed_in
    plan = c.post('/api/plan', json={'destination': '403001', 'start': '2027-07-05', 'days': 4, 'mode': 'road'}).json()
    trip = c.post('/api/trips', json={'plan': plan}).json()
    _connect(c, trip['id'])
    c.post('/api/shop/match', json={'trip_id': trip['id']})
    bad = c.post('/api/shop/address', json={'house': 'Room 4', 'area': 'Calangute', 'pin': '403516', 'lat': 28.6, 'lon': 77.2})
    assert bad.status_code == 400                                        # map pin far from the PIN code
    made = c.post('/api/shop/address', json={'house': 'Room 4, Sea View Inn', 'area': 'Calangute', 'pin': '403516',
                                             'label': 'Hotel'}).json()
    assert made['serviceable'] and made['address']['addressTag'] == 'Hotel'
    assert made['address']['id'] in {a['id'] for a in made['addresses']}

    m = c.post('/api/shop/match', json={'trip_id': trip['id'], 'address_id': made['address']['id']}).json()
    assert m['address']['id'] == made['address']['id']
    lines = [{'key': i['key'], 'spin_id': i['options'][0]['spin_id'], 'sku_id': i['options'][0]['sku_id'],
              'quantity': max(1, i['quantity'])} for i in m['items'] if i['include'] and i['options']]
    cart = c.post('/api/shop/cart', json={'items': lines}).json()
    assert {'gpay', 'phonepe'} <= {a['id'] for a in cart['upi_apps']}
    to_pay, cid = cart['cart']['billBreakdown']['toPay']['value'], str(cart['cart']['cartId'])
    assert c.post('/api/shop/checkout', json={'cart_id': cid, 'to_pay': to_pay, 'payment': 'UPI', 'upi_app': 'nope',
                                              'confirm': True}).status_code == 400
    order = c.post('/api/shop/checkout', json={'cart_id': cid, 'to_pay': to_pay, 'payment': 'UPI', 'upi_app': 'gpay',
                                               'confirm': True}).json()
    assert 'payment' in order, order
    pay = order['payment']
    assert pay['intent_url'].startswith('upi://pay?') and '<svg' in pay['qr_svg'] and pay['status'] == 'PENDING'
    assert c.get('/api/shop/payment').json() == {'status': 'PENDING', 'paid': False, 'over': False}
    httpx.post(pay['test_pay_url'], data={'decision': 'pay'})          # the traveller approves in their UPI app
    assert c.get('/api/shop/payment').json()['paid'] is True
