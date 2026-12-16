import os, pathlib
OUT = pathlib.Path(os.environ.get("QA_OUT", "qa-out")); OUT.mkdir(exist_ok=True)
BASE = os.environ.get("QA_BASE", "http://localhost:8000")
import json, base64
from playwright.sync_api import sync_playwright
B=BASE
# a tiny real PNG so the browser has something to draw
PNG=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==')
def fake(route):
    ids=route.request.url.split('ids=')[1].split('&')[0].split(',')
    img={'file':'X.jpg','thumb_url':'https://upload.wikimedia.org/test.png','width':960,'height':640,'artist':'Test Author','licence':'CC BY-SA 4.0','licence_url':'https://creativecommons.org/licenses/by-sa/4.0','page_url':'https://commons.wikimedia.org/wiki/File:X.jpg','credit_line':'Photo: Test Author, CC BY-SA 4.0, via Wikimedia Commons'}
    route.fulfill(json={'images':{i:img for i in ids}})
with sync_playwright() as p:
    b=p.chromium.launch()
    for mode in ('real','mocked'):
        pg=b.new_page(viewport={'width':1280,'height':900}); errs=[]; pg.on('pageerror', lambda e: errs.append(str(e)))
        if mode=='mocked':
            pg.route('**/api/images?*', fake); pg.route('https://upload.wikimedia.org/**', lambda r: r.fulfill(body=PNG, content_type='image/png'))
        pg.goto(B+'/p/Q9141', wait_until='load'); pg.wait_for_selector('h1'); pg.wait_for_timeout(3000)
        print(mode, 'place photo shown:', pg.locator('.place-photo img').count(), 'credit:', pg.locator('.place-photo figcaption').all_inner_texts()[:1],
              'card thumbs:', pg.locator('.place-thumb').count(), 'card credits:', pg.locator('.place .photo-credit').count(), 'errors', errs)
        if mode=='mocked': pg.screenshot(path=str(OUT / f'photo.png'))
    b.close()
