import { useEffect, useState, type FormEvent } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { api, type Contact, type SentMessage, type TravellerReport } from '../lib/api'
import { fmtDateTime } from '../lib/format'
import { useApp } from '../lib/app'
import { ErrorBox, Loading, Page } from '../components/Layout'
import { subscribePush } from '../lib/offline'

const ERRORS: Record<string, string> = {
  expired: 'That sign-in link has expired or was already used. Send a new one.',
  google_off: 'Google sign-in is not set up on this server yet. Use an email link.',
  google_cancelled: 'Google sign-in was cancelled.', google_state: 'Google sign-in took too long. Try again.',
  google_token: 'Google did not accept the sign-in. Try again.', google_email: 'Your Google account needs a verified email.',
}

export function SignIn() {
  const { t, user, google, refreshUser } = useApp()
  const [params] = useSearchParams()
  const nav = useNavigate()
  const next = params.get('next') || '/trips'
  const [email, setEmail] = useState('')
  const [sent, setSent] = useState<string | null>(null)
  const [devLink, setDevLink] = useState<string | null>(null)
  const [error, setError] = useState<unknown>(params.get('error') ? new Error(ERRORS[params.get('error')!] ?? 'Sign-in failed.') : null)
  const [how, setHow] = useState<'phone' | 'email'>('phone')
  const [phone, setPhone] = useState('')
  const [codeSent, setCodeSent] = useState<{ phone: string; minutes: number; dev_code?: string } | null>(null)
  const [code, setCode] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => { if (user) nav(next, { replace: true }) }, [user, next, nav])

  async function sendCode(e?: FormEvent) {
    e?.preventDefault()
    setError(null); setBusy(true)
    try {
      setCodeSent(await api('/api/auth/phone', { method: 'POST', json: { phone, next } }))
      setCode('')
    } catch (err) { setError(err) } finally { setBusy(false) }
  }
  async function verify(e: FormEvent) {
    e.preventDefault()
    setError(null); setBusy(true)
    try {
      const r = await api<{ next: string }>('/api/auth/phone/verify', { method: 'POST', json: { phone, code } })
      await refreshUser()
      nav(r.next && r.next !== '/' ? r.next : next, { replace: true })
    } catch (err) { setError(err) } finally { setBusy(false) }
  }

  async function submit(e: FormEvent) {
    e.preventDefault()
    setError(null)
    try {
      const r = await api<{ sent: boolean; dev_link?: string }>('/api/auth/email', { method: 'POST', json: { email, next } })
      setSent(email)
      setDevLink(r.dev_link ?? null)
    } catch (err) { setError(err) }
  }

  return (
    <Page title={t('signin_title')} narrow>
      <h1>{t('signin_title')}</h1>
      <p className="muted" style={{ margin: '.4rem 0 1.2rem' }}>Keep your trips, get warnings for them, and let family know you are safe.</p>
      {error ? <ErrorBox error={error} /> : null}
      <div className="panel" style={{ display: 'grid', gap: '1rem' }}>
        {google && <a className="btn primary" href={`/api/auth/google/start?next=${encodeURIComponent(next)}`}>{t('signin_google')}</a>}
        <div className="seg" role="group" aria-label="How to sign in" style={{ justifySelf: 'start' }}>
          <button type="button" aria-pressed={how === 'phone'} onClick={() => setHow('phone')}>{t('signin_with_phone')}</button>
          <button type="button" aria-pressed={how === 'email'} onClick={() => setHow('email')}>{t('signin_with_email')}</button>
        </div>
        {how === 'phone' ? (codeSent ? (
          <form onSubmit={verify} style={{ display: 'grid', gap: '.7rem' }}>
            <p className="alert-box ok">We sent a code by SMS to <b>{codeSent.phone}</b>. It works for {codeSent.minutes} minutes.</p>
            {codeSent.dev_code && <p className="hint">Development server, no SMS set up: the code is <b className="tnum">{codeSent.dev_code}</b>.</p>}
            <label className="field"><span>{t('code_label')}</span>
              <input inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6} required autoFocus
                value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))} style={{ letterSpacing: '.3em', fontSize: '1.3rem' }} /></label>
            <button className="btn primary" type="submit" disabled={busy || code.length !== 6}>{t('verify_code')}</button>
            <div className="actions" style={{ marginTop: 0 }}>
              <button type="button" className="linkbtn" onClick={() => { setCodeSent(null); setCode('') }}>{t('change_number')}</button>
              <button type="button" className="linkbtn" onClick={() => sendCode()} disabled={busy}>{t('resend_code')}</button>
            </div>
          </form>
        ) : (
          <form onSubmit={sendCode} style={{ display: 'grid', gap: '.7rem' }}>
            <label className="field"><span>{t('phone_number')}</span>
              <div style={{ display: 'flex', gap: '.5rem', alignItems: 'center' }}>
                <span className="muted" aria-hidden="true">+91</span>
                <input type="tel" inputMode="numeric" autoComplete="tel-national" required placeholder="98765 43210" maxLength={14}
                  value={phone} onChange={(e) => setPhone(e.target.value)} style={{ flex: 1 }} aria-label={`${t('phone_number')}, India +91`} />
              </div></label>
            <button className={`btn${google ? '' : ' primary'}`} type="submit" disabled={busy}>{t('send_code')}</button>
          </form>
        )) : sent ? (
          <div>
            <p className="alert-box ok">We sent a sign-in link to <b>{sent}</b>. Open it on this device. It expires in 20 minutes.</p>
            {devLink && <p className="hint">Development server, no email set up: <a href={devLink} onClick={() => window.setTimeout(refreshUser, 800)}>open the sign-in link</a>.</p>}
          </div>
        ) : (
          <form onSubmit={submit} style={{ display: 'grid', gap: '.7rem' }}>
            <label className="field"><span>{t('email')}</span><input type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} /></label>
            <button className={`btn${google ? '' : ' primary'}`} type="submit">{t('signin_email')}</button>
          </form>
        )}
      </div>
      <p className="hint" style={{ marginTop: '1rem' }}>We use your number or email only to sign you in and to send messages you set up, like check-in alerts. You can delete your account at any time.</p>
    </Page>
  )
}

export default function Account() {
  const { t, user, loading, signOut, lang, setLang, lite, setLite } = useApp()
  const nav = useNavigate()
  const [contacts, setContacts] = useState<Contact[] | null>(null)
  const [form, setForm] = useState({ name: '', phone: '', email: '' })
  const [error, setError] = useState<unknown>(null)
  const [push, setPush] = useState<string | null>(null)

  useEffect(() => { if (user) api<{ contacts: Contact[] }>('/api/contacts').then((r) => setContacts(r.contacts)).catch(setError) }, [user])
  if (loading) return <Page><Loading /></Page>
  if (!user) return <Page narrow><p>Sign in to manage your account.</p><div className="actions"><Link className="btn primary" to="/signin?next=/account">{t('nav_signin')}</Link></div>
    <Prefs lang={lang} setLang={setLang} lite={lite} setLite={setLite} /></Page>

  async function add(e: FormEvent) {
    e.preventDefault()
    setError(null)
    try {
      const c = await api<Contact>('/api/contacts', { method: 'POST', json: { name: form.name, phone: form.phone || null, email: form.email || null } })
      setContacts([...(contacts ?? []), c])
      setForm({ name: '', phone: '', email: '' })
    } catch (err) { setError(err) }
  }
  async function del(id: number) {
    await api(`/api/contacts/${id}`, { method: 'DELETE' })
    setContacts((contacts ?? []).filter((c) => c.id !== id))
  }
  async function deleteAccount() {
    if (!window.confirm('Delete your account, trips and contacts? This cannot be undone.')) return
    await api('/api/me', { method: 'DELETE' })
    await signOut()
    nav('/')
  }

  return (
    <Page title={t('nav_account')} narrow>
      <h1>{t('nav_account')}</h1>
      {user?.role && <p style={{ marginTop: '.4rem' }}><Link className="btn small" to="/admin">{t('ad_title')}</Link></p>}
      <p className="muted">{[user.phone, user.email].filter(Boolean).join(" · ")}</p>
      {error ? <ErrorBox error={error} /> : null}

      <section className="section">
        <h2>{t('contacts')}</h2>
        <p className="muted" style={{ margin: '.3rem 0 .8rem' }}>Up to 5 people who hear from us if you miss a check-in or press SOS. Add an email so we can reach them.</p>
        {contacts === null ? <Loading lines={2} /> : contacts.length > 0 && (
          <ul className="list">{contacts.map((c) => (
            <li key={c.id}><div className="grow"><span className="k">{c.name}</span><br /><span className="small muted">{[c.phone, c.email].filter(Boolean).join(' · ')}</span></div>
              <button className="linkbtn" onClick={() => del(c.id)}>Remove</button></li>))}</ul>
        )}
        <form onSubmit={add} className="panel" style={{ marginTop: '.8rem', display: 'grid', gap: '.7rem' }}>
          <label className="field"><span>Name</span><input type="text" required maxLength={120} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></label>
          <label className="field"><span>Phone</span><input type="tel" maxLength={32} value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} /></label>
          <label className="field"><span>Email</span><input type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></label>
          <div><button className="btn primary" type="submit">Add contact</button></div>
        </form>
      </section>

      <section className="section">
        <h2>{t('notifications')}</h2>
        <p className="muted" style={{ margin: '.3rem 0 .8rem' }}>Get a notification when an official warning covers one of your trips.</p>
        <button className="btn" onClick={async () => {
          const r = await subscribePush().catch(() => 'unsupported' as const)
          setPush(r === 'ok' ? 'Notifications are on.' : r === 'denied' ? 'Notifications are blocked in your browser settings.' : 'This browser cannot receive notifications.')
          if (r === 'ok') api('/api/push/test', { method: 'POST' }).catch(() => undefined)
        }}>Turn on notifications</button>
        {push && <p className="hint" style={{ marginTop: '.5rem' }}>{push}</p>}
      </section>

      <SentMessages />
      <MyReports />

      <Prefs lang={lang} setLang={setLang} lite={lite} setLite={setLite} />

      <section className="section">
        <div className="actions"><button className="btn" onClick={async () => { await signOut(); nav('/') }}>{t('sign_out')}</button>
          <button className="linkbtn" onClick={deleteAccount}>{t('delete_account')}</button></div>
      </section>
    </Page>
  )
}

function Prefs({ lang, setLang, lite, setLite }: { lang: string; setLang: (l: 'en' | 'hi') => void; lite: boolean; setLite: (v: boolean) => void }) {
  const { t, themePref, setThemePref } = useApp()
  return (
    <section className="section">
      <h2>{t('settings')}</h2>
      <div className="panel" style={{ display: 'grid', gap: '1rem', marginTop: '.6rem' }}>
        <div className="field"><span>{t('language')}</span>
          <div className="seg"><button aria-pressed={lang === 'en'} onClick={() => setLang('en')}>English</button><button aria-pressed={lang === 'hi'} onClick={() => setLang('hi')}>हिंदी</button></div></div>
        <div className="field"><span id="theme-label">{t('theme')}</span>
          <div className="seg" role="group" aria-labelledby="theme-label">
            {(['system', 'light', 'dark'] as const).map((p) => (
              <button key={p} aria-pressed={themePref === p} onClick={() => setThemePref(p)}>{t(`theme_${p}` as const)}</button>
            ))}
          </div>
          <span className="hint">{t('theme_hint')}</span></div>
        <label style={{ display: 'flex', gap: '.6rem', alignItems: 'flex-start' }}>
          <input type="checkbox" checked={lite} onChange={(e) => setLite(e.target.checked)} style={{ width: '1.2rem', height: '1.2rem', marginTop: '.25rem' }} />
          <span><b>{t('battery_light')}</b><br /><span className="small muted">{t('battery_light_hint')}</span></span>
        </label>
      </div>
    </section>
  )
}

const PURPOSE: Record<string, string> = {
  sos: 'SOS', checkin_reminder: 'Check-in reminder to you', checkin_overdue: 'Missed check-in, to your contact',
  checkin_safe: 'Safe check-in, to your contact', trip_warning: 'Warning for your trip', push_test: 'Test notification',
}
const STATUS_KEY = { sent: 'nl_sent', accepted: 'nl_accepted', failed: 'nl_failed', not_sent: 'nl_not_sent', no_device: 'nl_no_device' } as const

function SentMessages() {
  const { t } = useApp()
  const [items, setItems] = useState<SentMessage[] | null>(null)
  useEffect(() => { api<{ items: SentMessage[] }>('/api/notifications').then((r) => setItems(r.items)).catch(() => setItems([])) }, [])
  return (
    <section className="section">
      <h2>{t('nl_title')}</h2>
      <p className="muted small" style={{ margin: '.3rem 0 .8rem' }}>{t('nl_intro')}</p>
      {items === null ? <Loading lines={2} /> : items.length === 0 ? <p className="muted">{t('nl_none')}</p> : (
        <ul className="list">{items.slice(0, 20).map((n) => (
          <li key={n.id}><div className="grow">
            <span className="k">{PURPOSE[n.purpose] ?? n.purpose}</span> <span className="small muted">· {n.channel} · {n.to}</span><br />
            <span className="small">{fmtDateTime(n.created)} · <b className={`nl-${n.status}`}>{t(STATUS_KEY[n.status] ?? 'nl_failed')}</b></span>
          </div></li>
        ))}</ul>
      )}
    </section>
  )
}

const REPORT_STATUS = { pending: 'rp_st_pending', approved: 'rp_st_approved', rejected: 'rp_st_rejected', resolved: 'rp_st_resolved' } as const

function MyReports() {
  const { t } = useApp()
  const [items, setItems] = useState<TravellerReport[] | null>(null)
  useEffect(() => { api<{ reports: TravellerReport[] }>('/api/reports/mine').then((r) => setItems(r.reports)).catch(() => setItems([])) }, [])
  if (!items || !items.length) return null
  return (
    <section className="section">
      <h2>{t('rp_mine')}</h2>
      <ul className="list" style={{ marginTop: '.6rem' }}>{items.map((r) => (
        <li key={r.id}><div className="grow"><span className="k">{r.kind_label}</span> <span className="small muted">· {fmtDateTime(r.created)}</span><br />
          <span className="small">{t(REPORT_STATUS[r.status])}{r.reason ? `: ${r.reason}` : ''}</span></div></li>))}</ul>
    </section>
  )
}
