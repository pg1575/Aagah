// Emergency screen. Works offline once visited: the numbers are built in, location comes from the phone.
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type Contact, type HelpPoint } from '../lib/api'
import { useApp } from '../lib/app'
import { HELP_LABEL } from '../lib/format'
import { BottomNav, TopBar } from '../components/Layout'
import { IconPhone, IconPin } from '../components/icons'

const NUMBERS = [
  ['112', 'All emergencies (police, fire, ambulance)'], ['108', 'Ambulance (most states)'], ['100', 'Police'], ['101', 'Fire'],
  ['1091', 'Women helpline'], ['1098', 'Childline'], ['1077', 'District disaster control room'], ['1363', 'Tourist helpline, 24x7'],
]

type Pos = { lat: number; lon: number; acc: number; at: number; stale?: boolean }
const LAST = 'aagah.lastpos'
function readLast(): Pos | null { try { const p = JSON.parse(localStorage.getItem(LAST) || 'null'); return p && typeof p.lat === 'number' ? { ...p, stale: true } : null } catch { return null } }
const ago = (t: number) => { const m = Math.round((Date.now() - t) / 60000); return m < 1 ? 'just now' : m < 60 ? `${m} min ago` : m < 1440 ? `${Math.round(m / 60)} h ago` : `${Math.round(m / 1440)} days ago` }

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
    if (!navigator.geolocation) { setPosErr('This phone cannot share its location.'); setPos(last); return }
    setPosErr(null)
    navigator.geolocation.getCurrentPosition(
      (p) => {
        const fresh = { lat: p.coords.latitude, lon: p.coords.longitude, acc: p.coords.accuracy, at: p.timestamp || Date.now() }
        setPos(fresh)
        try { localStorage.setItem(LAST, JSON.stringify(fresh)) } catch { /* storage full or blocked */ }
      },
      (e) => {
        setPosErr(e.code === 1 ? 'Location permission is off for Aagah. Turn it on in your browser or phone settings to share where you are.'
          : e.code === 3 ? 'Your phone could not get a location fix in time (no clear sky or weak GPS).' : 'Your phone could not find its location.')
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
    try { await navigator.clipboard.writeText(text); setCopied(true) } catch { setCopied(false); window.prompt('Copy this message:', text) }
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
      setSent(ok === 0 ? 'The emails could not be sent. Call your contacts or 112 directly.'
        : `Email handed to the mail service for ${ok} of ${r.contacts} contact${r.contacts === 1 ? '' : 's'}. That does not mean they have seen it: call them too.`
          + (r.failed ? ` ${r.failed} could not be sent.` : '') + (r.logged_only ? ' (Test server: no mail service is set up, so nothing actually left Aagah.)' : ''))
    } catch (e) { setSent(e instanceof Error ? `${e.message} Call your contacts or 112 directly.` : 'Could not send. Call your contacts or 112 directly.') }
  }
  async function allOk() {
    try { await api('/api/sos/ok', { method: 'POST' }); setSent('We emailed your contacts that you are OK.'); setSosSent(false) }
    catch { setSent('Could not send the follow-up. Call your contacts to tell them you are OK.') }
  }

  return (
    <div className="sos-page">
      <TopBar />
      <main>
        <h1 style={{ color: '#fff' }}>{t('sos_title')}</h1>
        <a className="sos-call" href="tel:112" aria-label="Call 112: opens your phone's dialler">112<small>{t('call_112')}</small></a>
        <p className="small" style={{ color: '#fff', textAlign: 'center', margin: '-.4rem 0 1rem' }}>Opens your phone’s dialler. Aagah does not call for you.</p>
        {!online && <p className="alert-box soft" role="status">You are offline. Calls to 112 and SMS still work if you have mobile signal; sharing and email need data.</p>}
        <div style={{ display: 'grid', gap: '.7rem' }}>
          <button className="btn primary" onClick={shareLocation}><IconPin /> {t('share_location')}</button>
          <a className="btn" href={`sms:?&body=${encodeURIComponent(text)}`}>Send {pos ? 'location' : 'a message'} by SMS</a>
          <button className="btn" onClick={copy}>{copied ? 'Copied' : 'Copy emergency message'}</button>
          {user && contacts.some((c) => c.email) && (confirming
            ? <div className="panel" role="alertdialog" aria-label="Confirm SOS email">
                <p style={{ color: 'var(--ink)' }}>Email all your emergency contacts that you may need help, with your location?</p>
                <div className="actions"><button className="btn primary" onClick={emailContacts}>Yes, send SOS email</button><button className="btn" onClick={() => setConfirming(false)}>Cancel</button></div>
              </div>
            : <button className="btn" onClick={() => setConfirming(true)}>Email my emergency contacts</button>)}
          {sent && <p role="status" style={{ color: '#fff' }}>{sent}</p>}
          {sosSent && <button className="btn" onClick={allOk}>I’m OK now: tell my contacts</button>}
        </div>
        <p className="muted small" style={{ marginTop: '.6rem' }} role="status">
          {pos ? <>{pos.stale ? `Last known location from ${when} IST (${ago(pos.at)}): ` : 'Your location: '}{pos.lat.toFixed(5)}, {pos.lon.toFixed(5)}, accurate to about {pos.acc >= 1000 ? `${(pos.acc / 1000).toFixed(1)} km` : `${Math.round(pos.acc)} m`}.
            {pos.acc > 500 && ' This is approximate: say a landmark when you call.'}</> : null}
          {posErr && <> {posErr} <button className="linkbtn" onClick={locate}>Try again</button></>}
          {!pos && !posErr && 'Finding your location…'}
        </p>

        {contacts.length > 0 && (
          <section style={{ marginTop: '1.5rem' }}>
            <h2 style={{ color: '#fff' }}>{t('contacts')}</h2>
            <ul className="list" style={{ marginTop: '.6rem' }}>{contacts.map((c) => (
              <li key={c.id}><div className="grow"><span className="k">{c.name}</span></div>
                {c.phone && <a className="btn small" style={{ width: 'auto' }} href={`tel:${c.phone}`}><IconPhone size={18} /> Call</a>}</li>))}</ul>
          </section>
        )}

        <section style={{ marginTop: '1.5rem' }}>
          <h2 style={{ color: '#fff' }}>{t('nearest_help')}</h2>
          {pos && (
            <div className="chips" style={{ margin: '.6rem 0' }}>
              <a className="chip" href={`https://www.google.com/maps/search/hospital/@${pos.lat},${pos.lon},14z`} target="_blank" rel="noreferrer">Hospitals near me</a>
              <a className="chip" href={`https://www.google.com/maps/search/police+station/@${pos.lat},${pos.lon},14z`} target="_blank" rel="noreferrer">Police near me</a>
            </div>
          )}
          {help && help.length > 0 && <p className="small muted">From OpenStreetMap and Wikidata, not checked by Aagah: a place may be closed or not offer emergency care. Call ahead if you can.</p>}
          {help && help.length > 0 && (
            <ul className="list">{help.map((h) => (
              <li key={h.id}><div className="grow"><span className="k">{h.name}</span><br /><span className="small muted">{HELP_LABEL[h.kind]}, {h.distance_km} km</span></div>
                <a className="small" href={`https://www.google.com/maps/dir/?api=1&destination=${h.lat},${h.lon}`} target="_blank" rel="noreferrer">Directions</a></li>))}</ul>
          )}
        </section>

        <section style={{ marginTop: '1.5rem' }}>
          <h2 style={{ color: '#fff' }}>{t('emergency_numbers')}</h2>
          <ul className="list" style={{ marginTop: '.6rem' }}>{NUMBERS.map(([n, label]) => (
            <li key={n}><div className="grow"><span className="k">{label}</span></div><a className="btn small" style={{ width: 'auto' }} href={`tel:${n}`}>{n}</a></li>))}</ul>
        </section>
        {!user && <p className="muted small" style={{ marginTop: '1rem' }}><Link to="/signin?next=/account">Sign in</Link> to add emergency contacts and check-ins.</p>}
      </main>
      <BottomNav />
    </div>
  )
}
