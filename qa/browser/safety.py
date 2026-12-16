import os, pathlib
OUT = pathlib.Path(os.environ.get("QA_OUT", "qa-out")); OUT.mkdir(exist_ok=True)
BASE = os.environ.get("QA_BASE", "http://localhost:8000")
import json, sqlite3, time, datetime as dt, asyncio, sys, os
from playwright.sync_api import sync_playwright
B=BASE
DB=os.environ.get('QA_DB', str(pathlib.Path(__file__).resolve().parents[2] / 'api' / 'aagah_user.sqlite'))
res=[]
def check(n,c): res.append((n,bool(c))); print('PASS' if c else 'FAIL', n)
def sql(q, *a):
    con=sqlite3.connect(DB); r=con.execute(q,a).fetchall(); con.commit(); con.close(); return r
with sync_playwright() as p:
    b=p.chromium.launch()
    for theme,vp,label in (('light',{'width':1280,'height':900},'desk'),('dark',{'width':390,'height':844},'phone')):
        ctx=b.new_context(viewport=vp, service_workers='block', permissions=['geolocation','clipboard-read','clipboard-write'],
                          geolocation={'latitude':32.2432,'longitude':77.1892,'accuracy':25})
        ctx.add_init_script(f"localStorage.setItem('aagah.theme', JSON.stringify('{theme}'))")
        pg=ctx.new_page(); errs=[]; pg.on('pageerror', lambda e: errs.append(str(e)))
        email=f'qa{time.time_ns()}@example.com'
        link=pg.request.post(B+'/api/auth/email', data={'email':email,'next':'/trips'}).json()['dev_link']
        pg.goto(link.replace(BASE,B))
        start=(dt.date.today()+dt.timedelta(days=4)).isoformat()
        plan=pg.request.post(B+'/api/plan', data={'destination':'175131','start':start,'days':3}).json()
        trip=pg.request.post(B+'/api/trips', data={'plan':plan}).json()
        pg.request.post(B+'/api/contacts', data={'name':'Asha','email':'asha.qa@example.com','phone':'+919876543210'})
        tid=trip['id']
        # share tab
        pg.goto(f'{B}/trips/{tid}', wait_until='load'); pg.wait_for_selector('text=Share with family')
        pg.click('text=Share with family'); pg.click('text=Create a family link'); pg.wait_for_selector('input[aria-label="Family link"]')
        url=pg.input_value('input[aria-label="Family link"]')
        check(f'{theme}/{label} link created and shows expiry', pg.locator('text=Works until').count()==1 and pg.locator('text=Not opened yet.').count()==1)
        fam=ctx.new_page(); fam.goto(url, wait_until='load'); fam.wait_for_selector('h1')
        check(f'{theme}/{label} family sees trip and link expiry', fam.locator('text=This link works until').count()==1)
        pg.reload(); pg.click('text=Share with family'); pg.wait_for_selector('text=Opened 1 times')
        check(f'{theme}/{label} traveller sees view count', True)
        pg.click('text=Copy link'); check(f'{theme}/{label} copy works', pg.locator('button:has-text("Copied")').count()==1)
        pg.click('summary'); pg.select_option('.panel select', '3'); pg.click('button:has-text("Make a new link")'); pg.wait_for_timeout(800)
        url2=pg.input_value('input[aria-label="Family link"]')
        check(f'{theme}/{label} new link replaces old', url2!=url and pg.locator('text=Not opened yet.').count()==1)
        r=fam.request.get(B+'/api/shared/'+url.rsplit('/',1)[1]); check(f'{theme}/{label} old link is dead (404)', r.status==404)
        sql('update trips set share_expires=? where id=?', (dt.datetime.now(dt.UTC).replace(tzinfo=None)-dt.timedelta(minutes=1)).isoformat(sep=' '), tid)
        fam.goto(url2, wait_until='load'); fam.wait_for_timeout(1200)
        check(f'{theme}/{label} expired link explains itself', fam.locator('text=This link has expired').count()>=1)
        pg.reload(); pg.click('text=Share with family'); pg.wait_for_timeout(500)
        check(f'{theme}/{label} traveller told link expired', pg.locator('text=has expired').count()==1 and pg.locator('text=Create a family link').count()==1)
        pg.click('text=Create a family link'); pg.wait_for_selector('input[aria-label="Family link"]')
        pg.click('summary'); pg.click('button:has-text("Turn off the link")'); pg.wait_for_selector('text=Create a family link')
        check(f'{theme}/{label} link turned off', True)
        pg.screenshot(path=str(OUT / f'share_{theme}_{label}.png'))
        # check-in
        pg.click('button:has-text("Safety")'); pg.wait_for_selector('text=Start check-in')
        check(f'{theme}/{label} check-in explains reminder first', pg.locator('text=we remind you first').count()==1)
        pg.click('text=Start check-in'); pg.wait_for_selector('text=Check-in running')
        cid=sql('select id from checkins where user_id=(select id from users where email=?) order by id desc limit 1', email)[0][0]
        sql('update checkins set due=? where id=?', (dt.datetime.now(dt.UTC).replace(tzinfo=None)-dt.timedelta(minutes=2)).isoformat(sep=' '), cid)
        os.environ.setdefault('AAGAH_DATABASE_URL', 'sqlite:///'+DB)
        out=os.popen(f"cd {pathlib.Path(__file__).resolve().parents[2] / "api"} && AAGAH_JOBS=0 python3 -c 'import asyncio; from aagah_api import safety, db; db.init_db(); print(asyncio.run(safety.check_overdue()))'").read().strip()
        check(f'{theme}/{label} step 1 emails nobody ({out})', out.endswith('0'))
        pg.reload(); pg.click('button:has-text("Safety")'); pg.wait_for_selector('text=Your check-in time has passed')
        check(f'{theme}/{label} traveller sees reminder state', True)
        fam2=ctx.new_page()
        pg.click('text=Share with family'); pg.click('text=Create a family link'); pg.wait_for_selector('input[aria-label="Family link"]')
        fam2.goto(pg.input_value('input[aria-label="Family link"]')); fam2.wait_for_selector('h1')
        check(f'{theme}/{label} family sees reminded state', fam2.locator('text=Aagah has reminded').count()==1)
        sql('update checkins set due=? where id=?', (dt.datetime.now(dt.UTC).replace(tzinfo=None)-dt.timedelta(minutes=20)).isoformat(sep=' '), cid)
        out=os.popen(f"cd {pathlib.Path(__file__).resolve().parents[2] / "api"} && AAGAH_JOBS=0 python3 -c 'import asyncio; from aagah_api import safety, db; db.init_db(); print(asyncio.run(safety.check_overdue()))'").read().strip()
        check(f'{theme}/{label} step 2 emails the contact ({out})', out.endswith('1'))
        pg.click('button:has-text("Safety")'); pg.reload(); pg.click('button:has-text("Safety")'); pg.wait_for_selector('text=no email reached your contacts')
        pg.screenshot(path=str(OUT / f'ci_{theme}_{label}.png'))
        pg.click("text=I’m safe: check in now"); pg.wait_for_selector('text=Start check-in')
        check(f'{theme}/{label} safe check-in closes it', True)
        # SOS
        pg.goto(B+'/sos', wait_until='load'); pg.wait_for_selector('text=Your location:', timeout=15000)
        check(f'{theme}/{label} SOS shows location with time', pg.locator('text=found').count()>=1)
        msg=pg.input_value('textarea'); check(f'{theme}/{label} SOS message has map link and time', 'maps.google.com' in msg and 'IST' in msg)
        pg.click('text=Copy message'); clip=pg.evaluate('navigator.clipboard.readText()')
        check(f'{theme}/{label} copy puts message on clipboard', clip==msg)
        check(f'{theme}/{label} honest dialler and SMS labels', pg.locator("text=Aagah does not place the call").count()==1 and pg.locator('text=You press send').count()==1)
        pg.click('text=Email my emergency contacts'); pg.wait_for_selector('[role=status]:has-text("mail")')
        check(f'{theme}/{label} SOS email result is honest (no SMTP here)', pg.locator('text=Email is not set up on this Aagah server').count()==1)
        pg.screenshot(path=str(OUT / f'sos_{theme}_{label}.png'), full_page=True)
        # last known location when GPS fails
        ctx.clear_permissions(); pg.reload(); pg.wait_for_timeout(2500)
        print('   loc text:', pg.locator('main p.small.muted').first.inner_text()[:200], '| stored:', pg.evaluate("localStorage.getItem('aagah.lastpos')"))
        check(f'{theme}/{label} last known location shown when GPS off', pg.locator('text=Could not get your location now').count()>=1 and 'last known location' in pg.input_value('textarea'))
        # messages page
        pg.goto(B+'/account', wait_until='load'); pg.wait_for_selector('text=Messages Aagah tried to send')
        items=pg.locator('section:has(h2:has-text("Messages Aagah tried to send")) li').all_inner_texts()
        txt=' '.join(items)
        check(f'{theme}/{label} message history lists SOS, reminder, overdue with honest status', 'SOS' in txt and 'Check-in reminder' in txt and 'Missed check-in' in txt and 'notifications are off' in txt and 'no provider' in txt)
        print('   history:', txt[:400])
        check(f'{theme}/{label} recipients masked', 'asha.qa@' not in txt and 'a•••@example.com' in txt)
        pg.screenshot(path=str(OUT / f'acct_{theme}_{label}.png'), full_page=True)
        check(f'{theme}/{label} no page errors {errs[:2]}', not errs)
        ctx.close()
    b.close()
print(sum(o for _,o in res),'/',len(res))
