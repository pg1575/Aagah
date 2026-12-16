import os, pathlib
OUT = pathlib.Path(os.environ.get("QA_OUT", "qa-out")); OUT.mkdir(exist_ok=True)
BASE = os.environ.get("QA_BASE", "http://localhost:8000")
import asyncio, re
from playwright.async_api import async_playwright
B = BASE
JS_BLANK = """() => { const c = document.querySelector('canvas.scene'); if (!c) return 'no canvas';
  const g = c.getContext('webgl2') || c.getContext('webgl'); return g && g.isContextLost() ? 'lost' : 'ok' }"""
async def stdev(pg, path):
    await pg.screenshot(path=path, clip={'x': 640, 'y': 120, 'width': 760, 'height': 520})
    from PIL import Image, ImageStat
    return round(sum(ImageStat.Stat(Image.open(path).convert('L')).stddev), 1)
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        ctx = await b.new_context(viewport={'width': 1440, 'height': 900}, color_scheme='dark')
        pg = await ctx.new_page()
        logs = []
        pg.on('console', lambda m: logs.append(m.text))
        pg.on('pageerror', lambda e: logs.append('PAGEERROR ' + str(e)))
        await pg.goto(B + '/', wait_until='load'); await pg.wait_for_timeout(2500)
        print('start', await stdev(pg, 'bug/a.png'))
        # 1. the GPU drops the context
        await pg.evaluate("() => document.querySelector('canvas.scene').getContext('webgl2').getExtension('WEBGL_lose_context').loseContext()")
        await pg.wait_for_timeout(3000)
        print('after context loss', await pg.evaluate(JS_BLANK), await stdev(pg, 'bug/b.png'))
        # 2. explore: home <-> place pages many times
        for i in range(10):   # in-app: home -> Explore -> a place (3D close-up + map) -> back -> back
            await pg.get_by_role('link', name='Explore').first.click(); await pg.wait_for_timeout(1200)
            await pg.locator('a.place').nth(i % 5).click(); await pg.wait_for_timeout(2000)
            await pg.go_back(); await pg.wait_for_timeout(600)
            await pg.go_back(); await pg.wait_for_timeout(1500)
        await pg.wait_for_timeout(2000)
        print('after 12 round trips', await pg.evaluate(JS_BLANK), await stdev(pg, 'bug/c.png'))
        print('webgl logs', [l[:140] for l in logs if 'WebGL' in l or 'context' in l.lower()][:8], [l for l in logs if 'PAGEERROR' in l][:3])
        # 3. plan, open a place, come back
        await pg.goto(B + '/plan?to=Q83443', wait_until='load'); await pg.wait_for_timeout(800)
        await pg.get_by_role('button', name='Make my plan').click()
        await pg.wait_for_selector('text=Day by day', timeout=60000)
        await pg.goto(B + '/p/Q83443', wait_until='load'); await pg.wait_for_timeout(800)
        await pg.go_back(wait_until='load'); await pg.wait_for_timeout(1500)
        print('plan kept after back:', await pg.locator('text=Day by day').count() > 0)
        await pg.get_by_role('button', name='Change the plan').click(); await pg.wait_for_timeout(500)
        print('form keeps destination:', await pg.locator('input[role=combobox]').first.input_value())
        await b.close()
asyncio.run(main())
