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

export default function Sos() {
  const { t, user } = useApp()
  const [pos, setPos] = useState<{ lat: number; lon: number; acc: number } | null>(null)
  const [posErr, setPosErr] = useState<string | null>(null)
  const [help, setHelp] = useState<HelpPoint[] | null>(null)
  const [contacts, setContacts] = useState<Contact[]>([])
  const [sent, setSent] = useState<string | null>(null)

  useEffect(() => { document.title = 'SOS · Aagah' }, [])
  useEffect(() => {
    if (!navigator.geolocation) { setPosErr('This phone cannot share its location.'); return }
    navigator.geolocation.getCurrentPosition(
      (p) => setPos({ lat: p.coords.latitude, lon: p.coords.longitude, acc: p.coords.accuracy }),
      () => setPosErr('Location is off. Turn it on to share where you are.'), { enableHighAccuracy: true, timeout: 10000 })
  }, [])
  useEffect(() => {
    if (pos) api<{ help: HelpPoint[] }>(`/api/help-near?lat=${pos.lat}&lon=${pos.lon}&mix=1`).then((r) => setHelp(r.help)).catch(() => setHelp([]))
  }, [pos])
  useEffect(() => { if (user) api<{ contacts: Contact[] }>('/api/contacts').then((r) => setContacts(r.contacts)).catch(() => undefined) }, [user])

  const mapLink = pos ? `https://maps.google.com/?q=${pos.lat.toFixed(5)},${pos.lon.toFixed(5)}` : ''
  const text = pos ? `I need help. My location: ${mapLink} (accuracy about ${Math.round(pos.acc)} m). Sent from Aagah.` : 'I need help. Sent from Aagah.'

  async function shareLocation() {
    if (navigator.share) { try { await navigator.share({ title: 'My location', text }); return } catch { /* cancelled */ } }
    window.location.href = `https://wa.me/?text=${encodeURIComponent(text)}`
  }
  async function emailContacts() {
    try {
      const r = await api<{ sent: number }>('/api/sos', { method: 'POST', json: { lat: pos?.lat ?? null, lon: pos?.lon ?? null } })
      setSent(`Emailed ${r.sent} contact${r.sent === 1 ? '' : 's'} with your location.`)
    } catch (e) { setSent(e instanceof Error ? e.message : 'Could not send.') }
  }

  return (
    <div className="sos-page">
      <TopBar />
      <main>
        <h1 style={{ color: '#fff' }}>{t('sos_title')}</h1>
        <a className="sos-call" href="tel:112" aria-label="Call 112">112<small>{t('call_112')}</small></a>
        <div style={{ display: 'grid', gap: '.7rem' }}>
          <button className="btn primary" onClick={shareLocation}><IconPin /> {t('share_location')}</button>
          {pos && <a className="btn" href={`sms:?&body=${encodeURIComponent(text)}`}>Send location by SMS</a>}
          {user && contacts.some((c) => c.email) && <button className="btn" onClick={emailContacts}>Email my emergency contacts</button>}
          {sent && <p role="status">{sent}</p>}
        </div>
        <p className="muted small" style={{ marginTop: '.6rem' }}>
          {pos ? `Your location: ${pos.lat.toFixed(5)}, ${pos.lon.toFixed(5)} (about ${Math.round(pos.acc)} m).` : posErr ?? 'Finding your location…'}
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
