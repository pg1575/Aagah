// Order the trip kit through Swiggy Instamart. The traveller reviews every product and confirms items, total and
// address before anything is ordered. "Powered by Instamart" stays with every Instamart screen.
import { Fragment, useCallback, useEffect, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { api, ApiError } from '../lib/api'
import { useApp } from '../lib/app'
import { ErrorBox, Loading, Page, fill } from '../components/Layout'
import { InstamartBadge } from '../components/blocks'

interface Option { spin_id: string; sku_id: string; label: string; price: number; mrp: number; eta: string | null; max_quantity: number | null }
interface Item { key: string; name: string; why: string; group: string; caution: string | null; include: boolean; quantity: number; note: string | null; options: Option[] }
interface Address { id: string; addressLine: string; addressTag?: string; addressCategory?: string }
interface MatchOut { needs_address?: boolean; address?: Address; addresses: Address[]; items?: Item[]; test_mode?: boolean }
interface CartOut { cart: any; notes: { removed?: any[]; reduced?: any[] }; payments: { value: string; label: string }[]; blockers: string[]; test_mode: boolean; upi_apps: { id: string; name: string }[] }
interface Payment { id: string; status: string; amount: number; app: string | null; intent_url: string | null; qr_svg: string | null; expires: string | null; test_pay_url: string | null }
interface OrderOut { message: string; ids: string[]; failed: string[]; to_pay: string; address: string | null; deliveries?: any[]; data: any; payment?: Payment }

const rupees = (n: number) => `₹${n.toLocaleString('en-IN', { maximumFractionDigits: 2 })}`

export default function Kit() {
  const { id } = useParams()
  const [params] = useSearchParams()
  const { user, loading, t } = useApp()
  const [connected, setConnected] = useState<boolean | null>(null)
  const [testMode, setTestMode] = useState(false)
  const [match, setMatch] = useState<MatchOut | null>(null)
  const [sel, setSel] = useState<Record<string, { on: boolean; opt: number; qty: number }>>({})
  const [cart, setCart] = useState<CartOut | null>(null)
  const [payment, setPayment] = useState('')
  const [upiApp, setUpiApp] = useState('')
  const [order, setOrder] = useState<OrderOut | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(params.get('error') ? new Error(t('kit_err_signin')) : null)

  useEffect(() => {
    api<{ connected: boolean; test_mode: boolean }>('/api/shop/status').then((r) => { setConnected(r.connected); setTestMode(r.test_mode) }).catch(() => setConnected(false))
  }, [])

  const loadMatch = useCallback(async (address_id?: string) => {
    setBusy(true); setError(null); setCart(null)
    try {
      const r = await api<MatchOut>('/api/shop/match', { method: 'POST', json: { trip_id: Number(id), address_id } })
      setMatch(r)
      if (r.items) setSel(Object.fromEntries(r.items.map((i) => [i.key, { on: i.include && i.options.length > 0, opt: 0, qty: Math.max(1, i.quantity) }])))
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) setConnected(false)
      setError(e)
    } finally { setBusy(false) }
  }, [id])
  useEffect(() => { if (connected) loadMatch() }, [connected, loadMatch])

  async function toCart() {
    if (!match?.items) return
    const items = match.items.filter((i) => sel[i.key]?.on && i.options[sel[i.key].opt]).map((i) => {
      const o = i.options[sel[i.key].opt]
      return { key: i.key, spin_id: o.spin_id, sku_id: o.sku_id, quantity: sel[i.key].qty }
    })
    setBusy(true); setError(null)
    try {
      const r = await api<CartOut>('/api/shop/cart', { method: 'POST', json: { items } })
      setCart(r)
      setPayment(r.payments[0]?.value ?? '')
      setUpiApp('')
      window.scrollTo({ top: 0, behavior: 'smooth' })
    } catch (e) { setError(e) } finally { setBusy(false) }
  }

  async function place() {
    if (!cart) return
    setBusy(true); setError(null)
    try {
      await api('/api/shop/checkout', { method: 'POST', json: { cart_id: String(cart.cart.cartId), to_pay: cart.cart.billBreakdown.toPay.value, payment, upi_app: payment === 'UPI' && upiApp ? upiApp : null, confirm: true } })
      setOrder(await api<OrderOut>('/api/shop/order'))
      setCart(null)
    } catch (e) {
      if (e instanceof ApiError && e.code === 'changed' && e.body?.cart) setCart(e.body as CartOut)
      setError(e)
    } finally { setBusy(false) }
  }

  if (loading) return <Page><Loading /></Page>
  if (!user) return <Page narrow><p>{t('kit_signin')}</p></Page>

  return (
    <Page title={t('kit_title')} narrow>
      {testMode && <p className="test-bar" style={{ margin: '-1.5rem -16px 1rem' }}>{t('kit_test')}</p>}
      <p><Link to={`/trips/${id}`}>{t('kit_back')}</Link></p>
      {order ? (
        <section>
          <InstamartBadge />
          {(() => { const [a, sep, b] = splitFirst(order.message); return <><h1 className="placed" style={{ marginTop: '.5rem' }}>{a}{sep}</h1>{b && <p className="muted" style={{ fontSize: '1.1rem' }}>{b}</p>}</> })()}
          {order.failed.map((f) => <p key={f} className="alert-box">{f}</p>)}
          {order.payment && <UpiPay pay={order.payment} onDone={async () => setOrder(await api<OrderOut>('/api/shop/order'))} />}
          <dl className="kv panel" style={{ marginTop: '1rem' }}>
            <dt>{t('kit_order')}</dt><dd>{order.ids.join(', ')}</dd>
            <dt>{order.data?.paymentMethod === 'Cash' || order.data?.paymentMethod === 'COD' ? t('kit_pay_delivery')
              : order.payment && order.payment.status !== 'SUCCESS' ? t('kit_to_pay_upi') : t('kit_paid')}</dt><dd>{order.to_pay}</dd>
            {order.address && <><dt>{t('kit_delivering_to')}</dt><dd>{order.address}</dd></>}
            {(order.deliveries ?? []).map((d) => <Fragment key={d.orderId}><dt>{t('kit_delivery')}</dt><dd>{d.etaText} {d.statusText && <span className="muted">{d.statusText}</span>}</dd></Fragment>)}
          </dl>
          <p className="hint" style={{ marginTop: '.8rem' }}>{t('kit_cancel_note')}</p>
          <div className="actions"><button className="btn" onClick={async () => setOrder(await api<OrderOut>('/api/shop/order'))}>{t('kit_refresh')}</button><Link className="btn primary" to={`/trips/${id}`}>{t('kit_back2')}</Link></div>
        </section>
      ) : cart ? (
        <section>
          <h1>{t('kit_review')}</h1>
          <InstamartBadge />
          {error ? <ErrorBox error={error} /> : null}
          {(cart.notes.removed ?? []).map((r: any) => <p key={r.spinId} className="alert-box soft">{t('kit_removed', { name: r.itemName, variant: r.itemVariant })}</p>)}
          {(cart.notes.reduced ?? []).map((r: any) => <p key={r.spinId} className="alert-box soft">{t('kit_reduced', { name: r.itemName, asked: r.requestedQuantity, max: r.cappedQuantity })}</p>)}
          <table className="lines" style={{ marginTop: '.8rem' }}>
            <thead><tr><th>{t('kit_item')}</th><th className="num">{t('qty')}</th><th className="num">{t('kit_price')}</th></tr></thead>
            <tbody>{cart.cart.items.map((i: any) => (
              <tr key={i.spinId}><td>{i.itemName}<br /><span className="small muted">{i.itemVariant}</span></td><td className="num">{i.quantity}</td>
                <td className="num">{rupees(i.discountedFinalPrice)}{i.mrp > i.discountedFinalPrice && <><br /><s className="small muted">{rupees(i.mrp)}</s></>}</td></tr>))}</tbody>
            <tfoot>
              {cart.cart.billBreakdown.lineItems.map((l: any) => <tr key={l.label}><td colSpan={2} className="muted">{l.label}</td><td className="num muted">{l.value}</td></tr>)}
              <tr className="topay"><th colSpan={2}>{cart.cart.billBreakdown.toPay.label}</th><td className="num">{cart.cart.billBreakdown.toPay.value}</td></tr>
            </tfoot>
          </table>
          <p style={{ marginTop: '1rem' }}>{t('kit_deliver_to')} <b>{cart.cart.selectedAddressDetails?.address ?? t('kit_cart_address')}</b></p>
          {cart.blockers.length > 0 ? (
            <>{cart.blockers.map((b) => <p key={b} className="alert-box">{b}</p>)}<div className="actions"><button className="btn primary" onClick={() => setCart(null)}>{t('kit_change_items')}</button></div></>
          ) : (
            <>
              <fieldset className="field" style={{ marginTop: '1rem' }}><legend>{t('kit_pay_with')}</legend>
                {cart.payments.map((p) => <label key={p.value} style={{ display: 'flex', gap: '.5rem', alignItems: 'center' }}><input type="radio" name="pay" value={p.value} checked={payment === p.value} onChange={() => setPayment(p.value)} /> {p.label}</label>)}
                {payment === 'UPI' && cart.upi_apps.length > 0 && (
                  <label className="field" style={{ marginTop: '.4rem' }}><span className="small">{t('kit_upi_app')}</span>
                    <select value={upiApp} onChange={(e) => setUpiApp(e.target.value)}>
                      <option value="">{t('kit_any_app')}</option>
                      {cart.upi_apps.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
                    </select></label>)}
                {payment === 'UPI' && <span className="hint">{t('kit_upi_note')}</span>}
              </fieldset>
              <p style={{ fontWeight: 600, fontSize: '1.12rem', marginTop: '1rem' }}>{t('kit_confirm_q', { total: cart.cart.billBreakdown.toPay.value })}</p>
              <div className="actions"><button className="btn primary" onClick={place} disabled={busy || !payment}>{busy ? t('kit_placing') : t('kit_yes')}</button>
                <button className="btn" onClick={() => setCart(null)}>{t('kit_change_items')}</button></div>
            </>
          )}
        </section>
      ) : (
        <section>
          <h1>{t('kit_get_delivered')}</h1>
          <p className="muted" style={{ margin: '.4rem 0 .8rem' }}>{t('kit_find_note')}</p>
          {error ? <ErrorBox error={error} /> : null}
          {connected === null ? <Loading /> : !connected ? (
            <div className="panel"><InstamartBadge /><p style={{ margin: '.6rem 0' }}>{t('kit_connect_note')}</p>
              <a className="btn primary" href={`/api/shop/connect?trip_id=${id}`}>{t('kit_connect')}</a></div>
          ) : busy && !match ? <Loading lines={5} /> : match?.needs_address ? (
            <AddressPick addresses={match.addresses} onPick={(a) => loadMatch(a)} />
          ) : match?.items ? (
            <>
              <InstamartBadge />
              <div className="section-head" style={{ marginTop: '.6rem' }}>
                <p>{fill(t('kit_delivering', { line: match.address?.addressLine ?? '' }), 'tag', <b>{match.address?.addressTag || match.address?.addressCategory}</b>)}</p>
                <button className="linkbtn" onClick={() => setMatch({ ...match, needs_address: true })}>{t('kit_change_address')}</button>
              </div>
              {match.items.map((i) => {
                const s = sel[i.key]
                return (
                  <div key={i.key} className={`pick${i.options.length ? '' : ' missing'}`}>
                    <div><b>{i.name}</b><br /><span className="small muted">{i.why}</span></div>
                    {i.options.length > 0 && <input type="checkbox" aria-label={t('kit_add_aria', { name: i.name })} checked={s?.on ?? false} onChange={(e) => setSel({ ...sel, [i.key]: { ...s, on: e.target.checked } })} />}
                    {i.options.length > 0 ? (
                      <div className="prod">
                        <select aria-label={t('kit_product_for', { name: i.name })} value={s?.opt ?? 0} onChange={(e) => setSel({ ...sel, [i.key]: { ...s, opt: Number(e.target.value) } })}>
                          {i.options.map((o, k) => <option key={o.spin_id} value={k}>{o.label}, {rupees(o.price)}</option>)}
                        </select>
                        <label className="field small"><span className="muted">{t('qty')}</span><input type="number" min={1} max={50} value={s?.qty ?? 1} onChange={(e) => setSel({ ...sel, [i.key]: { ...s, qty: Number(e.target.value) } })} /></label>
                        {(i.note || i.caution) && <p className="small muted" style={{ gridColumn: '1 / -1' }}>{[i.note, i.caution].filter(Boolean).join(' ')}</p>}
                      </div>
                    ) : <p className="small muted" style={{ gridColumn: '1 / -1' }}>{i.note}</p>}
                  </div>
                )
              })}
              <div className="actions"><button className="btn primary" onClick={toCart} disabled={busy}>{busy ? t('kit_adding') : t('kit_add_cart')}</button></div>
            </>
          ) : null}
        </section>
      )}
    </Page>
  )
}

function AddressPick({ addresses, onPick }: { addresses: Address[]; onPick: (id: string) => void }) {
  const { t } = useApp()
  const [adding, setAdding] = useState(addresses.length === 0)
  return (
    <div>
      <InstamartBadge />
      <h2 style={{ margin: '.6rem 0' }}>{t('kit_where')}</h2>
      {addresses.length > 0 && <ul className="list">{addresses.map((a) => (
        <li key={a.id}><div className="grow"><span className="k">{a.addressTag || a.addressCategory}</span><br /><span className="small muted">{a.addressLine}</span></div>
          <button className="btn small primary" onClick={() => onPick(a.id)}>{t('kit_deliver_here')}</button></li>))}</ul>}
      {adding ? <AddressForm onSaved={onPick} onCancel={addresses.length ? () => setAdding(false) : undefined} />
        : <div className="actions"><button className="btn" onClick={() => setAdding(true)}>{t('kit_add_address')}</button></div>}
    </div>
  )
}

function AddressForm({ onSaved, onCancel }: { onSaved: (id: string) => void; onCancel?: () => void }) {
  const { t } = useApp()
  const [f, setF] = useState({ house: '', area: '', landmark: '', pin: '', label: 'Hotel' })
  const [here, setHere] = useState<{ lat: number; lon: number } | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const [note, setNote] = useState<string | null>(null)
  async function save(e: React.FormEvent) {
    e.preventDefault()
    setBusy(true); setError(null); setNote(null)
    try {
      const r = await api<{ address: Address; serviceable: boolean }>('/api/shop/address', { method: 'POST',
        json: { ...f, landmark: f.landmark || null, lat: here?.lat ?? null, lon: here?.lon ?? null } })
      if (!r.serviceable) { setNote(t('kit_addr_saved_no')); return }
      onSaved(r.address.id)
    } catch (err) { setError(err) } finally { setBusy(false) }
  }
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement>) => setF({ ...f, [k]: e.target.value })
  return (
    <form className="panel" onSubmit={save} style={{ display: 'grid', gap: '.7rem', marginTop: '1rem' }}>
      <h3 style={{ margin: 0 }}>{t('kit_new_address')}</h3>
      <p className="hint" style={{ margin: 0 }}>{t('kit_addr_note')}</p>
      <label className="field"><span>{t('kit_house')}</span><input required maxLength={120} value={f.house} onChange={set('house')} autoComplete="address-line1" /></label>
      <label className="field"><span>{t('kit_street')}</span><input required minLength={2} maxLength={160} value={f.area} onChange={set('area')} autoComplete="address-line2" /></label>
      <label className="field"><span>{t('kit_landmark')}</span><input maxLength={120} value={f.landmark} onChange={set('landmark')} /></label>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '.7rem' }}>
        <label className="field"><span>{t('kit_pin')}</span><input required inputMode="numeric" pattern="[0-9]{6}" maxLength={6} value={f.pin} onChange={set('pin')} autoComplete="postal-code" /></label>
        <label className="field"><span>{t('kit_call_it')}</span><input required maxLength={30} value={f.label} onChange={set('label')} /></label>
      </div>
      <div>
        <button type="button" className="linkbtn" onClick={() => navigator.geolocation?.getCurrentPosition(
          (p) => setHere({ lat: p.coords.latitude, lon: p.coords.longitude }), () => setNote(t('kit_no_loc')))}>
          {here ? t('kit_using_loc', { lat: here.lat.toFixed(4), lon: here.lon.toFixed(4) }) : t('kit_use_loc')}</button>
      </div>
      {note && <p className="alert-box soft">{note}</p>}
      {error ? <ErrorBox error={error} /> : null}
      <div className="actions" style={{ marginTop: 0 }}>
        <button className="btn primary" type="submit" disabled={busy}>{busy ? t('kit_saving') : t('kit_save_deliver')}</button>
        {onCancel && <button type="button" className="btn" onClick={onCancel}>{t('cancel')}</button>}
      </div>
    </form>
  )
}

function UpiPay({ pay, onDone }: { pay: Payment; onDone: () => void }) {
  const { t } = useApp()
  const [status, setStatus] = useState(pay.status)
  useEffect(() => {
    if (status !== 'PENDING') return
    let stop = false
    const started = Date.now()
    const tick = async () => {
      if (stop || Date.now() - started > 12 * 60_000) return
      try {
        const r = await api<{ status: string; over: boolean }>('/api/shop/payment')
        if (stop) return
        setStatus(r.status)
        if (r.over) { onDone(); return }
      } catch { /* keep waiting */ }
      window.setTimeout(tick, 4000)
    }
    const timer = window.setTimeout(tick, 3000)
    return () => { stop = true; window.clearTimeout(timer) }
  }, [status, onDone])

  if (status === 'SUCCESS') return <p className="alert-box ok" style={{ marginTop: '1rem' }}>{t('kit_pay_ok')}</p>
  if (status !== 'PENDING') return <p className="alert-box" style={{ marginTop: '1rem' }}>{t('kit_pay_fail', { s: status.toLowerCase() })}</p>
  return (
    <section className="panel upi" style={{ marginTop: '1rem' }} aria-live="polite">
      <h2 style={{ margin: 0 }}>{t('kit_pay_title', { n: pay.amount?.toLocaleString('en-IN') ?? '' })}</h2>
      <p className="muted" style={{ margin: '.3rem 0 .8rem' }}>{t('kit_pay_finish')}</p>
      <div className="upi-grid">
        {pay.intent_url && <a className="btn primary" href={pay.intent_url}>{t('kit_open_upi')}</a>}
        {pay.qr_svg && <figure style={{ margin: 0 }}><div className="qr" dangerouslySetInnerHTML={{ __html: pay.qr_svg }} />
          <figcaption className="small muted">{t('kit_scan')}</figcaption></figure>}
      </div>
      {pay.test_pay_url && <p className="hint">{t('kit_test_pay')} <a href={pay.test_pay_url} target="_blank" rel="noreferrer">{t('kit_test_open')}</a> {t('kit_test_rest')}</p>}
      <p className="hint">{t('kit_waiting')}</p>
    </section>
  )
}

function splitFirst(msg: string): [string, string, string] {
  const k = msg.indexOf('. ')
  return k < 0 ? [msg, '', ''] : [msg.slice(0, k), '.', msg.slice(k + 2)]
}
