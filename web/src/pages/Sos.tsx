// Emergency screen. Works offline once visited: the numbers are built in, location comes from the phone.
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type Contact, type HelpPoint } from '../lib/api'
import { useApp } from '../lib/app'
import { HELP_LABEL, fmtDateTime } from '../lib/format'
import { BottomNav, TopBar } from '../components/Layout'
import { IconPhone, IconPin } from '../components/icons'

const NUMBERS = [
  ['112', 'All emergencies (police, fire, ambulance)'], ['108', 'Ambulance (most states)'], ['100', 'Police'], ['101', 'Fire'],
  ['1091', 'Women helpline'], ['1098', 'Childline'], ['1077', 'District disaster control room'], ['1363', 'Tourist helpline, 24x7'],
]

export default function Sos() {
  const { t, user } = useApp()
  type Pos = { lat: number; lon: number; acc: number; at: string }
  const [pos, setPos] = useState<Pos | null>(null)
  // the last position this phone found, kept on the phone only, for when GPS cannot get a fix now
  const [last] = useState<Pos | null>(() => { try { return JSON.parse(localStorage.getItem('aagah.lastpos') ?? 'null') } catch { return null } })
  const [copied, setCopied] = useState(false)
  const [locating, setLocating] = useState(false)
  const where = pos ?? last
  const [posErr, setPosErr] = useState<string | null>(null)
  const [help, setHelp] = useState<HelpPoint[] | null>(null)
  const [contacts, setContacts] = useState<Contact[]>([])
  const [sent, setSent] = useState<string | null>(null)

  useEffect(() => { document.title = 'SOS · Aagah' }, [])
  function locate() {
    if (!navigator.geolocation) { setPosErr('This phone cannot share its location.'); return }
    setLocating(true); setPosErr(null)
    navigator.geolocation.getCurrentPosition(
      (p) => {
        const next = { lat: p.coords.latitude, lon: p.coords.longitude, acc: p.coords.accuracy, at: new Date(p.timestamp || Date.now()).toISOString() }
        setPos(next); setLocating(false)
        try { localStorage.setItem('aagah.lastpos', JSON.stringify(next)) } catch { /* private mode */ }
      },
      () => { setPosErr('Location is off or not found. Turn it on to share where you are.'); setLocating(false) },
      { enableHighAccuracy: true, timeout: 12000, maximumAge: 60000 })
  }
  useEffect(locate, [])
  useEffect(() => {
    if (where) api<{ help: HelpPoint[] }>(`/api/help-near?lat=${where.lat}&lon=${where.lon}&mix=1`).then((r) => setHelp(r.help)).catch(() => setHelp([]))
  }, [where?.lat, where?.lon])  // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (user) api<{ contacts: Contact[] }>('/api/contacts').then((r) => setContacts(r.contacts)).catch(() => undefined) }, [user])

  const mapLink = where ? `https://maps.google.com/?q=${where.lat.toFixed(5)},${where.lon.toFixed(5)}` : ''
  const stamp = where ? new Date(where.at).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit', timeZone: 'Asia/Kolkata' }) : ''
  const text = where
    ? `I need help. ${pos ? 'My location' : 'My last known location'}: ${mapLink} (within about ${Math.round(where.acc)} m, at ${stamp} IST). Sent from Aagah.`
    : 'I need help. I could not get my location. Sent from Aagah.'

  async function shareLocation() {
    if (navigator.share) { try { await navigator.share({ title: 'My location', text }); return } catch { /* cancelled */ } }
    window.location.href = `https://wa.me/?text=${encodeURIComponent(text)}`
  }
  async function emailContacts() {
    try {
      const r = await api<{ sent: number; attempted: number; not_sent: number; failed: number }>('/api/sos', { method: 'POST', json: { lat: where?.lat ?? null, lon: where?.lon ?? null, note: pos ? '' : where ? `Last known location from ${stamp} IST; it may be out of date.` : '' } })
      setSent(r.not_sent === r.attempted ? t('sos_email_not_set') : t('sos_email_sent', { n: r.sent, total: r.attempted }))
    } catch (e) { setSent(e instanceof Error ? e.message : 'Could not send.') }
  }

  return (
    <div className="sos-page">
      <TopBar />
      <main>
        <h1 style={{ color: '#fff' }}>{t('sos_title')}</h1>
        <a className="sos-call" href="tel:112" aria-label="Call 112">112<small>{t('call_112')}</small></a>
        <p className="small" style={{ margin: '-.4rem 0 .9rem', opacity: .85 }}>{t('sos_dialler')}</p>
        <div style={{ display: 'grid', gap: '.7rem' }}>
          <button className="btn primary" onClick={shareLocation}><IconPin /> {t('share_location')}</button>
          <a className="btn" href={`sms:?&body=${encodeURIComponent(text)}`}>Send location by SMS</a>
          <p className="small" style={{ margin: '-.3rem 0 0', opacity: .85 }}>{t('sos_sms_note')}</p>
          <label className="field"><span>{t('sos_msg_label')}</span>
            <textarea readOnly value={text} rows={3} onFocus={(e) => e.currentTarget.select()} /></label>
          <button className="btn" onClick={async () => { try { await navigator.clipboard.writeText(text); setCopied(true) } catch { setCopied(false) } }}>{t('sos_copy')}</button>
          {copied && <p role="status" className="small">{t('sos_copied')}</p>}
          {user && contacts.some((c) => c.email) && <button className="btn" onClick={emailContacts}>Email my emergency contacts</button>}
          {sent && <p role="status">{sent}</p>}
        </div>
        <p className="muted small" style={{ marginTop: '.6rem' }}>
          {pos ? t('sos_loc_now', { lat: pos.lat.toFixed(5), lon: pos.lon.toFixed(5), acc: Math.round(pos.acc), when: fmtDateTime(pos.at) })
            : last ? `${locating ? 'Finding your location… ' : ''}${t('sos_loc_last', { lat: last.lat.toFixed(5), lon: last.lon.toFixed(5), when: fmtDateTime(last.at) })}`
              : locating ? 'Finding your location…'
                : posErr ?? 'Finding your location…'}
        </p>
        {!pos && !locating && <button className="btn small" style={{ width: 'auto' }} onClick={locate}>{t('sos_refresh')}</button>}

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
          {where && (
            <div className="chips" style={{ margin: '.6rem 0' }}>
              <a className="chip" href={`https://www.google.com/maps/search/hospital/@${where.lat},${where.lon},14z`} target="_blank" rel="noreferrer">Hospitals near me</a>
              <a className="chip" href={`https://www.google.com/maps/search/police+station/@${where.lat},${where.lon},14z`} target="_blank" rel="noreferrer">Police near me</a>
            </div>
          )}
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
