"""Phone sign-in, OpenStreetMap help points, the AI planner (with Claude replaced by a script), migration."""
import datetime as dt
import sqlite3

import pytest

from aagah_api import ai, auth, geo, sms
from aagah_api.config import settings


@pytest.fixture(autouse=True)
def fresh_limits():
    auth._texted.clear()
    auth._texted_ip.clear()
    ai._used.clear()
    sms.OUTBOX.clear()
    yield


def test_phone_numbers_are_normalised():
    assert auth.normal_phone('98765 43210') == '+919876543210'
    assert auth.normal_phone('+91-98765-43210') == '+919876543210'
    assert auth.normal_phone('09876543210') == '+919876543210'
    assert auth.normal_phone('12345 67890') is None          # Indian mobiles start 6 to 9
    assert auth.normal_phone('98765') is None


def test_phone_sign_in(client):
    r = client.post('/api/auth/phone', json={'phone': '9876543210', 'next': '/trips'})
    assert r.status_code == 200 and r.json()['dev_code'] == sms.OUTBOX[-1][1]
    code = r.json()['dev_code']
    wrong = '000000' if code != '000000' else '111111'
    bad = client.post('/api/auth/phone/verify', json={'phone': '9876543210', 'code': wrong})
    assert bad.status_code == 400 and '4 tries left' in bad.json()['message']
    ok = client.post('/api/auth/phone/verify', json={'phone': '+91 98765 43210', 'code': code})
    assert ok.status_code == 200 and ok.json()['next'] == '/trips'
    me = client.get('/api/me').json()['user']
    assert me['phone'] == '+919876543210' and me['email'] is None
    again = client.post('/api/auth/phone/verify', json={'phone': '9876543210', 'code': code})
    assert again.status_code == 400                         # single use


def test_phone_codes_are_rate_limited_and_lock_after_five_tries(client):
    client.post('/api/auth/phone', json={'phone': '9123456780'})
    assert client.post('/api/auth/phone', json={'phone': '9123456780'}).status_code == 429
    code = sms.OUTBOX[-1][1]
    wrong = '000000' if code != '000000' else '111111'
    for _ in range(5):
        client.post('/api/auth/phone/verify', json={'phone': '9123456780', 'code': wrong})
    assert client.post('/api/auth/phone/verify', json={'phone': '9123456780', 'code': code}).status_code == 400


def test_help_comes_from_openstreetmap_in_a_mix_of_kinds(client):
    r = client.get('/api/help-near', params={'lat': 32.24, 'lon': 77.19, 'mix': 1}).json()
    kinds = {h['kind'] for h in r['help']}
    assert {'hospital', 'police'} <= kinds and 'OpenStreetMap' in r['source']
    assert any('Manali' in h['name'] for h in r['help'] if h['kind'] == 'police')


class Script:
    """Stands in for Claude: returns the next scripted reply and keeps what it was sent."""
    def __init__(self, replies):
        self.replies, self.calls = list(replies), []

    async def __call__(self, messages, system, tools=None, tool_choice=None, max_tokens=900):
        self.calls.append({'messages': messages, 'system': system, 'tools': tools, 'tool_choice': tool_choice})
        return self.replies.pop(0)


def test_ai_is_off_without_a_key(client):
    assert client.get('/api/ai/status').json()['enabled'] is False
    assert client.post('/api/ai/plan', json={'text': 'Four days in Manali in July'}).status_code == 503


def test_ai_plan_turns_words_into_a_rules_plan(client, monkeypatch):
    monkeypatch.setattr(settings, 'anthropic_api_key', 'test-key')
    start = (dt.date.today() + dt.timedelta(days=20)).isoformat()
    script = Script([
        {'stop_reason': 'tool_use', 'content': [{'type': 'tool_use', 'id': 't1', 'name': 'set_trip', 'input': {
            'destination': 'Manali', 'origin': 'New Delhi', 'start': start, 'days': 5, 'adults': 2, 'children': 0,
            'seniors': 2, 'mode': 'road', 'interests': ['nature', 'spiritual'], 'pace': 'relaxed',
            'assumed': ['Travelling by road']}}]},
        {'stop_reason': 'end_turn', 'content': [{'type': 'text', 'text': 'Expect cool evenings in Manali.'}]},
    ])
    monkeypatch.setattr(ai, 'claude', script)
    r = client.post('/api/ai/plan', json={'text': 'Five relaxed days in Manali with my parents, driving from Delhi'})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d['plan']['destination']['name'] == 'Manali' and d['request']['seniors'] == 2
    assert d['plan']['origin'] and d['understood']['assumed'] == ['Travelling by road']
    assert d['summary'] == 'Expect cool evenings in Manali.'
    # Claude only ever sees the plan digest, never kit products or Instamart data
    sent = script.calls[1]['messages'][0]['content']
    assert 'Manali' in sent and 'spinId' not in sent and 'Instamart' not in sent


def test_ai_answers_with_tools(client, monkeypatch):
    monkeypatch.setattr(settings, 'anthropic_api_key', 'test-key')
    plan = {'destination': {'name': 'Manali', 'district': 'Kullu', 'state': 'Himachal Pradesh', 'lat': 32.24, 'lon': 77.19},
            'start': '2027-07-12', 'end': '2027-07-16', 'signals': {'level': 'medium', 'notes': []}, 'days': []}
    script = Script([
        {'stop_reason': 'tool_use', 'content': [{'type': 'tool_use', 'id': 'x', 'name': 'help_nearby',
                                                 'input': {'lat': 32.24, 'lon': 77.19}}]},
        {'stop_reason': 'end_turn', 'content': [{'type': 'text', 'text': 'The nearest hospital is close by.'}]},
    ])
    monkeypatch.setattr(ai, 'claude', script)
    r = client.post('/api/ai/ask', json={'question': 'Where is the nearest hospital?', 'plan': plan}).json()
    assert r['answer'] == 'The nearest hospital is close by.' and r['used'] == ['help_nearby']
    tool_result = script.calls[1]['messages'][-1]['content'][0]
    assert tool_result['type'] == 'tool_result' and 'hospital' in tool_result['content']


def test_old_user_table_is_migrated(tmp_path, monkeypatch):
    from sqlalchemy import create_engine
    from aagah_api import db
    path = tmp_path / 'old.sqlite'
    con = sqlite3.connect(path)
    con.execute('CREATE TABLE users (id INTEGER PRIMARY KEY, email VARCHAR(320) NOT NULL UNIQUE, name VARCHAR(200), '
                'google_sub VARCHAR(64) UNIQUE, language VARCHAR(8), created DATETIME)')
    con.execute('CREATE INDEX ix_users_email ON users (email)')
    con.execute("INSERT INTO users (email, language) VALUES ('old@example.com', 'en')")
    con.commit(); con.close()
    monkeypatch.setattr(db, 'engine', create_engine(f'sqlite:///{path}'))
    db._migrate()
    con = sqlite3.connect(path)
    cols = {r[1]: r for r in con.execute('PRAGMA table_info(users)')}
    assert 'phone' in cols and cols['email'][3] == 0          # email no longer required
    assert con.execute('SELECT email FROM users').fetchone()[0] == 'old@example.com'


def test_assetlinks_for_the_play_store_app(client, monkeypatch):
    assert client.get('/.well-known/assetlinks.json').json() == []
    monkeypatch.setattr(settings, 'android_cert_sha256', '6bb76358c9389e1bbaebae427ff989af22b91bf26a2f181204391939d975a8a2')
    link = client.get('/.well-known/assetlinks.json').json()[0]
    assert link['target']['package_name'] == 'in.aagah.app'
    assert link['target']['sha256_cert_fingerprints'][0].startswith('6B:B7:63')
