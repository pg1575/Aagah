import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, type CheckIn, type Contact, type Trip as TripT } from '../lib/api'
import { useApp } from '../lib/app'
import { fmtDateTime } from '../lib/format'
import { ErrorBox, Loading, Page } from '../components/Layout'
import { DaysView, Overview, PackingView, PlanHeader, PlanTabs, RouteView } from '../components/PlanView'
import { cacheUrls } from '../lib/offline'
import { AskTrip } from '../components/AiBits'

type TabKey = 'overview' | 'days' | 'route' | 'packing' | 'safety' | 'share'

export default function Trip() {
  const { id } = useParams()
  const { user, loading } = useApp()
  const nav = useNavigate()
  const [trip, setTrip] = useState<TripT | null>(null)
  const [error, setError] = useState<unknown>(null)
  const [tab, setTab] = useState<TabKey>('overview')
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState<string | null>(null)

  const load = useCallback(() => {
    api<TripT>(`/api/trips/${id}`).then(setTrip).catch(setError)
  }, [id])
  useEffect(() => { if (user) load() }, [user, load])

  if (loading) return <Page><Loading /></Page>
  if (!user) return <Page narrow><p>Sign in to see this trip.</p><div className="actions"><Link className="btn primary" to={`/signin?next=/trips/${id}`}>Sign in</Link></div></Page>
  if (error) return <Page><ErrorBox error={error} retry={load} /></Page>
  if (!trip) return <Page><Loading lines={6} /></Page>

  async function refresh() {
    setBusy(true); setNotice(null)
    try {
      const t = await api<TripT>(`/api/trips/${id}/refresh`, { method: 'POST' })
      setTrip(t)
      if (!t.proposal) setNotice(t.changes?.length ? `Updated: ${t.changes.join(' ')}` : 'Updated with the latest forecast and warnings. Nothing important changed.')
    } catch (e) { setError(e) } finally { setBusy(false) }
  }
  async function decide(accept: boolean) {
    setBusy(true)
    try {
      setTrip(await api<TripT>(accept ? `/api/trips/${id}/proposal/accept` : `/api/trips/${id}/proposal`, { method: accept ? 'POST' : 'DELETE' }))
      setNotice(accept ? 'Your plan now uses the new itinerary. The previous version is kept.' : 'Kept your current itinerary.')
    } catch (e) { setError(e) } finally { setBusy(false) }
  }
  async function remove() {
    if (!window.confirm('Delete this trip? This cannot be undone.')) return
    await api(`/api/trips/${id}`, { method: 'DELETE' })
    nav('/trips')
  }

  return (
    <Page title={trip.title}>
      <PlanHeader plan={trip.plan} extra={
        <div className="actions">
          <button className="btn" onClick={refresh} disabled={busy}>{busy ? 'Refreshing…' : 'Refresh forecast and warnings'}</button>
          <button className="linkbtn" onClick={remove}>Delete trip</button>
        </div>} />
      {notice && <p className="alert-box ok" role="status" style={{ marginTop: '1rem' }}>{notice}</p>}
      {trip.proposal && (
        <section className="panel proposal" style={{ marginTop: '1rem' }} aria-label="Suggested changes to your itinerary">
          <h2>Suggested changes to your itinerary</h2>
          <p className="muted small">Conditions changed since you saved this trip. Nothing changes until you accept.</p>
          <ul style={{ margin: '.5rem 0 0', paddingLeft: '1.1rem' }}>{trip.proposal.changes.map((c) => <li key={c}>{c}</li>)}</ul>
          <div className="actions">
            <button className="btn primary" disabled={busy} onClick={() => decide(true)}>Use the new itinerary</button>
            <button className="btn" disabled={busy} onClick={() => decide(false)}>Keep my current plan</button>
          </div>
        </section>
      )}
      {trip.alerts.length > 0 && (
        <div className="alert-box soft" style={{ marginTop: '1rem' }}>
          <b>Warnings sent for this trip</b>
          <ul style={{ margin: '.3rem 0 0', paddingLeft: '1.1rem' }}>{trip.alerts.slice(0, 5).map((a) => <li key={a.id + a.created}>{a.headline} <span className="small muted">({fmtDateTime(a.created)})</span></li>)}</ul>
        </div>
      )}
      <PlanTabs tab={tab} setTab={setTab} extra={[['safety', 'Safety'], ['share', 'Share with family']]} />
      {tab === 'overview' && <><Overview plan={trip.plan} /><AskTrip plan={trip.plan} /></>}
      {tab === 'days' && <DaysView plan={trip.plan} />}
      {tab === 'route' && <RouteView plan={trip.plan} />}
      {tab === 'packing' && <PackingView plan={trip.plan} tripId={trip.id} />}
      {tab === 'safety' && <SafetyTab trip={trip} />}
      {tab === 'share' && <ShareTab trip={trip} onChange={load} />}
    </Page>
  )
}

function SafetyTab({ trip }: { trip: TripT }) {
  const [contacts, setContacts] = useState<Contact[] | null>(null)
  const [checkins, setCheckins] = useState<CheckIn[]>([])
  const [hours, setHours] = useState(6)
  const [grace, setGrace] = useState(30)
  const [note, setNote] = useState('')
  const [msg, setMsg] = useState<string | null>(null)
  const [err, setErr] = useState<unknown>(null)
  const [offline, setOffline] = useState<string | null>(null)

  const load = useCallback(() => {
    api<{ contacts: Contact[] }>('/api/contacts').then((r) => setContacts(r.contacts)).catch(setErr)
    api<{ checkins: CheckIn[] }>('/api/checkins').then((r) => setCheckins(r.checkins.filter((c) => c.trip_id === trip.id))).catch(() => undefined)
  }, [trip.id])
  useEffect(load, [load])
  const open = checkins.find((c) => c.status === 'open' || c.status === 'due' || c.status === 'alerted')

  async function start() {
    setErr(null)
    const pos = await new Promise<GeolocationPosition | null>((res) => navigator.geolocation
      ? navigator.geolocation.getCurrentPosition(res, () => res(null), { timeout: 6000 }) : res(null))
    try {
      await api('/api/checkins', { method: 'POST', json: { hours, grace_minutes: grace, note, trip_id: trip.id, lat: pos?.coords.latitude ?? null, lon: pos?.coords.longitude ?? null } })
      setMsg(`Check-in set. When it is due we remind you on this phone; if you still have not checked in ${grace ? `${grace} minutes later` : 'by then'}, we email your contacts that you missed a check-in.`)
      load()
    } catch (e) { setErr(e) }
  }
  async function done(id: number) {
    const r = await api<CheckIn & { told_contacts?: Record<string, number> }>(`/api/checkins/${id}/done`, { method: 'POST' })
    setMsg(r.told_contacts ? 'Checked in. We have emailed your contacts that you are OK; call them too, as email can be slow.'
      : 'Checked in. Your contacts will not be told anything.')
    load()
  }
  async function saveOffline() {
    const d = trip.plan.destination
    const urls = [`/api/trips/${trip.id}`, `/api/emergency`, `/api/contacts`, `/api/help-near?lat=${d.lat}&lon=${d.lon}&limit=20`,
      d.place_id ? `/api/place/${d.place_id}` : `/api/destination/${d.pin}`, '/sos', `/trips/${trip.id}`]
    const r = await cacheUrls(urls)
    setOffline(r ? `Saved ${r.ok} of ${r.total} items on this phone. The trip, emergency numbers and nearby help open without a signal.` : 'Offline saving needs the installed app or a supported browser.')
  }

  return (
    <div style={{ display: 'grid', gap: '1.5rem' }}>
      {err ? <ErrorBox error={err} /> : null}
      {msg && <p className="alert-box ok" role="status">{msg}</p>}
      <section>
        <h2>Check-in</h2>
        <p className="muted" style={{ margin: '.3rem 0 .8rem' }}>Going somewhere remote? Set a time to check in. If you miss it, we remind you, then email your emergency contacts that you missed a check-in, with your trip and the location you shared when you started. A missed check-in is not treated as an SOS.</p>
        {open ? (
          <div className="panel">
            <p><b>{open.status === 'alerted' ? 'You missed your check-in, and we have emailed your contacts.'
              : open.status === 'due' ? 'Your check-in is due now.' : 'Check-in running.'}</b>{' '}
              Due by {fmtDateTime(open.due)} IST.{open.status !== 'alerted' ? ` If you have not checked in by ${fmtDateTime(open.escalate_at)} IST, we email your contacts.` : ''}</p>
            {open.note && <p className="muted small">{open.note}</p>}
            <div className="actions"><button className="btn primary" onClick={() => done(open.id)}>I’m safe: check in now</button></div>
          </div>
        ) : contacts && contacts.length === 0 ? (
          <p className="alert-box soft">Add an emergency contact first, in <Link to="/account">your account</Link>.</p>
        ) : (
          <div className="panel" style={{ display: 'grid', gap: '.8rem' }}>
            <label className="field"><span>Check in within</span>
              <select value={hours} onChange={(e) => setHours(Number(e.target.value))}>
                {[2, 4, 6, 8, 12, 24, 48].map((h) => <option key={h} value={h}>{h} hours</option>)}
              </select></label>
            <label className="field"><span>Then wait before telling contacts</span>
              <select value={grace} onChange={(e) => setGrace(Number(e.target.value))}>
                {[0, 15, 30, 60, 120].map((m) => <option key={m} value={m}>{m ? `${m} minutes (we remind you first)` : 'Tell them straight away'}</option>)}
              </select></label>
            <label className="field"><span>Note for your contacts (optional)</span>
              <input type="text" value={note} maxLength={300} placeholder="e.g. Trek to Bhrigu Lake with a local guide" onChange={(e) => setNote(e.target.value)} /></label>
            <div><button className="btn primary" onClick={start}>Start check-in</button></div>
          </div>
        )}
      </section>
      <section>
        <h2>Emergency contacts</h2>
        {contacts === null ? <Loading lines={2} /> : contacts.length === 0 ? <p className="muted">None yet.</p> : (
          <ul className="list" style={{ marginTop: '.6rem' }}>{contacts.map((c) => <li key={c.id}><div className="grow"><span className="k">{c.name}</span><br /><span className="small muted">{[c.phone, c.email].filter(Boolean).join(' · ')}</span></div>
            {c.phone && <a className="btn small" href={`tel:${c.phone}`}>Call</a>}</li>)}</ul>
        )}
        <p style={{ marginTop: '.6rem' }}><Link to="/account">Manage contacts</Link> · <Link to="/sos">Open SOS</Link></p>
      </section>
      <section>
        <h2>Offline trip pack</h2>
        <p className="muted" style={{ margin: '.3rem 0 .8rem' }}>Saves this trip, emergency numbers, your contacts and help near {trip.plan.destination.name} on this phone, for places without a signal.</p>
        <button className="btn" onClick={saveOffline}>Save for offline use</button>
        {offline && <p className="hint" style={{ marginTop: '.5rem' }}>{offline}</p>}
      </section>
    </div>
  )
}

function ShareTab({ trip, onChange }: { trip: TripT; onChange: () => void }) {
  const [copied, setCopied] = useState(false)
  const [hours, setHours] = useState<string>('')
  const url = trip.share_token ? `${window.location.origin}/t/${trip.share_token}` : null
  async function share() { await api(`/api/trips/${trip.id}/share`, { method: 'POST', json: { hours: hours ? Number(hours) : null } }); onChange() }
  async function stop() { await api(`/api/trips/${trip.id}/share`, { method: 'DELETE' }); onChange() }
  const expiry = (
    <label className="field"><span>Link works for</span>
      <select value={hours} onChange={(e) => setHours(e.target.value)}>
        <option value="">Until 2 days after the trip</option><option value="24">24 hours</option><option value="72">3 days</option><option value="168">7 days</option>
      </select></label>
  )
  return (
    <div style={{ maxWidth: '40rem' }}>
      <p className="muted">Family can see your plan, the warnings in force at your destination and whether you have checked in. They cannot see your contacts, your live location or change anything. Every link expires, and you can stop it at any time.</p>
      {url ? (
        <div className="panel" style={{ marginTop: '1rem', display: 'grid', gap: '.7rem' }}>
          <input type="text" readOnly value={url} onFocus={(e) => e.currentTarget.select()} aria-label="Family link" />
          {trip.share_expires && <p className="small muted">Works until {fmtDateTime(trip.share_expires)} IST.</p>}
          <div className="actions" style={{ marginTop: 0 }}>
            <button className="btn primary" onClick={async () => { try { await navigator.clipboard.writeText(url); setCopied(true) } catch { setCopied(false) } }}>{copied ? 'Copied' : 'Copy link'}</button>
            <a className="btn" href={`https://wa.me/?text=${encodeURIComponent(`My trip plan on Aagah: ${trip.title}. ${url}`)}`} target="_blank" rel="noreferrer">Send on WhatsApp</a>
            <button className="linkbtn" onClick={stop}>Stop sharing now</button>
          </div>
          <div style={{ display: 'flex', gap: '.6rem', alignItems: 'end', flexWrap: 'wrap' }}>{expiry}<button className="btn small" onClick={share}>Change how long</button></div>
        </div>
      ) : <div className="panel" style={{ marginTop: '1rem', display: 'grid', gap: '.7rem' }}>{expiry}<div><button className="btn primary" onClick={share}>Create a family link</button></div></div>}
    </div>
  )
}
