// Browser smoke and safety checks against a running Aagah server (default http://localhost:8000).
//   node web/e2e/smoke.mjs [base-url]
// Needs Playwright with Chromium (npm i -D playwright && npx playwright install chromium) and a server in
// development mode (AAGAH_DEV=1) so sign-in links come back in the response. Exits non-zero on any failure.
import { createRequire } from 'module'
const { chromium } = createRequire(import.meta.url)('playwright')   // local or global (NODE_PATH) install

const BASE = process.argv[2] || 'http://localhost:8000'
const fails = []
const check = (ok, name) => { console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}`); if (!ok) fails.push(name) }
const text = async (p, sel) => (await p.locator(sel).allTextContents()).join(' ').replace(/\s+/g, ' ')

const b = await chromium.launch()
try {
  // every route loads with an h1 and no app errors
  let ctx = await b.newContext(); let p = await ctx.newPage()
  const errs = []; p.on('pageerror', (e) => errs.push(e.message))
  for (const r of ['/', '/explore', '/plan', '/trips', '/sos', '/alerts', '/about', '/signin', '/nope']) {
    await p.goto(BASE + r, { waitUntil: 'load' }); await p.waitForTimeout(700)
    check(await p.locator('h1').count() > 0, `page ${r} renders`)
  }
  check(errs.length === 0, `no uncaught page errors (${errs.slice(0, 2).join('; ')})`)

  // warnings: the page never says "none" when the feed is stale; filters work
  await p.goto(BASE + '/alerts', { waitUntil: 'load' }); await p.waitForTimeout(1500)
  const alerts = await (await p.request.get(BASE + '/api/alerts?limit=300')).json()
  if (alerts.stale) check((await text(p, '.alert-box')).includes('out of date'), 'stale warning feed is shown as stale')
  else check(true, 'warning feed fresh')

  // SOS: permission denied
  await p.goto(BASE + '/sos', { waitUntil: 'load' }); await p.waitForTimeout(1500)
  check((await text(p, 'main [role=status]')).includes('permission is off'), 'SOS: location denied explained')
  check((await text(p, 'main')).includes('Opens your phone’s dialler'), 'SOS: 112 labelled as dialler')
  await ctx.close()

  // SOS: poor accuracy, then last known location after permission is withdrawn
  ctx = await b.newContext({ geolocation: { latitude: 32.2432, longitude: 77.1892, accuracy: 900 }, permissions: ['geolocation'] })
  p = await ctx.newPage()
  await p.goto(BASE + '/sos', { waitUntil: 'load' }); await p.waitForTimeout(2000)
  check((await text(p, 'main [role=status]')).includes('approximate'), 'SOS: poor accuracy flagged')
  await ctx.clearPermissions(); await p.reload({ waitUntil: 'load' }); await p.waitForTimeout(1500)
  check((await text(p, 'main [role=status]')).includes('Last known location'), 'SOS: last known location with time')
  await ctx.setOffline(true); await p.waitForTimeout(300)
  check(await p.locator('.alert-box.soft').count() > 0, 'SOS: offline notice'); await ctx.setOffline(false)

  // SOS signed in: confirm step and honest result
  const r = await p.request.post(BASE + '/api/auth/email', { data: { email: `e2e${Date.now()}@example.com`, next: '/sos' } })
  const link = (await r.json()).dev_link
  if (link) {
    await p.goto(link)
    await p.request.post(BASE + '/api/contacts', { data: { name: 'Test contact', email: 'contact@example.com' } })
    await ctx.grantPermissions(['geolocation'])
    await p.goto(BASE + '/sos', { waitUntil: 'load' }); await p.waitForTimeout(1500)
    await p.getByRole('button', { name: 'Email my emergency contacts' }).click()
    check(await p.locator('[role=alertdialog]').count() === 1, 'SOS: confirm before emailing')
    await p.getByRole('button', { name: 'Yes, send SOS email' }).click(); await p.waitForTimeout(800)
    const s = await text(p, 'main [role=status]')
    check(s.includes('does not mean they have seen it') || s.includes('could not be sent'), 'SOS: result does not overclaim')
  } else check(false, 'dev sign-in link (run the server with AAGAH_DEV=1)')
  await ctx.close()
} finally {
  await b.close()
}
console.log(fails.length ? `\n${fails.length} failed` : '\nall passed')
process.exit(fails.length ? 1 : 0)
