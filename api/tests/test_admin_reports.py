"""Roles, admin pages, audit log, and traveller reports with moderation."""
import datetime as dt
import time

from fastapi.testclient import TestClient

from aagah_api import db, reports
from aagah_api.config import settings
from aagah_api.main import app


def sign_in(email: str) -> TestClient:
    c = TestClient(app, base_url='http://localhost:8000')
    c.__enter__()
    link = c.post('/api/auth/email', json={'email': email, 'next': '/'}).json()['dev_link']
    c.get(link.replace('http://localhost:8000', ''), follow_redirects=False)
    return c


def make_admin(monkeypatch):
    email = f'boss{time.time_ns()}@example.com'
    monkeypatch.setattr(settings, 'admin_emails', (email,))
    return sign_in(email), email


def test_roles_gate_the_admin_pages(monkeypatch, signed_in):
    assert signed_in.get('/api/admin/overview').status_code == 403
    assert signed_in.get('/api/admin/reports').status_code == 403
    anon = TestClient(app, base_url='http://localhost:8000')
    assert anon.get('/api/admin/overview').status_code == 401
    boss, _ = make_admin(monkeypatch)
    assert boss.get('/api/me').json()['user']['role'] == 'admin'
    o = boss.get('/api/admin/overview').json()
    assert {'users', 'trips', 'checkins', 'messages_7d', 'warnings', 'ai', 'reports', 'sources'} <= set(o)
    assert any(s['key'] == 'sachet' for s in o['sources'])


def test_role_change_is_audited_and_last_admin_is_protected(monkeypatch, signed_in):
    boss, _ = make_admin(monkeypatch)
    me_id = signed_in.get('/api/me').json()['user']['id']
    users = boss.get('/api/admin/users').json()['items']
    row = next(u for u in users if u['id'] == me_id)
    assert '@' in row['who'] and '•••' in row['who'], 'emails are masked'
    assert boss.post(f'/api/admin/users/{me_id}/role', json={'role': 'king'}).status_code == 400
    assert boss.post(f'/api/admin/users/{me_id}/role', json={'role': 'moderator'}).json()['role'] == 'moderator'
    assert signed_in.get('/api/me').json()['user']['role'] == 'moderator'
    # a moderator sees the overview and reports but not users, messages or the audit log
    assert signed_in.get('/api/admin/overview').status_code == 200
    assert signed_in.get('/api/admin/reports').status_code == 200
    assert signed_in.get('/api/admin/users').status_code == 403
    assert signed_in.get('/api/admin/audit').status_code == 403
    log = boss.get('/api/admin/audit').json()['items']
    assert log[0]['action'] == 'role_change' and log[0]['detail']['after'] == 'moderator'
    assert '@' in log[0]['actor'] and '•••' in log[0]['actor']
    # the only stored admin cannot remove themselves
    monkeypatch.setattr(settings, 'admin_emails', ())
    with db.session() as s:
        for u in s.query(db.User).filter(db.User.role == 'admin'):
            u.role = None
    boss_id = boss.get('/api/me').json()['user']['id']
    with db.session() as s:
        s.get(db.User, boss_id).role = 'admin'
    r = boss.post(f'/api/admin/users/{boss_id}/role', json={'role': None})
    assert r.status_code == 400 and 'only admin' in r.json()['message']


def test_report_flow_moderation_expiry_and_privacy(monkeypatch, signed_in):
    c = signed_in
    assert c.post('/api/reports', json={'kind': 'volcano', 'lat': 32.3, 'lon': 77.2}).status_code == 400
    assert c.post('/api/reports', json={'kind': 'other', 'text': 'hm', 'lat': 32.3, 'lon': 77.2}).status_code == 400
    assert c.post('/api/reports', json={'kind': 'landslide', 'lat': 50, 'lon': 77.2}).status_code == 422
    r = c.post('/api/reports', json={'kind': 'landslide', 'lat': 32.3712, 'lon': 77.2468,
                                     'text': 'Debris near Gulaba, call me on 98765 43210 or a.b@x.com'}).json()
    assert '[number removed]' in r['text'] and '[email removed]' in r['text'] and '98765' not in r['text']
    assert r['status'] == 'pending' and r['official'] is False and 'moderator' in r['message']
    assert r['place'].startswith('near ')
    # not visible until approved
    assert c.get('/api/reports', params={'lat': 32.37, 'lon': 77.24}).json()['reports'] == []
    boss, _ = make_admin(monkeypatch)
    q = boss.get('/api/admin/reports').json()['reports']
    assert any(x['id'] == r['id'] for x in q)
    assert boss.post(f"/api/admin/reports/{r['id']}", json={'action': 'reject'}).status_code == 400   # needs a reason
    assert boss.post(f"/api/admin/reports/{r['id']}", json={'action': 'approve'}).json()['status'] == 'approved'
    near = c.get('/api/reports', params={'lat': 32.37, 'lon': 77.24, 'radius_km': 20}).json()['reports']
    assert len(near) == 1 and near[0]['distance_km'] < 1 and 'Not an official warning' in near[0]['label']
    far = c.get('/api/reports', params={'lat': 28.6, 'lon': 77.2}).json()['reports']
    assert far == []
    assert reports.along([(32.30, 77.20), (32.40, 77.25)], 10)
    assert reports.along([(28.6, 77.2)], 10) == []
    # expiry
    with db.session() as s:
        s.get(db.Report, r['id']).expires = dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=1)
    assert c.get('/api/reports', params={'lat': 32.37, 'lon': 77.24}).json()['reports'] == []
    # audit
    assert boss.get('/api/admin/audit').json()['items'][0]['action'] == 'report_approve'
    # the reporter sees what happened to their reports
    mine = c.get('/api/reports/mine').json()['reports']
    assert mine[0]['status'] == 'approved'


def test_report_rate_limit(signed_in):
    for _ in range(reports.PER_HOUR):
        assert signed_in.post('/api/reports', json={'kind': 'fog', 'lat': 28.9, 'lon': 77.0}).status_code == 200
    assert signed_in.post('/api/reports', json={'kind': 'fog', 'lat': 28.9, 'lon': 77.0}).status_code == 429


def test_reports_need_sign_in(client):
    assert client.post('/api/reports', json={'kind': 'fog', 'lat': 28.9, 'lon': 77.0}).status_code == 401


def test_security_headers(client):
    r = client.get('/api/health')
    h = r.headers
    assert h['x-content-type-options'] == 'nosniff' and h['x-frame-options'] == 'DENY'
    csp = h['content-security-policy']
    assert "default-src 'self'" in csp and "frame-ancestors 'none'" in csp and "object-src 'none'" in csp
    assert 'unsafe-eval' not in csp and "script-src 'self'" in csp
    assert h['cache-control'] == 'no-store'
