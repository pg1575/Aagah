import os, pathlib
OUT = pathlib.Path(os.environ.get("QA_OUT", "qa-out")); OUT.mkdir(exist_ok=True)
BASE = os.environ.get("QA_BASE", "http://localhost:8000")
import asyncio
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        for scheme in ['light', 'dark']:
            ctx = await b.new_context(viewport={'width': 1280, 'height': 900}, color_scheme=scheme)
            pg = await ctx.new_page(); errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            await pg.goto(f'{BASE}/journey?from=110001&to=175131%7CManali', wait_until='load')
            await pg.wait_for_timeout(2500)
            await pg.get_by_role('button', name='Check this journey').click()
            await pg.wait_for_selector('.stretch', timeout=90000); await pg.wait_for_timeout(3000)
            await pg.screenshot(path=f'shots/journey-{scheme}.png', full_page=True)
            print(scheme, errs, await pg.locator('.stretch').count())
            await ctx.close()
        await b.close()
asyncio.run(main())
