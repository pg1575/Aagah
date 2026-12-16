import os, pathlib
OUT = pathlib.Path(os.environ.get("QA_OUT", "qa-out")); OUT.mkdir(exist_ok=True)
BASE = os.environ.get("QA_BASE", "http://localhost:8000")
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(args=['--use-gl=swiftshader','--enable-unsafe-swiftshader'])
    pg = b.new_page(viewport={'width':1280,'height':800})
    errs=[]; pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(f'{BASE}/?debug3d', wait_until='load'); pg.wait_for_timeout(6000)
    print('diag:', pg.locator('.diag3d').inner_text()[:200].replace('\n',' | '))
    pg.mouse.move(640,420); pg.wait_for_timeout(500); pg.mouse.move(700,450); pg.wait_for_timeout(800)
    pg.screenshot(path=str(OUT / f'h3d.png'))
    pg.click('.map-mode'); pg.wait_for_timeout(1500)
    print('flat canvas:', pg.locator('canvas.flat').count(), 'button:', pg.locator('.map-mode').inner_text())
    pg.screenshot(path=str(OUT / f'hflat.png'))
    pg.reload(wait_until='load'); pg.wait_for_timeout(2500)
    print('remembered:', pg.locator('canvas.flat').count())
    pg.click('.map-mode'); pg.wait_for_timeout(4000); print('back to 3d:', pg.locator('canvas.scene').count())
    print('errors', errs)
