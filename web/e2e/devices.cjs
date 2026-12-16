// Phone and tablet layout check: every page on six emulated devices; reports horizontal overflow and small tap
// targets. Run against a dev server signed in as staff:
//   AAGAH_DEV=1 AAGAH_ADMIN_EMAILS=ops@example.com:super_admin uvicorn ...;  node web/e2e/devices.cjs
const { chromium, devices } = require('playwright');
const BASE = process.argv[2] || 'http://localhost:8000';
const DEV = ['Pixel 7', 'Galaxy S8', 'iPhone SE', 'iPhone 14 Pro Max', 'iPad Mini', 'iPad Pro 11 landscape'];
const PAGES = ['/', '/p/Q83443', '/d/175131', '/explore', '/plan?to=Q83443', '/trips', '/sos', '/alerts', '/account', '/signin', '/about', '/admin'];
(async () => {
  const b = await chromium.launch();
  { const c = await b.newContext(); const p = await c.newPage();
    const r = await p.request.post(BASE + '/api/auth/email', { data: { email: 'ops@example.com', next: '/' } });
    await p.goto((await r.json()).dev_link); await c.storageState({ path: '/tmp/aagah-e2e-state.json' }); await c.close() }
  for (const name of DEV) {
    const d = devices[name];
    const ctx = await b.newContext({ ...d, geolocation: { latitude: 32.24, longitude: 77.19, accuracy: 30 }, permissions: ['geolocation'], storageState: '/tmp/aagah-e2e-state.json' });
    // signed-in session (dev link) so trip and account pages render their real content
    const p = await ctx.newPage();
    const errs = []; p.on('pageerror', e => errs.push(e.message.slice(0, 120)));
    const issues = [];
    for (const path of PAGES) {
      await p.goto(BASE + path, { waitUntil: 'load' }); await p.waitForTimeout(1800);
      const res = await p.evaluate(() => {
        const W = document.documentElement.clientWidth;
        const over = document.documentElement.scrollWidth - W;
        const wide = [...document.querySelectorAll('body *')].filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.right > W + 2 && getComputedStyle(e).position !== 'fixed' && !e.closest('.forecast,.tabs,.chips,.seg,.maplibregl-map,table,.route-opts,[style*="overflow"]') })
          .filter(e => { let a = e.parentElement; while (a) { const o = getComputedStyle(a).overflowX; if (o === 'auto' || o === 'scroll' || o === 'hidden') return false; a = a.parentElement } return true })
          .slice(0, 4).map(e => { const path = []; let a = e; for (let i = 0; i < 3 && a; i++, a = a.parentElement) path.unshift(a.tagName.toLowerCase() + (typeof a.className === 'string' && a.className ? '.' + a.className.split(' ')[0] : '')); return `${path.join('>')}(+${Math.round(e.getBoundingClientRect().right - W)}px) "${(e.textContent||'').trim().slice(0,30)}"` });
        const smallEls = [...document.querySelectorAll('button, a.btn, [role=tab], a.chip, select, input')].filter(e => { const r = e.getBoundingClientRect(); const lab = e.closest('label'); const tall = lab ? lab.getBoundingClientRect().height : 0; return r.width > 0 && r.height > 0 && r.height < 32 && !e.classList.contains('linkbtn') && !(['checkbox', 'radio'].includes(e.type) && tall >= 32) });
        const small = smallEls.length; const smallWhat = smallEls.slice(0, 3).map(e => `${e.tagName.toLowerCase()}.${typeof e.className === 'string' ? e.className.split(' ')[0] : ''}"${(e.textContent || e.getAttribute('aria-label') || '').trim().slice(0, 18)}"(${Math.round(e.getBoundingClientRect().height)}px)`);
        return { over, wide, small, smallWhat };
      });
      if (res.over > 1 || res.wide.length) issues.push(`${path}: page wider by ${res.over}px ${res.wide.join(' ')}`);
      if (res.small > 0) issues.push(`${path}: ${res.small} small tap targets: ${res.smallWhat.join(' ')}`);
          }
    console.log(`\n== ${name} (${d.viewport.width}x${d.viewport.height})`); console.log(issues.join('\n') || 'no issues'); if (errs.length) console.log('page errors:', errs);
    await ctx.close();
  }
  await b.close();
})();
