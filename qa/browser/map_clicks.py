import os, pathlib
OUT = pathlib.Path(os.environ.get("QA_OUT", "qa-out")); OUT.mkdir(exist_ok=True)
BASE = os.environ.get("QA_BASE", "http://localhost:8000")
import asyncio
from playwright.async_api import async_playwright
from PIL import Image, ImageStat
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        ctx = await b.new_context(viewport={'width': 1440, 'height': 900}, color_scheme='light', device_scale_factor=2)
        pg = await ctx.new_page(); logs = []
        pg.on('console', lambda m: print('   console:', m.text[:100]) if ('Context' in m.text or 'Aagah' in m.text) else None); pg.on('pageerror', lambda e: logs.append('ERR ' + str(e)))
        await pg.goto(f'{BASE}/', wait_until='load'); await pg.wait_for_timeout(2500); print('loaded')
        for i, (x, y) in enumerate([(900, 400), (1000, 500), (850, 600), (1150, 450), (950, 300), (1050, 650)]):
            await pg.mouse.click(x, y); await pg.wait_for_timeout(1200)
            await pg.mouse.wheel(0, 500); await pg.wait_for_timeout(500); await pg.mouse.wheel(0, -500); await pg.wait_for_timeout(800)
            await pg.screenshot(path=f'bug/click{i}.png', clip={'x': 640, 'y': 120, 'width': 760, 'height': 520})
            sd = sum(ImageStat.Stat(Image.open(f'bug/click{i}.png').convert('L')).stddev)
            print(i, round(sd, 1), await pg.evaluate("() => [document.querySelectorAll('canvas').length, !!document.querySelector('.dest-card')]"))
        print([l[:120] for l in logs if 'ERR' in l or 'Aagah' in l or 'Context' in l])
        await b.close()
asyncio.run(main())
