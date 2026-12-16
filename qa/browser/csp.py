import os, pathlib
OUT = pathlib.Path(os.environ.get("QA_OUT", "qa-out")); OUT.mkdir(exist_ok=True)
BASE = os.environ.get("QA_BASE", "http://localhost:8000")
import time
from playwright.sync_api import sync_playwright
B=BASE
with sync_playwright() as p:
    b=p.chromium.launch(args=['--use-gl=swiftshader','--enable-unsafe-swiftshader'])
    ctx=b.new_context(viewport={'width':1280,'height':900}, permissions=['geolocation'], geolocation={'latitude':28.61,'longitude':77.2})
    pg=ctx.new_page(); bad=[]; errs=[]
    pg.on('console', lambda m: bad.append(m.text) if ('Content Security Policy' in m.text or 'Refused' in m.text) else None)
    pg.on('pageerror', lambda e: errs.append(str(e)))
    link=pg.request.post(B+'/api/auth/email', data={'email':f'csp{time.time_ns()}@example.com','next':'/'}).json()['dev_link']; pg.goto(link)
    for path in ['/', '/?debug3d', '/explore', '/p/Q9141', '/d/175131', '/plan', '/journey', '/alerts', '/alerts?tab=history', '/status', '/sos', '/trips', '/account', '/about', '/admin']:
        pg.goto(B+path, wait_until='load'); pg.wait_for_timeout(3500)
        print(path, 'csp problems:', len(bad), bad[-1][:160] if bad else '')
    # theme script works under CSP
    pg.evaluate("localStorage.setItem('aagah.theme', JSON.stringify('dark'))"); pg.goto(B+'/about'); pg.wait_for_timeout(500)
    print('theme before paint:', pg.evaluate("document.documentElement.dataset.theme"))
    print('maps drawn:', pg.goto(B+'/p/Q9141') and pg.wait_for_timeout(4000) or pg.locator('.maplibregl-canvas').count())
    print('page errors', errs[:3])
