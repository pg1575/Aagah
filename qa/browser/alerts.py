import os, pathlib
OUT = pathlib.Path(os.environ.get("QA_OUT", "qa-out")); OUT.mkdir(exist_ok=True)
BASE = os.environ.get("QA_BASE", "http://localhost:8000")
import json, urllib.request
from playwright.sync_api import sync_playwright
B=BASE
upd = json.load(urllib.request.urlopen(B+'/api/alerts/history?status=updated'))['items']
res = []
def check(name, cond): res.append((name, bool(cond))); print(('PASS' if cond else 'FAIL'), name)
with sync_playwright() as p:
    b = p.chromium.launch(args=['--use-gl=swiftshader','--enable-unsafe-swiftshader'])
    for theme in ('light','dark'):
        for vp,label in (({'width':1280,'height':900},'desk'),({'width':390,'height':844},'phone')):
            ctx = b.new_context(viewport=vp, service_workers='block')
            ctx.add_init_script(f"localStorage.setItem('aagah.theme', JSON.stringify('{theme}'))")
            pg = ctx.new_page(); errs=[]; pg.on('pageerror', lambda e: errs.append(str(e)))
            bad=[]; pg.on('response', lambda r: bad.append(r.url) if r.status>=500 else None)
            pg.goto(B+'/alerts', wait_until='load'); pg.wait_for_selector('.warnings, .alert-box.ok', timeout=20000)
            n_now = pg.locator('.warnings > li').count()
            check(f'{theme}/{label} in-force list shows warnings ({n_now})', n_now > 0)
            check(f'{theme}/{label} every in-force card says In force', pg.locator('.warnings > li .st-active').count() in (0, n_now))
            pg.locator('.chip.sev-Severe').click(); pg.wait_for_timeout(300)
            sev = pg.locator('.warnings > li .meta b').all_inner_texts()
            check(f'{theme}/{label} severity filter keeps only Severe', sev and set(sev) == {'Severe'})
            check(f'{theme}/{label} filter is in the URL', 'severity=Severe' in pg.url)
            pg.locator('.chip.sev-Severe').click(); pg.fill('input[type=search]', 'zzzz-nowhere'); pg.wait_for_timeout(700)
            check(f'{theme}/{label} no-match message', pg.locator('text=No warnings match these filters.').count() == 1)
            pg.click('text=Clear filters'); pg.wait_for_timeout(400); pg.wait_for_selector('.warnings', timeout=15000)
            check(f'{theme}/{label} clear filters restores list ({pg.locator(".warnings > li").count()}, url {pg.url})', pg.locator('.warnings > li').count() == n_now and pg.locator('input[type=search]').input_value() == '')
            pg.click('.seg button:has-text("History")'); pg.wait_for_timeout(400); pg.wait_for_selector('.warnings', timeout=15000)
            nh = pg.locator('.warnings > li').count()
            print('   history url', pg.url, 'count text', pg.locator('p[aria-live]').inner_text())
            check(f'{theme}/{label} history lists more than in force ({nh} > {n_now})', nh > n_now)
            pg.select_option('.alert-filters select >> nth=1', 'updated'); pg.wait_for_timeout(400); pg.wait_for_selector('.warnings, .alert-box', timeout=15000); pg.wait_for_timeout(300)
            st = pg.locator('.warnings > li .status-chip').all_inner_texts()
            check(f'{theme}/{label} status filter: updated only', st and all('Replaced' in s for s in st))
            pg.screenshot(path=str(OUT / f'al_{theme}_{label}.png'), full_page=False)
            if upd:
                pg.goto(B+'/alerts/'+upd[0]['id'], wait_until='load'); pg.wait_for_selector('.alert-detail', timeout=15000)
                check(f'{theme}/{label} detail shows replaced notice + newer link', pg.locator('text=See the newer message').count()==1)
                check(f'{theme}/{label} detail shows chain', pg.locator('.chain li').count() >= 1)
                pg.click('text=See the newer message'); pg.wait_for_timeout(1500)
                check(f'{theme}/{label} newer link opens another warning', upd[0]['id'] not in pg.url and '/alerts/' in pg.url)
                pg.screenshot(path=str(OUT / f'ald_{theme}_{label}.png'), full_page=True)
            pg.goto(B+'/alerts/000', wait_until='load'); pg.wait_for_timeout(1500)
            check(f'{theme}/{label} unknown warning shows an error, not a crash', pg.locator('text=We have no record of that warning').count()>=1)
            pg.goto(B+'/status', wait_until='load'); pg.wait_for_selector('.sources li', timeout=10000)
            check(f'{theme}/{label} status page lists sources', pg.locator('.sources li').count() >= 3)
            pg.screenshot(path=str(OUT / f'src_{theme}_{label}.png'))
            check(f'{theme}/{label} no page errors {errs[:2]}', not errs)
            check(f'{theme}/{label} no server errors {bad[:2]}', not bad)
            ctx.close()
    b.close()
print(sum(ok for _,ok in res), '/', len(res))
