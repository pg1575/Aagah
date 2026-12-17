import os, pathlib
OUT = pathlib.Path(os.environ.get("QA_OUT", "qa-out")); OUT.mkdir(exist_ok=True)
BASE = os.environ.get("QA_BASE", "http://localhost:8000")
# Chrome keeps at most 16 WebGL contexts and silently kills the oldest one beyond that: this was the real cause of
# the home map's white flashes (a WebGL probe ran on every mouse move). Hover, click and navigate a lot, and check
# that contexts stay few and none is ever lost.
from playwright.sync_api import sync_playwright
res = []
def check(n, c): res.append((n, bool(c))); print('PASS' if c else 'FAIL', n)
with sync_playwright() as p:
    b = p.chromium.launch(args=['--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
    pg = b.new_page(viewport={'width': 1440, 'height': 900}); logs = []
    pg.on('console', lambda m: logs.append(m.text))
    pg.add_init_script("""(() => { const o = HTMLCanvasElement.prototype.getContext; window.__gl = 0;
      HTMLCanvasElement.prototype.getContext = function(t, ...a) { if (/webgl/.test(t)) window.__gl++; return o.call(this, t, ...a) } })()""")
    pg.goto(BASE + '/', wait_until='load'); pg.wait_for_timeout(5000)
    for i in range(300):
        pg.mouse.move(300 + (i * 13) % 800, 200 + (i * 7) % 500); pg.wait_for_timeout(15)
    for k in range(3):
        pg.mouse.click(600 + k * 60, 420); pg.wait_for_timeout(1200)
    for tab in ('Heavy rain', '40 °C days', 'Cold nights', 'Rainy days'):
        pg.locator(f'.metric-seg button:has-text("{tab}")').first.click(); pg.wait_for_timeout(300)
    n_home = pg.evaluate('window.__gl')
    check(f'home: contexts stay few after 300 hovers, clicks, metric changes ({n_home})', n_home <= 4)
    for path in ['/p/Q9141', '/', '/d/175131', '/', '/explore', '/', '/journey', '/']:
        pg.evaluate(f"window.history.pushState({{}}, '', '{path}'); dispatchEvent(new PopStateEvent('popstate'))"); pg.wait_for_timeout(2500)
        for i in range(40):
            pg.mouse.move(300 + i * 15, 300 + (i % 5) * 30); pg.wait_for_timeout(10)
    lost = [l for l in logs if 'Too many active WebGL' in l or 'Context Lost' in l or 'dropped the 3D map' in l]
    check(f'no context was ever lost ({lost[:2]})', not lost)
    check('3D map still showing at the end', pg.locator('canvas.scene').count() == 1 and pg.locator('canvas.flat').count() == 0)
    b.close()
print(sum(o for _, o in res), '/', len(res))
