"""Family links that expire and can be renewed; check-in reminder before escalation; notification log."""
import asyncio
import datetime as dt

from aagah_api import mailer, notify, safety
from aagah_api.db import CheckIn, NotificationLog, Trip, session
from sqlalchemy import select


def _trip(c):
    plan = c.post('/api/plan', json={'destination': '175131', 'start': (dt.date.today() + dt.timedelta(days=5)).isoformat(),
                                     'days': 3}).json()
    return c.post('/api/trips', json={'plan': plan}).json()


def test_family_link_expires_renews_and_counts_views(signed_in):
    c = signed_in
    trip = _trip(c)
    r = c.post(f"/api/trips/{trip['id']}/share").json()
    tok, exp = r['token'], dt.datetime.fromisoformat(r['expires'])
    end = dt.date.fromisoformat(trip['end'])
    assert exp.date() == end + dt.timedelta(days=3), 'default: three days after the trip ends'
    assert c.get(f'/api/shared/{tok}').status_code == 200
    c.get(f'/api/shared/{tok}')
    mine = c.get(f"/api/trips/{trip['id']}").json()
    assert mine['share_views'] == 2 and mine['share_last_viewed'] and mine['shared']
    shared = c.get(f'/api/shared/{tok}').json()
    assert 'share_views' not in shared and 'share_token' not in shared and shared['share_expires']

    # a chosen length
    r = c.post(f"/api/trips/{trip['id']}/share", json={'days': 1}).json()
    assert r['token'] == tok and dt.datetime.fromisoformat(r['expires']) < exp
    assert c.post(f"/api/trips/{trip['id']}/share", json={'days': 0}).status_code == 422

    # expired: 410, and the traveller's page shows it as not shared
    with session() as s:
        s.get(Trip, trip['id']).share_expires = dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=1)
    g = c.get(f'/api/shared/{tok}')
    assert g.status_code == 410 and 'expired' in g.json()['message']
    assert c.get(f"/api/trips/{trip['id']}").json()['shared'] is False

    # sharing again after expiry gives a new link; renew replaces a live link
    new = c.post(f"/api/trips/{trip['id']}/share").json()['token']
    assert new != tok and c.get(f'/api/shared/{new}').status_code == 200
    newer = c.post(f"/api/trips/{trip['id']}/share", json={'renew': True}).json()['token']
    assert newer != new and c.get(f'/api/shared/{new}').status_code == 404
    assert c.get(f"/api/trips/{trip['id']}").json()['share_views'] == 0

    # turned off
    c.delete(f"/api/trips/{trip['id']}/share")
    assert c.get(f'/api/shared/{newer}').status_code == 404


def test_checkin_reminds_then_escalates_and_logs_everything(signed_in):
    c = signed_in
    c.post('/api/contacts', json={'name': 'Asha', 'email': 'asha@example.com'})
    ci = c.post('/api/checkins', json={'hours': 1, 'note': 'Hampta pass'}).json()
    assert ci['status'] == 'open' and ci['contacts_told_after'] > ci['due']
    with session() as s:
        s.get(CheckIn, ci['id']).due = dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=2)
    assert asyncio.run(safety.check_overdue()) == 0
    row = c.get('/api/checkins').json()['checkins'][0]
    assert row['status'] == 'reminded' and row['reminded_at']
    # checking in during the grace period: nobody is told, and the job does nothing more
    c.post(f"/api/checkins/{ci['id']}/done")
    with session() as s:
        s.get(CheckIn, ci['id']).due = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=2)
    assert asyncio.run(safety.check_overdue()) == 0
    assert c.get('/api/checkins').json()['checkins'][0]['status'] == 'done'
    log = c.get('/api/notifications').json()['items']
    # escalation with no mail server: recorded as attempted, none emailed
    ci2 = c.post('/api/checkins', json={'hours': 1}).json()
    with session() as s:
        s.get(CheckIn, ci2['id']).due = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=1)
    asyncio.run(safety.check_overdue()); asyncio.run(safety.check_overdue())
    row = next(x for x in c.get('/api/checkins').json()['checkins'] if x['id'] == ci2['id'])
    assert row['status'] == 'alerted' and row['contacts_attempted'] == 1 and row['contacts_emailed'] == 0
    log = c.get('/api/notifications').json()['items']
    assert any(n['purpose'] == 'checkin_reminder' and n['status'] == 'no_device' for n in log), \
        'a reminder that could not reach a phone is recorded as such'
    # done twice is harmless and sends nothing
    n = len(mailer.OUTBOX)
    c.post(f"/api/checkins/{ci['id']}/done")
    assert len(mailer.OUTBOX) == n


def test_notification_log_masks_recipients(signed_in):
    c = signed_in
    c.post('/api/contacts', json={'name': 'Ravi', 'email': 'ravi.kumar@example.com'})
    c.post('/api/sos', json={'lat': 30.1, 'lon': 78.2})
    items = c.get('/api/notifications').json()['items']
    sos = [n for n in items if n['purpose'] == 'sos']
    assert sos and sos[0]['to'] == 'r•••@example.com' and sos[0]['status'] == 'not_sent'
    assert notify.mask('+91 98765 43210') == '•••10'
    with session() as s:
        assert not s.scalars(select(NotificationLog).where(NotificationLog.to_masked.like('%ravi.kumar%'))).first()


def test_notifications_need_sign_in(client):
    assert client.get('/api/notifications').status_code == 401


def test_old_database_gets_new_columns(tmp_path):
    """An existing user database from before this change opens and gains the new columns."""
    import sqlite3
    from sqlalchemy import create_engine, inspect
    from aagah_api import db
    path = tmp_path / 'old.sqlite'
    con = sqlite3.connect(path)
    con.execute('CREATE TABLE trips (id INTEGER PRIMARY KEY, user_id INTEGER, title VARCHAR(200), request JSON, plan JSON, '
                'start DATE, "end" DATE, lat FLOAT, lon FLOAT, share_token VARCHAR(64), created DATETIME, updated DATETIME)')
    con.commit(); con.close()
    eng = create_engine(f'sqlite:///{path}')
    old = db.engine
    try:
        db.engine = eng
        db.Base.metadata.create_all(eng)
        db._add_missing_columns()
        cols = {c['name'] for c in inspect(eng).get_columns('trips')}
        assert {'share_expires', 'share_views', 'share_last_viewed'} <= cols
        db._add_missing_columns()          # running again is harmless
    finally:
        db.engine = old
