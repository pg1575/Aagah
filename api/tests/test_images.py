"""Place photos: only free licences, always with a credit, and a missing photo is simply absent."""
import asyncio
import copy
import json
from pathlib import Path

from aagah_api import images

FIX = Path(__file__).resolve().parent / 'fixtures'
PAGE = next(iter(json.loads((FIX / 'commons_taj.json').read_text())['query']['pages'].values()))


def test_free_licence_is_kept_with_credit():
    m = images.parse(PAGE)
    assert m['licence'] == 'CC BY-SA 3.0' and m['page'].startswith('https://commons.wikimedia.org/wiki/File:')
    assert m['credit'].startswith('Photo: ') and 'Wikimedia Commons' in m['credit'] and '<' not in m['artist']
    assert m['url'].startswith('https://') and '?' not in m['url']


def test_non_free_or_restricted_files_are_dropped():
    p = copy.deepcopy(PAGE)
    p['imageinfo'][0]['extmetadata']['NonFree'] = {'value': 'true'}
    assert images.parse(p) is None
    p = copy.deepcopy(PAGE)
    p['imageinfo'][0]['extmetadata']['License'] = {'value': 'fair use'}
    p['imageinfo'][0]['extmetadata']['LicenseShortName'] = {'value': 'Fair use'}
    assert images.parse(p) is None
    p = copy.deepcopy(PAGE)
    p['imageinfo'][0]['extmetadata']['Restrictions'] = {'value': 'personality'}
    assert images.parse(p) is None
    assert images.parse({'title': 'File:x.jpg', 'missing': ''}) is None


def test_images_endpoint_maps_places_and_caches(client, monkeypatch):
    calls = []

    async def fake_fetch(files):
        calls.append(files)
        return {f: images.parse(PAGE) for f in files}
    monkeypatch.setattr(images, '_fetch', fake_fetch)
    r = client.get('/api/images?ids=Q9141,Q0,notanid').json()['images']
    assert r['Q9141']['licence'] == 'CC BY-SA 3.0' and r['Q0'] is None and 'notanid' not in r
    client.get('/api/images?ids=Q9141')
    assert len(calls) == 1                      # second time from the database cache
