import os, pathlib
OUT = pathlib.Path(os.environ.get("QA_OUT", "qa-out")); OUT.mkdir(exist_ok=True)
BASE = os.environ.get("QA_BASE", "http://localhost:8000")
import time
from playwright.sync_api import sync_playwright
B=BASE
with sync_playwright() as p:
    b=p.chromium.launch(); ctx=b.new_context(service_workers='block', viewport={'width':390,'height':844})
    ctx.add_init_script("localStorage.setItem('aagah.lang', JSON.stringify('hi'))")
    pg=ctx.new_page(); errs=[]; pg.on('pageerror', lambda e: errs.append(str(e)))
    link=pg.request.post(B+'/api/auth/email', data={'email':f'hi{time.time_ns()}@example.com','next':'/'}).json()['dev_link']
    pg.goto(link); pg.wait_for_timeout(1500); pg.click('button:has-text("हिंदी")'); pg.wait_for_timeout(800)
    for path, expect in (('/alerts','आधिकारिक चेतावनियाँ'),('/alerts?tab=history','पिछली चेतावनियाँ'),('/status','डेटा स्रोतों की स्थिति'),('/sos','संदेश कॉपी करें'),('/account','आगाह ने कौन से संदेश')):
        pg.goto(B+path, wait_until='load'); pg.wait_for_timeout(2500)
        print(path, 'hindi shown:', pg.locator(f'text={expect}').count()>0)
    pg.screenshot(path=str(OUT / f'hi_account.png'))
    print('errors', errs)
