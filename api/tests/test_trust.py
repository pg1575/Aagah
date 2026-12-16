"""Trust rules: warnings keep their official severity, cancelled and test messages disappear, stale feeds are never
shown as 'no warnings', and a journey's overall risk is its worst finding."""
import datetime as dt
import time
from pathlib import Path

from shapely.geometry import Polygon, box
from shapely.prepared import prep

from aagah_api import journey, live, planner, risk
from conftest import HOURLY_FAKE

FIX = Path(__file__).resolve().parent / 'fixtures'
IST = journey.IST


def _alert(ident, shape, *, severity='Severe', event='Dense Fog', sender='Haryana-SDMA', hours=(-1, 30), sent=None,
           msg_type='Alert', status='Actual', refs=()):
    now = dt.datetime.now(dt.timezone.utc)
    a = live.Alert(id=ident, event=event, severity=severity, urgency='Expected', certainty='Likely',
                   headline=f'{event} test warning {ident}', description='', instruction='Drive slowly.',
                   sender=sender, area='Test districts', effective=(now + dt.timedelta(hours=hours[0])).isoformat(),
                   expires=(now + dt.timedelta(hours=hours[1])).isoformat(), sent=sent or now.isoformat(),
                   language='en-IN', msg_type=msg_type, status=status, references=list(refs))
    a._shapes = [prep(shape)]
    a.has_geometry = True
    return a


# a box around the plains part of the Delhi-Manali route (Panipat to Ambala)
HARYANA = box(76.6, 29.2, 77.2, 30.5)


def test_cancel_removes_the_warning_and_test_messages_are_ignored():
    store = live.AlertStore()
    store.add(_alert('111', HARYANA))
    assert [a.id for a in store.at(29.4, 76.97)] == ['111']
    store.add(_alert('222', HARYANA, status='Exercise'))
    assert '222' not in store.alerts
    store.add(_alert('333', HARYANA, msg_type='Cancel', refs=['111']))
    assert store.at(29.4, 76.97) == [] and store.cancelled['111'].cancelled


def test_cancel_reference_is_read_from_cap():
    xml = (FIX / 'cap_avalanche.xml').read_text().replace('<cap:msgType>Update</cap:msgType>',
                                                         '<cap:msgType>Cancel</cap:msgType>')
    a = live.parse_cap(xml, '555')                  # a cancel message has its own id and points at the original
    assert a.msg_type == 'Cancel' and a.references == ['1796292301714011']
    store = live.AlertStore()
    store.add(_alert('1796292301714011', HARYANA))
    store.add(a)
    assert '1796292301714011' in store.cancelled and not store.active()
    b = live.parse_cap((FIX / 'cap_avalanche.xml').read_text(), '999')
    assert b.references == ['1796292301714011'] and b.cap_id.startswith('IN-') and b.status == 'Actual'


def test_reissued_warnings_are_shown_once_per_place():
    early = _alert('1', HARYANA, sent='2026-12-16T10:00:00+05:30')
    late = _alert('2', HARYANA, sent='2026-12-16T12:00:00+05:30')
    late.expires = early.expires
    other = _alert('3', HARYANA, sender='IMD-Chandigarh')
    assert {a.id for a in live.collapse([early, late, other])} == {'2', '3'}


def test_stale_feed_is_reported_not_hidden(client):
    live.SOURCES['sachet'].fail('ConnectError')
    try:
        r = client.get('/api/alerts?lat=29.4&lon=76.97').json()
        assert r['alerts'] == [] and r['stale'] is True
        assert client.get('/api/sources').json()['sources'][0]['status'] in ('degraded', 'down')
    finally:
        live.SOURCES['sachet'].ok()
    live.STORE.updated = time.time()
    assert client.get('/api/alerts?lat=29.4&lon=76.97').json()['stale'] is False


def _journey(client, **kw):
    depart = (dt.datetime.now(IST) + dt.timedelta(days=1)).replace(hour=5, minute=0, second=0, microsecond=0)
    r = client.post('/api/journey', json={'origin': '110001', 'destination': 'Q83443',
                                          'depart': depart.strftime('%Y-%m-%dT%H:%M'), **kw})
    assert r.status_code == 200, r.text
    return r.json()


def test_journey_finds_fog_at_the_time_you_pass(client):
    HOURLY_FAKE.fog_hours = {6, 7}                 # fog early morning only (test fixture, not real weather)
    j = _journey(client)
    r = j['routes'][0]
    fog = [f for f in r['risk']['findings'] if f['title'] in ('Dense fog', 'Very dense fog')]
    assert fog and all(f['severity'] == 'high' and f['source_kind'] == 'forecast' for f in fog)
    passed = {w['n']: w['eta'][11:13] for w in r['waypoints']}
    assert all(passed[f['segment']] in ('05', '06', '07') for f in fog)       # only where you are at 6-7 am
    assert r['risk']['overall'] == 'high'                                   # the worst finding wins
    assert any(f['title'] == 'Road status not checked' for f in r['risk']['limitations'])
    assert j['road_status']['checked'] is False and 'safe' not in r['why'].lower()


def test_no_hazard_is_never_called_safe(client):
    r = _journey(client)['routes'][0]
    assert r['risk']['overall'] in ('info', 'low', 'moderate', 'high')
    assert 'safe' not in r['why'].lower()


def test_official_warning_keeps_its_severity_and_raises_the_trip(client):
    live.STORE.alerts['77'] = _alert('77', HARYANA, severity='Extreme')
    j = _journey(client)
    f = next(f for f in j['routes'][0]['risk']['findings'] if f.get('alert_id') == '77')
    assert f['official_severity'] == 'Extreme' and f['severity'] == 'severe' and f['source_kind'] == 'official'
    assert j['routes'][0]['risk']['overall'] == 'severe'


def test_warning_that_ends_before_you_arrive_is_only_information(client):
    live.STORE.alerts['78'] = _alert('78', HARYANA, severity='Severe', hours=(-5, 2))
    j = _journey(client)                                                     # leaves tomorrow at 5 am
    f = next(f for f in j['routes'][0]['risk']['findings'] if f.get('alert_id') == '78')
    assert f['severity'] == 'info' and f['official_severity'] == 'Severe'


def test_missing_forecast_falls_back_to_typical_weather_and_says_so(client):
    HOURLY_FAKE.missing = True
    r = _journey(client)['routes'][0]
    assert all(w['weather']['kind'] == 'typical' for w in r['waypoints'])
    assert any(f['title'].startswith('Live forecast unavailable') for f in r['risk']['limitations'])


def test_plan_level_includes_warnings_at_the_destination(client):
    manali = box(77.0, 32.0, 77.4, 32.5)
    live.STORE.alerts['80'] = _alert('80', manali, severity='Severe', event='Avalanche', hours=(-1, 24 * 20))
    start = dt.date.today() + dt.timedelta(days=3)
    p = client.post('/api/plan', json={'destination': 'Q83443', 'start': str(start), 'days': 3, 'mode': 'train'}).json()
    assert p['signals']['level'] == 'high'
    f = next(f for f in p['risk']['findings'] if f.get('alert_id') == '80')
    assert f['official_severity'] == 'Severe'


def test_worst_finding_is_never_averaged_away():
    fs = [risk.Finding(kind='terrain', severity='low', title='x', detail='', source='s', source_kind='terrain')
          for _ in range(20)]
    fs.append(risk.Finding(kind='warning', severity='severe', title='y', detail='', source='s', source_kind='official'))
    s = risk.summarise(fs)
    assert s['overall'] == 'severe' and s['trip_level'] == 'high' and s['findings'][0]['severity'] == 'severe'


def test_departure_is_never_in_the_past():
    d = planner._departure(dt.date.today(), 0)
    assert d >= dt.datetime.now(IST)


def test_operations_page_is_for_staff_only(signed_in, client, monkeypatch):
    from aagah_api.config import settings
    me = signed_in.get('/api/me').json()['user']['email']
    assert signed_in.get('/api/admin/status').status_code == 404          # not staff: the page does not exist
    monkeypatch.setattr(settings, 'admin_emails', f'{me}:auditor')
    r = signed_in.get('/api/admin/status').json()
    assert r['you']['role'] == 'auditor' and {s['key'] for s in r['sources']} >= {'sachet', 'open_meteo', 'osrm'}
    assert signed_in.post('/api/admin/refresh-warnings').status_code == 403  # auditors only read
    monkeypatch.setattr(settings, 'admin_emails', f'{me}:alert_ops')

    async def fake_refresh():
        return 0
    monkeypatch.setattr(live.STORE, 'refresh', fake_refresh)
    assert signed_in.post('/api/admin/refresh-warnings').status_code == 200
    monkeypatch.setattr(settings, 'admin_emails', f'{me}:super_admin')
    assert signed_in.get('/api/admin/status').json()['audit'][0]['action'] == 'refresh_warnings'


def test_sign_out_everywhere(client):
    import time as _t
    from fastapi.testclient import TestClient
    from aagah_api.main import app
    import datetime as _dt
    from aagah_api.db import SessionRow, get_or_create_user, session as _s
    email = f'multi{_t.time_ns()}@example.com'
    devices = []
    with _s() as s:
        uid = get_or_create_user(s, email).id
    for _ in range(2):                                   # two phones signed in to the same account
        with _s() as s:
            row = SessionRow(user_id=uid, expires=_dt.datetime.now(_dt.timezone.utc) + _dt.timedelta(days=1))
            s.add(row)
            s.flush()
            sid = row.id
        c = TestClient(app, base_url='http://localhost:8000', cookies={'aagah_session': sid})
        assert c.get('/api/me').json()['user']['email'] == email
        devices.append(c)
    assert devices[0].post('/api/auth/logout-all').json()['sessions_ended'] == 2
    assert devices[1].get('/api/me').json()['user'] is None          # the other phone is signed out too


def test_rate_limit_and_security_headers(client, monkeypatch):
    from aagah_api import security
    monkeypatch.setattr(security, 'RULES', [('/api/health', None, 0, 0), ('/api/', None, 3, 60)])
    security._hits.clear()
    codes = [client.get('/api/states').status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]
    assert client.get('/api/health').status_code == 200              # health checks are never limited
    security._hits.clear()
    r = client.get('/api/states')
    assert r.headers['x-frame-options'] == 'DENY' and r.headers['x-content-type-options'] == 'nosniff'
    assert "frame-ancestors 'none'" in security.csp() and "default-src 'self'" in security.csp()


def test_retention_removes_old_rows():
    import datetime as _dt
    from aagah_api import security
    from aagah_api.db import Notification, session as _s
    with _s() as s:
        s.add(Notification(channel='email', purpose='x', target='a…@b', dedup_key=f'old{time.time_ns()}', status='accepted',
                           updated=_dt.datetime.now(_dt.timezone.utc) - _dt.timedelta(days=100)))
    assert security.retention()['notifications'] >= 1
