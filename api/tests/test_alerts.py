"""Alert centre: lifecycle (active, updated, cancelled, expired, exercise), filters, revision chain, source health."""
import asyncio
import datetime as dt
import re

import httpx
import pytest

from aagah_api import alertlog, db, live, sources
from conftest import FIX

BASE = (FIX / 'cap_avalanche.xml').read_text()
LATER = (dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))) + dt.timedelta(days=1)).isoformat(timespec='seconds')
EARLIER = (dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))) - dt.timedelta(hours=2)).isoformat(timespec='seconds')


def cap(feed_id, cap_id, *, msg='Alert', refs='', status='Actual', severity='Severe', expires=LATER,
        event='Heavy Rain', area='Kullu district of Himachal Pradesh'):
    x = BASE
    x = re.sub(r'<cap:identifier>.*?</cap:identifier>', f'<cap:identifier>{cap_id}</cap:identifier>', x)
    x = re.sub(r'<cap:msgType>.*?</cap:msgType>', f'<cap:msgType>{msg}</cap:msgType>', x)
    x = re.sub(r'<cap:status>.*?</cap:status>', f'<cap:status>{status}</cap:status>', x)
    x = re.sub(r'<cap:references>.*?</cap:references>', f'<cap:references>{refs}</cap:references>', x)
    x = re.sub(r'<cap:severity>.*?</cap:severity>', f'<cap:severity>{severity}</cap:severity>', x)
    x = re.sub(r'<cap:expires>.*?</cap:expires>', f'<cap:expires>{expires}</cap:expires>', x)
    x = re.sub(r'<cap:event>.*?</cap:event>', f'<cap:event>{event}</cap:event>', x)
    x = re.sub(r'<cap:areaDesc>.*?</cap:areaDesc>', f'<cap:areaDesc>{area}</cap:areaDesc>', x)
    a = live.parse_cap(x, feed_id)
    a.polygons = [[(31.9, 77.0), (31.9, 77.4), (32.3, 77.4), (32.3, 77.0)]]
    return a


@pytest.fixture
def uid():
    return str(dt.datetime.now().timestamp()).replace('.', '')[-9:]


def test_references_are_parsed():
    a = live.parse_cap(BASE, '1796292301714011')
    assert a.cap_id == 'IN-1796292301714011_11' and a.msg_type == 'Update'
    assert a.references == ['IN-1796292301714011_102']
    assert live.parse_references('s,ID1,t s2,ID2,t2') == ['ID1', 'ID2']
    assert live.parse_references('') == []


def test_lifecycle_update_cancel_expire_exercise(uid):
    first = cap(f'{uid}1', f'IN-{uid}_1')
    expired = cap(f'{uid}2', f'IN-{uid}_2', expires=EARLIER)
    drill = cap(f'{uid}3', f'IN-{uid}_3', status='Exercise')
    to_cancel = cap(f'{uid}4', f'IN-{uid}_4', severity='Moderate')
    alertlog.record([first, expired, drill, to_cancel])
    st = {i: alertlog.get(f'{uid}{i}')['status'] for i in '1234'}
    assert st == {'1': 'active', '2': 'expired', '3': 'exercise', '4': 'active'}

    # the authorities update #1 (with a lower severity) and cancel #4
    update = cap(f'{uid}5', f'IN-{uid}_5', msg='Update', refs=f'IMD,IN-{uid}_1,{EARLIER}', severity='Moderate')
    cancel = cap(f'{uid}6', f'IN-{uid}_6', msg='Cancel', refs=f'IMD,IN-{uid}_4,{EARLIER}')
    alertlog.record([update, cancel])
    one, four = alertlog.get(f'{uid}1'), alertlog.get(f'{uid}4')
    assert one['status'] == 'updated' and one['replaced_by'] == f'{uid}5'
    assert one['severity'] == 'Severe', 'the original official severity is kept as issued'
    assert four['status'] == 'cancelled'
    assert alertlog.get(f'{uid}6')['status'] == 'cancelled'      # a Cancel message is never an active warning
    # revision chain both ways
    assert [c['id'] for c in one['chain']] == [f'{uid}5']
    assert [c['id'] for c in alertlog.get(f'{uid}5')['chain']] == [f'{uid}1']

    # recording the same messages again changes nothing
    alertlog.record([first, update, cancel])
    assert alertlog.get(f'{uid}1')['status'] == 'updated'


def test_live_list_hides_replaced_cancelled_and_test_messages(uid):
    live.STORE.alerts.clear()
    msgs = [cap(f'{uid}1', f'IN-{uid}_1'),
            cap(f'{uid}2', f'IN-{uid}_2', msg='Update', refs=f'IMD,IN-{uid}_1,x'),
            cap(f'{uid}3', f'IN-{uid}_3'),
            cap(f'{uid}4', f'IN-{uid}_4', msg='Cancel', refs=f'IMD,IN-{uid}_3,x'),
            cap(f'{uid}5', f'IN-{uid}_5', status='Test')]
    for m in msgs:
        live.STORE.alerts[m.id] = m
    assert [a.id for a in live.STORE.active()] == [f'{uid}2']


def test_history_filters_and_counts(client, uid):
    alertlog.record([cap(f'{uid}1', f'IN-{uid}_1', severity='Extreme', event='Cloudburst', area='Chamoli, Uttarakhand'),
                     cap(f'{uid}2', f'IN-{uid}_2', severity='Minor', event='Fog', area='Sonipat, Haryana'),
                     cap(f'{uid}3', f'IN-{uid}_3', severity='Severe', event='Fog', area='Panipat, Haryana', expires=EARLIER),
                     cap(f'{uid}4', f'IN-{uid}_4', status='Exercise', event='Fog', area='Karnal, Haryana')])
    r = client.get('/api/alerts/history', params={'q': 'Haryana'}).json()
    ids = [i['id'] for i in r['items']]
    assert f'{uid}2' in ids and f'{uid}3' in ids and f'{uid}1' not in ids
    assert f'{uid}4' not in ids, 'drills are left out unless asked for'
    assert ids.index(f'{uid}2') < ids.index(f'{uid}3'), 'warnings in force come first'
    assert r['facets']['status'].get('exercise') == 1
    r = client.get('/api/alerts/history', params={'q': 'Haryana', 'status': 'active'}).json()
    assert {i['id'] for i in r['items']} == {f'{uid}2'}
    r = client.get('/api/alerts/history', params=[('severity', 'Extreme'), ('severity', 'Severe')]).json()
    assert {i['severity'] for i in r['items']} <= {'Extreme', 'Severe'} and any(i['id'] == f'{uid}1' for i in r['items'])
    r = client.get('/api/alerts/history', params={'event': 'Cloudburst'}).json()
    assert all(i['event'] == 'Cloudburst' for i in r['items']) and r['items'][0]['level'] == 'high'
    r = client.get('/api/alerts/history', params={'lat': 32.1, 'lon': 77.2, 'q': 'Haryana'}).json()
    assert r['total'] >= 1                                   # all test polygons cover Kullu
    r = client.get('/api/alerts/history', params={'lat': 20.0, 'lon': 80.0, 'q': 'Haryana'}).json()
    assert r['total'] == 0
    assert client.get('/api/alerts/history', params={'status': 'nonsense'}).status_code == 422
    assert client.get('/api/alerts/history', params={'days': 0}).status_code == 422


def test_detail_endpoint(client, uid):
    a = cap(f'{uid}1', f'IN-{uid}_1')
    alertlog.record([a])
    live.STORE.alerts[a.id] = a
    r = client.get(f'/api/alerts/{uid}1').json()
    assert r['status'] == 'active' and r['severity'] == 'Severe' and r['level'] == 'high'
    assert r['polygons'] and r['source_url'].endswith(f'{uid}1')
    assert client.get('/api/alerts/999999999999').status_code == 404


def test_source_health_is_recorded():
    src = sources.REGISTRY['open_meteo']
    before_ok, before_bad = src.ok, src.failed

    def handler(request):
        if 'boom' in request.url.path:
            raise httpx.ConnectTimeout('timed out', request=request)
        return httpx.Response(500 if 'bad' in request.url.path else 200, json={})

    async def go():
        async with httpx.AsyncClient(transport=sources.RecordingTransport(httpx.MockTransport(handler))) as c:
            await c.get('https://api.open-meteo.com/v1/ok')
            await c.get('https://api.open-meteo.com/v1/bad')
            with pytest.raises(httpx.ConnectTimeout):
                await c.get('https://api.open-meteo.com/v1/boom')
            await c.get('https://example.com/not-a-source')
    asyncio.run(go())
    assert src.ok == before_ok + 1 and src.failed == before_bad + 2
    assert src.last_error.startswith('ConnectTimeout') and src.status() in ('degraded', 'down')


def test_sources_endpoint(client):
    r = client.get('/api/sources').json()
    keys = {s['key'] for s in r['sources']}
    assert {'sachet', 'open_meteo', 'osrm'} <= keys
    s = next(s for s in r['sources'] if s['key'] == 'sachet')
    assert s['official'] and s['status'] in ('ok', 'degraded', 'down', 'not_checked') and s['licence']
