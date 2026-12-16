"""Community reports are hidden until a moderator publishes them, labelled, expiring, and checked for personal details."""
import datetime as dt

from aagah_api.config import settings
from aagah_api.db import Report, session


def _staff(client, monkeypatch, role):
    me = client.get('/api/me').json()['user']['email']
    monkeypatch.setattr(settings, 'admin_emails', f'{me}:{role}')


def test_report_is_moderated_before_anyone_sees_it(signed_in, monkeypatch):
    c = signed_in
    assert c.post('/api/reports', json={'kind': 'blocked_road', 'lat': 32.3, 'lon': 77.2, 'text': 'short'}).status_code == 422
    r = c.post('/api/reports', json={'kind': 'blocked_road', 'lat': 32.30, 'lon': 77.20, 'place': 'Manali–Rohtang road',
                                     'text': 'Landslide debris near Kothi, one lane open, long queue.'}).json()
    assert r['status'] == 'pending'
    assert c.get('/api/reports?lat=32.3&lon=77.2').json()['reports'] == []      # not public yet
    assert c.post(f"/api/admin/reports/{r['id']}", json={'action': 'publish'}).status_code == 404   # not staff
    _staff(c, monkeypatch, 'auditor')
    assert c.post(f"/api/admin/reports/{r['id']}", json={'action': 'publish'}).status_code == 403   # read-only role
    _staff(c, monkeypatch, 'moderator')
    assert any(x['id'] == r['id'] for x in c.get('/api/admin/reports').json()['reports'])
    c.post(f"/api/admin/reports/{r['id']}", json={'action': 'publish'})
    shown = c.get('/api/reports?lat=32.3&lon=77.2').json()['reports']
    assert shown[0]['label'] == 'Community report' and shown[0]['kind_label'] == 'Road blocked'
    c.post(f"/api/admin/reports/{r['id']}", json={'action': 'verify', 'note': 'Confirmed with Kullu police'})
    assert c.get('/api/reports?lat=32.3&lon=77.2').json()['reports'][0]['label'] == 'Verified by Aagah'
    with session() as s:                                         # road reports expire
        s.get(Report, r['id']).expires = dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=1)
    assert c.get('/api/reports?lat=32.3&lon=77.2').json()['reports'] == []
    _staff(c, monkeypatch, 'super_admin')                        # moderators do not see the audit log
    assert c.get('/api/admin/status').json()['audit'][0]['action'].startswith('report_')


def test_reports_with_phone_numbers_need_a_moderator_note(signed_in, monkeypatch):
    c = signed_in
    r = c.post('/api/reports', json={'kind': 'safety_issue', 'lat': 28.6, 'lon': 77.2,
                                     'text': 'Tout harassing tourists, call him on 98765 43210 to complain'}).json()
    _staff(c, monkeypatch, 'moderator')
    q = c.get('/api/admin/reports').json()['reports']
    assert 'contains_phone' in next(x for x in q if x['id'] == r['id'])['flags']
    assert c.post(f"/api/admin/reports/{r['id']}", json={'action': 'publish'}).status_code == 400
    assert c.post(f"/api/admin/reports/{r['id']}", json={'action': 'reject'}).json()['status'] == 'rejected'


def test_safety_profile_labels_every_part(client):
    p = client.get('/api/safety-profile?lat=32.2432&lon=77.1892&cell=0&elevation=2050').json()
    assert p['official']['label'] == 'Official' and p['help']['label'].startswith('From the map')
    assert p['help']['nearest']['hospital'] and p['typical']['terrain'] and p['unknown']
    assert {e['number'] for e in p['emergency']} >= {'112', '1363'}
