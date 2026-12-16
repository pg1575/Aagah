"""Facilities: details from OpenStreetMap, phone and hours only from Google at the moment of asking, never guessed."""
from aagah_api import facilities
from aagah_api.config import settings


def test_facilities_near_manali_have_details(client):
    r = client.get('/api/facilities?lat=32.2432&lon=77.1892&kinds=hospital,police&limit=10').json()
    assert r['facilities'] and r['verified'] is False and 'OpenStreetMap' in r['source']
    f = r['facilities'][0]
    assert f['kind'] in ('hospital', 'police') and f['distance_km'] < 40 and f['source'] == 'OpenStreetMap'
    assert f['osm_url'].startswith('https://www.openstreetmap.org/')
    assert sorted(x['distance_km'] for x in r['facilities']) == [x['distance_km'] for x in r['facilities']]


def test_help_mix_uses_facilities_with_addresses(client):
    h = client.get('/api/help-near?lat=28.6139&lon=77.2090&mix=1').json()['help']
    assert {x['kind'] for x in h} >= {'hospital', 'police'}
    assert any(x.get('address') for x in h)                 # Delhi has addresses in OpenStreetMap


def test_live_lookup_without_a_key_offers_the_map_link(client, monkeypatch):
    monkeypatch.setattr(settings, 'google_maps_api_key', '')
    r = client.get('/api/facility/live?name=Lady%20Willingdon%20Hospital&lat=32.25&lon=77.18').json()
    assert r['available'] is False and r['maps_url'].startswith('https://www.google.com/maps/')
    assert 'phone' not in r


def test_google_match_needs_same_place_and_similar_name():
    near_same = {'displayName': {'text': 'Lady Willingdon Hospital'}, 'location': {'latitude': 32.2501, 'longitude': 77.1801}}
    far_same = {'displayName': {'text': 'Lady Willingdon Hospital'}, 'location': {'latitude': 32.30, 'longitude': 77.18}}
    near_other = {'displayName': {'text': 'Mall Road Chemist'}, 'location': {'latitude': 32.2500, 'longitude': 77.1800}}
    assert facilities.pick([far_same, near_other, near_same], 'Lady Willingdon Hospital', 32.25, 77.18) is near_same
    assert facilities.pick([far_same, near_other], 'Lady Willingdon Hospital', 32.25, 77.18) is None


def test_live_lookup_with_a_key_returns_google_details(client, monkeypatch):
    import httpx
    monkeypatch.setattr(settings, 'google_maps_api_key', 'test-key')
    body = {'places': [{'displayName': {'text': 'Lady Willingdon Hospital'}, 'nationalPhoneNumber': '01902 252 379',
                        'internationalPhoneNumber': '+91 1902 252 379', 'location': {'latitude': 32.2501, 'longitude': 77.1801},
                        'businessStatus': 'OPERATIONAL', 'currentOpeningHours': {'openNow': True},
                        'googleMapsUri': 'https://maps.google.com/?cid=1'}]}   # test fixture, not real Google data
    sent = {}

    class Fake:
        async def post(self, url, json, headers, timeout):
            sent.update(url=url, headers=headers, json=json)
            return httpx.Response(200, json=body, request=httpx.Request('POST', url))
    monkeypatch.setattr(facilities.live, 'http', lambda: Fake())
    r = client.get('/api/facility/live?name=Lady%20Willingdon%20Hospital&lat=32.25&lon=77.18').json()
    assert r['found'] and r['phone'] == '01902 252 379' and r['source'] == 'Google Maps' and r['open_now'] is True
    assert sent['headers']['X-Goog-Api-Key'] == 'test-key' and 'places:searchText' in sent['url']
