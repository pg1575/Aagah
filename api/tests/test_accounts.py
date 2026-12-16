"""Sign-in, trips, family links, contacts, check-ins, SOS, push and account deletion."""
import asyncio
import datetime as dt
from pathlib import Path

from aagah_api import live, mailer, push, safety
from aagah_api.db import CheckIn, session

FIX = Path(__file__).resolve().parent / 'fixtures'


def _plan(client):
    r = client.post('/api/plan', json={'destination': '175131', 'origin': '110001', 'start': '2027-07-12', 'days': 5,
                                       'mode': 'road'})
    return r.json()


def test_sign_in_link_is_single_use(client):
    r = client.post('/api/auth/email', json={'email': 'once@example.com'})
    link = r.json()['dev_link'].replace('http://localhost:8000', '')
    assert client.get(link, follow_redirects=False).headers['location'] == '/'
    again = client.get(link, follow_redirects=False)
    assert 'error=expired' in again.headers['location']
    assert client.post('/api/auth/email', json={'email': 'not-an-email'}).status_code == 400


def test_trips_need_sign_in(client):
    assert client.get('/api/trips').status_code == 401


def test_trip_lifecycle_and_family_link(signed_in):
    c = signed_in
    trip = c.post('/api/trips', json={'plan': _plan(c)}).json()
    assert c.get('/api/trips').json()['trips'][0]['id'] == trip['id']
    token = c.post(f"/api/trips/{trip['id']}/share").json()['token']
    shared = c.get(f'/api/shared/{token}').json()
    assert shared['title'] == trip['title'] and 'contacts' not in shared
    c.delete(f"/api/trips/{trip['id']}/share")
    assert c.get(f'/api/shared/{token}').status_code == 404
    assert c.post(f"/api/trips/{trip['id']}/refresh").status_code == 200
    assert c.delete(f"/api/trips/{trip['id']}").json() == {'deleted': True}


def test_checkin_alerts_contacts_when_overdue(signed_in):
    c = signed_in
    assert c.post('/api/checkins', json={'hours': 2}).status_code == 400        # needs a contact first
    assert c.post('/api/contacts', json={'name': 'Asha', 'email': 'bad'}).status_code == 400
    c.post('/api/contacts', json={'name': 'Asha', 'phone': '+91 98765 43210', 'email': 'asha@example.com'})
    ci = c.post('/api/checkins', json={'hours': 2, 'note': 'Trek to Bhrigu Lake', 'lat': 32.29, 'lon': 77.23}).json()
    with session() as s:                                   # pretend the time has passed
        s.get(CheckIn, ci['id']).due = dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=1)
    n_mail = len(mailer.OUTBOX)
    assert asyncio.run(safety.check_overdue()) == 0, 'first the traveller is reminded, family is not told yet'
    assert len(mailer.OUTBOX) == n_mail
    assert c.get('/api/checkins').json()['checkins'][0]['status'] == 'reminded'
    with session() as s:                                   # the grace period passes too
        s.get(CheckIn, ci['id']).due = dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=16)
    sent = asyncio.run(safety.check_overdue())
    assert sent == 1 and mailer.OUTBOX[-1]['to'] == 'asha@example.com'
    assert 'even after a reminder' in mailer.OUTBOX[-1]['text']
    assert 'Bhrigu Lake' in mailer.OUTBOX[-1]['text'] and 'openstreetmap.org' in mailer.OUTBOX[-1]['text']
    c.post(f"/api/checkins/{ci['id']}/done")
    assert 'checked in safely' in mailer.OUTBOX[-1]['subject']
    assert asyncio.run(safety.check_overdue()) == 0


def test_sos_emails_contacts(signed_in):
    c = signed_in
    assert c.post('/api/sos', json={'lat': 32.2, 'lon': 77.1}).status_code == 400
    c.post('/api/contacts', json={'name': 'Ravi', 'email': 'ravi@example.com'})
    # no mail server in tests: the answer says so instead of claiming the email went out
    assert c.post('/api/sos', json={'lat': 32.2, 'lon': 77.1}).json() == {'sent': 0, 'attempted': 1, 'not_sent': 1, 'failed': 0}
    assert mailer.OUTBOX[-1]['subject'].startswith('SOS from')


def test_warning_on_trip_is_recorded_and_pushed(signed_in, monkeypatch):
    c = signed_in
    a = live.parse_cap((FIX / 'cap_avalanche.xml').read_text(), 'test-alert')
    a.polygons = live.parse_polygon_file((FIX / 'polygon_ganderbal.xml').read_text())
    from shapely.geometry import Polygon
    from shapely.prepared import prep
    poly = Polygon([(lon, lat) for lat, lon in a.polygons[0]]).buffer(0)
    a._shapes = [prep(poly)]
    a.expires = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=6)).isoformat()
    live.STORE.alerts['test-alert'] = a
    inside = poly.representative_point()
    start = dt.date.today() + dt.timedelta(days=2)
    plan = c.post('/api/plan', json={'destination': f'{inside.y},{inside.x}', 'start': str(start), 'days': 3,
                                     'mode': 'train'}).json()
    plan['destination'].update(lat=inside.y, lon=inside.x)
    trip = c.post('/api/trips', json={'plan': plan}).json()
    assert c.post('/api/push/subscribe', json={'endpoint': 'http://insecure', 'keys': {}}).status_code == 400
    c.post('/api/push/subscribe', json={'endpoint': 'https://push.example/abc', 'keys': {'p256dh': 'x', 'auth': 'y'}})
    sent = []
    monkeypatch.setattr(push, '_send', lambda sub, payload: sent.append(payload) or True)
    assert asyncio.run(push.match_alerts()) == 1
    assert sent and 'Avalanche' in sent[0]['title']
    assert asyncio.run(push.match_alerts()) == 0               # only once per warning
    assert c.get(f"/api/trips/{trip['id']}").json()['alerts'][0]['id'] == 'test-alert'
    key = c.get('/api/push/key').json()['key']
    assert len(key) > 80 and '=' not in key


def test_delete_account_removes_everything(signed_in):
    c = signed_in
    c.post('/api/trips', json={'plan': _plan(c)})
    assert c.delete('/api/me').json() == {'deleted': True}
    assert c.get('/api/me').json()['user'] is None
