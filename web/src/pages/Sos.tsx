// Emergency screen. Works offline once visited: the numbers are built in, location comes from the phone.
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type Contact, type HelpPoint } from '../lib/api'
import { useApp } from '../lib/app'
import type { Key } from '../lib/strings'
import { BottomNav, TopBar } from '../components/Layout'
import { IconPhone, IconPin } from '../components/icons'
import { Facility } from '../components/Facility'

const NUMBERS = ['112', '108', '100', '101', '1091', '1098', '1077', '1363'] as const

type Pos = { lat: number; lon: number; acc: number; at: number; stale?: boolean }
const LAST = 'aagah.lastpos'
function readLast(): Pos | null { try { const p = JSON.parse(localStorage.getItem(LAST) || 'null'); return p && typeof p.lat === 'number' ? { ...p, stale: true } : null } catch { return null } }
const ago = (t: number, tr: (k: Key, v?: Record<string, string | number>) => string) => { const m = Math.round((Date.now() - t) / 60000); return m < 1 ? tr('ago_now') : m < 60 ? tr('ago_min', { n: m }) : m < 1440 ? tr('ago_h', { n: Math.round(m / 60) }) : tr('ago_days', { n: Math.round(m / 1440) }) }

export default function Sos() {
  const { t, user } = useApp()
  const [pos, setPos] = useState<Pos | null>(null)
  const [posErr, setPosErr] = useState<string | null>(null)
  const [help, setHelp] = useState<HelpPoint[] | null>(null)
  const [contacts, setContacts] = useState<Contact[]>([])
  const [sent, setSent] = useState<string | null>(null)
  const [confirming, setConfirming] = useState(false)
  const [sosSent, setSosSent] = useState(false)
  const [copied, setCopied] = useState(false)
  const [online, setOnline] = useState(navigator.onLine)

  useEffect(() => { document.title = 'SOS · Aagah' }, [])
  useEffect(() => {
    const on = () => setOnline(true), off = () => setOnline(false)
    window.addEventListener('online', on); window.addEventListener('offline', off)
    return () => { window.removeEventListener('online', on); window.removeEventListener('offline', off) }
  }, [])
  const locate = () => {
    const last = readLast()
    if (!navigator.geolocation) { setPosErr(t('sos_no_geo')); setPos(last); return }
    setPosErr(null)
    navigator.geolocation.getCurrentPosition(
      (p) => {
        const fresh = { lat: p.coords.latitude, lon: p.coords.longitude, acc: p.coords.accuracy, at: p.timestamp || Date.now() }
        setPos(fresh)
        try { localStorage.setItem(LAST, JSON.stringify(fresh)) } catch { /* storage full or blocked */ }
      },
      (e) => {
        setPosErr(e.code === 1 ? t('sos_perm_off')
          : e.code === 3 ? t('sos_timeout') : t('sos_no_fix'))
        setPos(last)
      }, { enableHighAccuracy: true, timeout: 12000, maximumAge: 60000 })
  }
  useEffect(locate, [])
  useEffect(() => {
    if (pos) api<{ help: HelpPoint[] }>(`/api/help-near?lat=${pos.lat}&lon=${pos.lon}&mix=1`).then((r) => setHelp(r.help)).catch(() => setHelp([]))
  }, [pos])
  useEffect(() => { if (user) api<{ contacts: Contact[] }>('/api/contacts').then((r) => setContacts(r.contacts)).catch(() => undefined) }, [user])

  const mapLink = pos ? `https://maps.google.com/?q=${pos.lat.toFixed(5)},${pos.lon.toFixed(5)}` : ''
  const when = pos ? new Date(pos.at).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit', timeZone: 'Asia/Kolkata' }) : ''
  const text = pos
    ? `I need help. ${pos.stale ? `My last known location (${when} IST)` : 'My location'}: ${mapLink} (accurate to about ${Math.round(pos.acc)} m). Coordinates ${pos.lat.toFixed(5)}, ${pos.lon.toFixed(5)}. Sent from Aagah.`
    : 'I need help. My phone could not find my location. Sent from Aagah.'
  async function copy() {
    try { await navigator.clipboard.writeText(text); setCopied(true) } catch { setCopied(false); window.prompt(t('sos_copy_prompt'), text) }
  }

  async function shareLocation() {
    if (navigator.share) { try { await navigator.share({ title: 'My location', text }); return } catch { /* cancelled */ } }
    window.location.href = `https://wa.me/?text=${encodeURIComponent(text)}`
  }
  async function emailContacts() {
    setConfirming(false)
    try {
      const r = await api<{ contacts: number; accepted: number; logged_only: number; failed: number }>('/api/sos', { method: 'POST',
        json: { lat: pos?.lat ?? null, lon: pos?.lon ?? null, accuracy_m: pos?.acc ?? null, located_at: pos ? new Date(pos.at).toISOString() : null } })
      const ok = r.accepted + r.logged_only
      setSosSent(ok > 0)
      setSent(ok === 0 ? t('sos_email_none')
        : t(r.contacts === 1 ? 'sos_email_ok_one' : 'sos_email_ok_many', { ok, n: r.contacts })
          + (r.failed ? ` ${t('sos_email_failed', { n: r.failed })}` : '') + (r.logged_only ? ` ${t('sos_email_test')}` : ''))
    } catch (e) { setSent(e instanceof Error ? `${e.message} ${t('sos_call_direct')}` : t('sos_could_not_send')) }
  }
  async function allOk() {
    try { await api('/api/sos/ok', { method: 'POST' }); setSent(t('sos_ok_sent')); setSosSent(false) }
    catch { setSent(t('sos_ok_failed')) }
  }

  return (
    <div className="sos-page">
      <TopBar />
      <main>
        <h1 style={{ color: '#fff' }}>{t('sos_title')}</h1>
        <a className="sos-call" href="tel:112" aria-label={t('sos_call_aria')}>112<small>{t('call_112')}</small></a>
        <p className="small" style={{ color: '#fff', textAlign: 'center', margin: '-.4rem 0 1rem' }}>{t('sos_dialler')}</p>
        {!online && <p className="alert-box soft" role="status">{t('sos_offline')}</p>}
        <div style={{ display: 'grid', gap: '.7rem' }}>
          <button className="btn primary" onClick={shareLocation}><IconPin /> {t('share_location')}</button>
          <a className="btn" href={`sms:?&body=${encodeURIComponent(text)}`}>{t(pos ? 'sos_sms_location' : 'sos_sms_message')}</a>
          <button className="btn" onClick={copy}>{copied ? t('copied') : t('sos_copy')}</button>
          {user && contacts.some((c) => c.email) && (confirming
            ? <div className="panel" role="alertdialog" aria-label={t('sos_confirm_aria')}>
                <p style={{ color: 'var(--ink)' }}>{t('sos_confirm_q')}</p>
                <div className="actions"><button className="btn primary" onClick={emailContacts}>{t('sos_confirm_yes')}</button><button className="btn" onClick={() => setConfirming(false)}>{t('cancel')}</button></div>
              </div>
            : <button className="btn" onClick={() => setConfirming(true)}>{t('sos_email_contacts')}</button>)}
          {sent && <p role="status" style={{ color: '#fff' }}>{sent}</p>}
          {sosSent && <button className="btn" onClick={allOk}>{t('sos_im_ok')}</button>}
        </div>
        <p className="muted small" style={{ marginTop: '.6rem' }} role="status">
          {pos ? <>{pos.stale ? t('sos_last_known', { when, ago: ago(pos.at, t) }) : t('sos_your_location')}{pos.lat.toFixed(5)}, {pos.lon.toFixed(5)}{t('sos_accuracy', { d: pos.acc >= 1000 ? `${(pos.acc / 1000).toFixed(1)} km` : `${Math.round(pos.acc)} m` })}
            {pos.acc > 500 && ` ${t('sos_approx')}`}</> : null}
          {posErr && <> {posErr} <button className="linkbtn" onClick={locate}>{t('retry')}</button></>}
          {!pos && !posErr && t('sos_finding')}
        </p>

        {contacts.length > 0 && (
          <section style={{ marginTop: '1.5rem' }}>
            <h2 style={{ color: '#fff' }}>{t('contacts')}</h2>
            <ul className="list" style={{ marginTop: '.6rem' }}>{contacts.map((c) => (
              <li key={c.id}><div className="grow"><span className="k">{c.name}</span></div>
                {c.phone && <a className="btn small" style={{ width: 'auto' }} href={`tel:${c.phone}`}><IconPhone size={18} /> {t('call')}</a>}</li>))}</ul>
          </section>
        )}

        <section style={{ marginTop: '1.5rem' }}>
          <h2 style={{ color: '#fff' }}>{t('nearest_help')}</h2>
          {pos && (
            <div className="chips" style={{ margin: '.6rem 0' }}>
              <a className="chip" href={`https://www.google.com/maps/search/hospital/@${pos.lat},${pos.lon},14z`} target="_blank" rel="noreferrer">{t('sos_hospitals')}</a>
              <a className="chip" href={`https://www.google.com/maps/search/police+station/@${pos.lat},${pos.lon},14z`} target="_blank" rel="noreferrer">{t('sos_police')}</a>
            </div>
          )}
          {help && help.length > 0 && <p className="small muted">{t('sos_help_note')}</p>}
          {help && help.length > 0 && (
            <ul className="list">{help.map((h) => <Facility key={h.id} h={h} dark />)}</ul>
          )}
        </section>

        <section style={{ marginTop: '1.5rem' }}>
          <h2 style={{ color: '#fff' }}>{t('emergency_numbers')}</h2>
          <ul className="list" style={{ marginTop: '.6rem' }}>{NUMBERS.map((n) => (
            <li key={n}><div className="grow"><span className="k">{t(`sos_n_${n}`)}</span></div><a className="btn small" style={{ width: 'auto' }} href={`tel:${n}`}>{n}</a></li>))}</ul>
        </section>
        {!user && <p className="muted small" style={{ marginTop: '1rem' }}><Link to="/signin?next=/account">{t('nav_signin')}</Link> {t('sos_signin_rest')}</p>}
      </main>
      <BottomNav />
    </div>
  )
}
