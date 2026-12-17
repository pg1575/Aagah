"""Place photos: only free licences, full credit, failed lookups not cached as refusals."""
import asyncio
import json

import httpx
import pytest

from aagah_api import db, images, live
from conftest import FIX

RESP = json.loads((FIX / 'commons_imageinfo.json').read_text())


@pytest.fixture(autouse=True)
def _db():
    db.init_db()      # the app does this at start-up; these tests may run without the app


def test_licence_rules():
    for ok in ('CC BY-SA 4.0', 'CC BY 2.0', 'CC0', 'Public domain', 'CC BY-SA 3.0 de', 'CC BY 4.0', 'PD-old'):
        assert images.is_free(ok), ok
    for bad in ('CC BY-NC 2.0', 'CC BY-NC-SA 4.0', 'CC BY-ND 3.0', 'All rights reserved', '', 'Fair use', 'GFDL'):
        assert not images.is_free(bad), bad


def _mock(monkeypatch, handler):
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(images, 'http', lambda: client)


def test_lookup_judges_each_file(monkeypatch):
    calls = []

    def handler(req):
        calls.append(req)
        return httpx.Response(200, json=RESP)
    _mock(monkeypatch, handler)
    files = ['Free photo.jpg', 'Nc photo.jpg', 'Restricted.jpg', 'Old map.png', 'Gone.jpg', 'Free photo.jpg']
    got = asyncio.run(images.lookup(files))
    assert len(calls) == 1 and calls[0].url.params['titles'].count('File:') == 5      # one batched request, no duplicates
    assert got['Free photo.jpg']['ok'] and got['Free photo.jpg']['artist'] == 'Asha & Ravi'
    assert got['Free photo.jpg']['licence'] == 'CC BY-SA 4.0'
    assert not got['Nc photo.jpg']['ok'] and 'not on the allowed list' in got['Nc photo.jpg']['reason']
    assert not got['Restricted.jpg']['ok'] and 'restrictions' in got['Restricted.jpg']['reason']
    assert got['Old map.png']['ok']
    assert not got['Gone.jpg']['ok']


def test_only_verified_photos_are_returned_and_failures_retry(monkeypatch):
    state = {'fail': True}

    def handler(req):
        return httpx.Response(429, text='too many') if state['fail'] else httpx.Response(200, json=RESP)
    _mock(monkeypatch, handler)
    out = asyncio.run(images.images_for(['Free photo.jpg', 'Nc photo.jpg']))
    assert out == {'Free photo.jpg': None, 'Nc photo.jpg': None}
    with db.session() as s:
        assert s.get(images.ImageMeta, 'Free photo.jpg') is None, 'a failed lookup is not stored as a refusal'
    state['fail'] = False
    out = asyncio.run(images.images_for(['Free photo.jpg', 'Nc photo.jpg']))
    assert out['Nc photo.jpg'] is None
    p = out['Free photo.jpg']
    assert p['thumb_url'].startswith('https://upload.wikimedia.org/') and p['page_url'].startswith('https://commons.wikimedia.org/')
    assert p['credit_line'] == 'Photo: Asha & Ravi, CC BY-SA 4.0, via Wikimedia Commons'
    # cached: no further requests
    state['fail'] = True
    assert asyncio.run(images.images_for(['Free photo.jpg']))['Free photo.jpg'] is not None


def test_api_and_manifest(client, monkeypatch):
    from aagah_api import geo
    real = geo.place
    monkeypatch.setattr(geo, 'place', lambda q: {'id': q, 'image': 'Free photo.jpg'} if q == 'Q1' else
                        ({'id': q, 'image': 'Nc photo.jpg'} if q == 'Q2' else real(q)))
    _mock(monkeypatch, lambda req: httpx.Response(200, json=RESP))
    r = client.get('/api/images', params={'ids': 'Q1,Q2,bad,Q999999999999'}).json()
    assert r['images']['Q1']['licence'] == 'CC BY-SA 4.0' and r['images']['Q2'] is None
    m = client.get('/api/images/manifest').json()
    assert any(x['file'] == 'Free photo.jpg' for x in m['shown'])
    assert any(x['file'] == 'Nc photo.jpg' for x in m['refused'])
    assert 'CC BY-SA' in m['rule']


def test_artist_cleaning():
    assert images.clean_artist('Taj_Mahal,_Agra,_India_edit2.jpg : Yann ; edited by King of Hearts derivative work: Jbarta ( talk )') \
        == 'Yann; edited by King of Hearts derivative work: Jbarta'
    assert images.clean_artist('No machine-readable author provided. Soman assumed (based on copyright claims).') == 'Soman'
    assert images.clean_artist('<a href="x">Asha</a>') == 'Asha'
    assert images.clean_artist('') == 'Unknown author'
