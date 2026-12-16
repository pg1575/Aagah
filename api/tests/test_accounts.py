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


def _age_checkin(cid, minutes):
    with session() as s:                                   # pretend the time has passed
        s.get(CheckIn, cid).due = dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=minutes)


def test_checkin_reminds_then_tells_contacts_after_grace(signed_in):
    c = signed_in
    assert c.post('/api/checkins', json={'hours': 2}).status_code == 400        # needs a contact first
    assert c.post('/api/contacts', json={'name': 'Asha', 'email': 'bad'}).status_code == 400
    c.post('/api/contacts', json={'name': 'Asha', 'phone': '+91 98765 43210', 'email': 'asha@example.com'})
    ci = c.post('/api/checkins', json={'hours': 2, 'grace_minutes': 30, 'note': 'Trek to Bhrigu Lake',
                                       'lat': 32.29, 'lon': 77.23}).json()
    _age_checkin(ci['id'], 1)
    before = len(mailer.OUTBOX)
    assert asyncio.run(safety.check_overdue()) == 0          # due: the traveller is reminded, contacts not yet
    assert len(mailer.OUTBOX) == before
    assert c.get('/api/checkins').json()['checkins'][0]['status'] == 'due'
    _age_checkin(ci['id'], 31)                               # grace period over
    assert asyncio.run(safety.check_overdue()) == 1
    mail = mailer.OUTBOX[-1]
    assert mail['to'] == 'asha@example.com' and 'Bhrigu Lake' in mail['text'] and 'openstreetmap.org' in mail['text']
    assert 'not necessarily an emergency' in mail['text'] and 'SOS' not in mail['subject']
    assert asyncio.run(safety.check_overdue()) == 0          # never twice
    done = c.post(f"/api/checkins/{ci['id']}/done").json()
    assert 'has checked in' in mailer.OUTBOX[-1]['subject'] and done['told_contacts']['logged_only'] == 1
    assert asyncio.run(safety.check_overdue()) == 0


def test_failed_email_is_recorded_and_retried(signed_in, monkeypatch):
    from aagah_api import notify
    from aagah_api.db import Notification
    c = signed_in
    c.post('/api/contacts', json={'name': 'Asha', 'email': 'asha2@example.com'})
    ci = c.post('/api/checkins', json={'hours': 1, 'grace_minutes': 0}).json()
    _age_checkin(ci['id'], 5)

    async def broken(to, subject, text):
        raise OSError('SMTP down')
    monkeypatch.setattr(mailer, 'send', broken)
    asyncio.run(safety.check_overdue())                      # must not crash the job
    with session() as s:
        row = s.query(Notification).filter(Notification.purpose == 'checkin_overdue',
                                           Notification.dedup_key.like(f"%:{ci['id']}:%")).one()
        assert row.status == 'failed' and 'SMTP down' in row.detail and row.target.startswith('as…@')
    monkeypatch.undo()
    asyncio.run(safety.check_overdue())                      # retried on the next run
    with session() as s:
        row = s.query(Notification).filter(Notification.dedup_key.like(f"%:{ci['id']}:%")).one()
        assert row.status == 'logged_only' and row.attempts == 2


def test_sos_emails_contacts_and_reports_honestly(signed_in):
    c = signed_in
    assert c.post('/api/sos', json={'lat': 32.2, 'lon': 77.1}).status_code == 400
    c.post('/api/contacts', json={'name': 'Ravi', 'email': 'ravi@example.com'})
    r = c.post('/api/sos', json={'lat': 32.2, 'lon': 77.1, 'accuracy_m': 25}).json()
    assert r['contacts'] == 1 and r['sent'] == 1 and r['failed'] == 0 and 'not the same as read' in r['note']
    assert mailer.OUTBOX[-1]['subject'].startswith('SOS from') and 'about 25 m' in mailer.OUTBOX[-1]['text']
    assert c.post('/api/sos/ok').json()['logged_only'] == 1 and 'is OK' in mailer.OUTBOX[-1]['subject']
    for _ in range(4):
        c.post('/api/sos', json={})
    assert c.post('/api/sos', json={}).status_code == 429     # accidental repeated presses are limited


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
    start = dt.date.today()                               # the trip is on while the warning is valid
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
    later = c.post('/api/plan', json={'destination': f'{inside.y},{inside.x}', 'mode': 'train', 'days': 2,
                                      'start': str(dt.date.today() + dt.timedelta(days=3))}).json()
    later['destination'].update(lat=inside.y, lon=inside.x)
    c.post('/api/trips', json={'plan': later})
    assert asyncio.run(push.match_alerts()) == 0               # ends before that trip starts: no alert
    assert c.get(f"/api/trips/{trip['id']}").json()['alerts'][0]['id'] == 'test-alert'
    key = c.get('/api/push/key').json()['key']
    assert len(key) > 80 and '=' not in key


def test_delete_account_removes_everything(signed_in):
    c = signed_in
    c.post('/api/trips', json={'plan': _plan(c)})
    assert c.delete('/api/me').json() == {'deleted': True}
    assert c.get('/api/me').json()['user'] is None


def test_family_link_expires_and_can_be_revoked(signed_in):
    from aagah_api.db import Trip
    c = signed_in
    trip = c.post('/api/trips', json={'plan': _plan(c)}).json()
    r = c.post(f"/api/trips/{trip['id']}/share", json={'hours': 24}).json()
    assert r['expires'] and c.get(f"/api/shared/{r['token']}").status_code == 200
    with session() as s:
        s.get(Trip, trip['id']).share_expires = dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=1)
    assert c.get(f"/api/shared/{r['token']}").status_code == 404
    assert c.get(f"/api/trips/{trip['id']}").json()['shared'] is False
    r2 = c.post(f"/api/trips/{trip['id']}/share").json()           # default: two days after the trip
    assert r2['token'] != r['token'] and c.get(f"/api/shared/{r['token']}").status_code == 404
    c.delete(f"/api/trips/{trip['id']}/share")
    assert c.get(f"/api/shared/{r2['token']}").status_code == 404
    assert c.post(f"/api/trips/{trip['id']}/share", json={'hours': 99999}).status_code == 400


def test_refresh_proposes_itinerary_changes_and_keeps_versions(signed_in):
    from aagah_api.db import Trip
    c = signed_in
    trip = c.post('/api/trips', json={'plan': _plan(c)}).json()
    same = c.post(f"/api/trips/{trip['id']}/refresh").json()        # nothing material changed: applied
    assert same['proposal'] is None and same['versions'] == 1
    with session() as s:                                            # pretend the saved plan had other stops
        t = s.get(Trip, trip['id'])
        p = dict(t.plan)
        p['days'] = [{**d, 'stops': []} for d in p['days']]
        t.plan = p
    r = c.post(f"/api/trips/{trip['id']}/refresh").json()
    assert r['proposal'] and r['proposal']['changes'] and all(not d['stops'] for d in r['plan']['days'])
    assert c.delete(f"/api/trips/{trip['id']}/proposal").json()['proposal'] is None
    c.post(f"/api/trips/{trip['id']}/refresh")
    done = c.post(f"/api/trips/{trip['id']}/proposal/accept").json()
    assert done['proposal'] is None and any(d['stops'] for d in done['plan']['days']) and done['versions'] == 2
    assert c.post(f"/api/trips/{trip['id']}/proposal/accept").status_code == 409


def test_notification_prefs_and_quiet_hours(signed_in, monkeypatch):
    from aagah_api import auth
    c = signed_in
    p = c.get('/api/me/prefs').json()
    assert p['trip_warnings'] and p['checkin_reminders'] and not p['quiet']
    p = c.patch('/api/me/prefs', json={'quiet': True, 'quiet_start': 22, 'quiet_end': 7}).json()
    ist = dt.timezone(dt.timedelta(hours=5, minutes=30))
    assert auth.in_quiet_hours(p, dt.datetime(2026, 12, 16, 23, 30, tzinfo=ist))
    assert auth.in_quiet_hours(p, dt.datetime(2026, 12, 17, 6, 59, tzinfo=ist))
    assert not auth.in_quiet_hours(p, dt.datetime(2026, 12, 17, 7, 0, tzinfo=ist))
    assert c.patch('/api/me/prefs', json={'quiet_start': 25}).status_code == 422


def test_queued_offline_check_in_keeps_its_time(signed_in):
    c = signed_in
    c.post('/api/contacts', json={'name': 'Asha', 'email': 'asha3@example.com'})
    ci = c.post('/api/checkins', json={'hours': 2}).json()
    with session() as s:                                   # started an hour ago
        s.get(CheckIn, ci['id']).created = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=1)
    pressed = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=5)).isoformat()
    done = c.post(f"/api/checkins/{ci['id']}/done", json={'at': pressed}).json()
    assert done['status'] == 'done' and done['closed'][:16] == pressed[:16]
    assert c.post(f"/api/checkins/{ci['id']}/done").json()['status'] == 'done'     # sending twice is harmless
    ci2 = c.post('/api/checkins', json={'hours': 2}).json()                       # a time before the check-in began
    late = c.post(f"/api/checkins/{ci2['id']}/done", json={'at': pressed}).json()  # is not believed
    assert late['closed'][:16] != pressed[:16]
