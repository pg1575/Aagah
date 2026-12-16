import os, pathlib
OUT = pathlib.Path(os.environ.get("QA_OUT", "qa-out")); OUT.mkdir(exist_ok=True)
BASE = os.environ.get("QA_BASE", "http://localhost:8000")
import time, datetime as dt
from playwright.sync_api import sync_playwright
B=BASE; res=[]
def check(n,c): res.append((n,bool(c))); print('PASS' if c else 'FAIL', n)
def login(ctx, email):
    pg=ctx.new_page(); pg.errs=[]; pg.on('pageerror', lambda e: pg.errs.append(str(e)))
    link=pg.request.post(B+'/api/auth/email', data={'email':email,'next':'/'}).json()['dev_link']; pg.goto(link); return pg
with sync_playwright() as p:
    b=p.chromium.launch()
    for theme,vp,label in (('dark',{'width':1280,'height':900},'desk'),('light',{'width':390,'height':844},'phone')):
        tctx=b.new_context(viewport=vp, service_workers='block', permissions=['geolocation'], geolocation={'latitude':32.3712,'longitude':77.2468})
        tctx.add_init_script(f"localStorage.setItem('aagah.theme', JSON.stringify('{theme}'))")
        trav=login(tctx, f'trav{time.time_ns()}@example.com')
        trav.goto(B+'/d/175131', wait_until='load'); trav.wait_for_selector('text=Traveller reports', timeout=20000)
        before=trav.locator('.report').count(); check(f'{theme}/{label} place page shows reports section', trav.locator('h2:has-text("Traveller reports")').count()==1)
        trav.click('text=Report a problem you can see'); trav.wait_for_selector('select')
        trav.locator('.panel select').last.select_option('landslide')
        tag=f'Rocks {time.time_ns()%100000}'; trav.fill('.panel textarea', tag+' on the road near Kothi, ring 9876543210')
        trav.click('text=Where I am now'); trav.click('text=Send report'); trav.wait_for_selector('text=A moderator will check it')
        check(f'{theme}/{label} report sent and pending', True)
        check(f'{theme}/{label} not shown before approval', trav.locator('.report').count()==before)
        check(f'{theme}/{label} traveller has no admin link', trav.locator('nav a[href="/admin"]').count()==0)
        trav.goto(B+'/admin'); trav.wait_for_timeout(1500)
        check(f'{theme}/{label} admin page refuses traveller', trav.locator('text=does not have admin').count()==1)
        actx=b.new_context(viewport=vp, service_workers='block'); actx.add_init_script(f"localStorage.setItem('aagah.theme', JSON.stringify('{theme}'))")
        adm=login(actx, 'qa-admin@example.com' if label=='desk' else 'qa-admin2@example.com')
        adm.goto(B+'/admin', wait_until='load'); adm.wait_for_selector('.stats', timeout=15000)
        check(f'{theme}/{label} admin overview loads', adm.locator('.stat').count()>=8)
        adm.screenshot(path=str(OUT / f'admin_{theme}_{label}.png'), full_page=True)
        adm.click('.seg button:has-text("Traveller reports")'); adm.wait_for_selector('.report')
        card=adm.locator('.report', has_text=tag).first
        check(f'{theme}/{label} number scrubbed in queue', '[number removed]' in card.inner_text())
        card.locator('button:has-text("Reject")').click(); adm.wait_for_timeout(600)
        check(f'{theme}/{label} reject without reason refused', adm.locator('text=Give a short reason').count()>=1)
        card.locator('button:has-text("Approve")').click(); adm.wait_for_timeout(1000)
        check(f'{theme}/{label} approved leaves pending queue', adm.locator('.report', has_text=tag).count()==0)
        trav.goto(B+'/d/175131', wait_until='load'); trav.wait_for_selector('.report', timeout=15000)
        check(f'{theme}/{label} approved report visible with not-official label', trav.locator('text=not official warnings').count()>=1 and trav.locator('.report', has_text='Landslide').count()>=1)
        trav.goto(B+'/account', wait_until='load'); trav.wait_for_selector('text=My reports')
        check(f'{theme}/{label} reporter sees status', trav.locator('text=Shown to travellers').count()>=1)
        for tab in ('Messages','Users and roles','Audit log'):
            adm.click(f'.seg button:has-text("{tab}")'); adm.wait_for_timeout(900)
        check(f'{theme}/{label} audit shows approval', adm.locator('td:has-text("report approve")').count()>=1)
        adm.screenshot(path=str(OUT / f'audit_{theme}_{label}.png'))
        check(f'{theme}/{label} no page errors {trav.errs[:1]} {adm.errs[:1]}', not trav.errs and not adm.errs)
        tctx.close(); actx.close()
    b.close()
print(sum(o for _,o in res),'/',len(res))
