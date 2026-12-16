import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, type CheckIn, type Contact, type Trip as TripT } from '../lib/api'
import { useApp } from '../lib/app'
import { fmtDateTime } from '../lib/format'
import { ErrorBox, Loading, Page, useOnline } from '../components/Layout'
import { DaysView, Overview, PackingView, PlanHeader, PlanTabs, RouteView } from '../components/PlanView'
import { cacheUrls } from '../lib/offline'
import { AskTrip } from '../components/AiBits'

type TabKey = 'overview' | 'days' | 'route' | 'packing' | 'safety' | 'share'

export default function Trip() {
  const { id } = useParams()
  const { user, loading, t } = useApp()
  const online = useOnline()
  const offlineAt = (() => { try { return localStorage.getItem(`aagah.offline.${id}`) } catch { return null } })()
  const nav = useNavigate()
  const [trip, setTrip] = useState<TripT | null>(null)
  const [error, setError] = useState<unknown>(null)
  const [tab, setTab] = useState<TabKey>('overview')
  const [busy, setBusy] = useState(false)

  const load = useCallback(() => {
    api<TripT>(`/api/trips/${id}`).then(setTrip).catch(setError)
  }, [id])
  useEffect(() => { if (user) load() }, [user, load])

  if (loading) return <Page><Loading /></Page>
  if (!user) return <Page narrow><p>Sign in to see this trip.</p><div className="actions"><Link className="btn primary" to={`/signin?next=/trips/${id}`}>Sign in</Link></div></Page>
  if (error) return <Page><ErrorBox error={error} retry={load} /></Page>
  if (!trip) return <Page><Loading lines={6} /></Page>

  async function refresh() {
    setBusy(true)
    try { setTrip(await api<TripT>(`/api/trips/${id}/refresh`, { method: 'POST' })) } catch (e) { setError(e) } finally { setBusy(false) }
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
      <p className="small muted" style={{ marginTop: '.6rem' }}>
        {trip.updated ? `Forecast and warnings last updated ${fmtDateTime(trip.updated)}.` : ''}
      </p>
      {!online && <p className="alert-box warn" role="status">{t('off_stale', { when: fmtDateTime(offlineAt ?? trip.updated ?? '') })}</p>}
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
  const [note, setNote] = useState('')
  const [msg, setMsg] = useState<string | null>(null)
  const [err, setErr] = useState<unknown>(null)
  const [offline, setOffline] = useState<string | null>(null)

  const load = useCallback(() => {
    api<{ contacts: Contact[] }>('/api/contacts').then((r) => setContacts(r.contacts)).catch(setErr)
    api<{ checkins: CheckIn[] }>('/api/checkins').then((r) => setCheckins(r.checkins.filter((c) => c.trip_id === trip.id))).catch(() => undefined)
  }, [trip.id])
  useEffect(load, [load])
  const { t } = useApp()
  const open = checkins.find((c) => c.status === 'open' || c.status === 'reminded' || c.status === 'alerted')
  const [savedAt, setSavedAt] = useState<string | null>(() => { try { return localStorage.getItem(`aagah.offline.${trip.id}`) } catch { return null } })
  const graceMin = open?.contacts_told_after ? Math.round((Date.parse(open.contacts_told_after) - Date.parse(open.due)) / 60000) : 15

  async function start() {
    setErr(null)
    const pos = await new Promise<GeolocationPosition | null>((res) => navigator.geolocation
      ? navigator.geolocation.getCurrentPosition(res, () => res(null), { timeout: 6000 }) : res(null))
    try {
      await api('/api/checkins', { method: 'POST', json: { hours, note, trip_id: trip.id, lat: pos?.coords.latitude ?? null, lon: pos?.coords.longitude ?? null } })
      setMsg(`Check-in set for ${hours} hours from now.`)
      load()
    } catch (e) { setErr(e) }
  }
  async function done(id: number) {
    await api(`/api/checkins/${id}/done`, { method: 'POST' })
    setMsg('Checked in. Your contacts will not be alerted.')
    load()
  }
  async function saveOffline() {
    const d = trip.plan.destination
    const urls = [`/api/trips/${trip.id}`, `/api/emergency`, `/api/contacts`, `/api/help-near?lat=${d.lat}&lon=${d.lon}&limit=20`,
      d.place_id ? `/api/place/${d.place_id}` : `/api/destination/${d.pin}`, '/sos', `/trips/${trip.id}`]
    const r = await cacheUrls(urls)
    if (r && r.ok > 0) {
      const at = new Date().toISOString()
      try { localStorage.setItem(`aagah.offline.${trip.id}`, at) } catch { /* private mode */ }
      setSavedAt(at)
    }
    setOffline(r ? `Saved ${r.ok} of ${r.total} items on this phone. The trip, emergency numbers and nearby help open without a signal.` : 'Offline saving needs the installed app or a supported browser.')
  }

  return (
    <div style={{ display: 'grid', gap: '1.5rem' }}>
      {err ? <ErrorBox error={err} /> : null}
      {msg && <p className="alert-box ok" role="status">{msg}</p>}
      <section>
        <h2>Check-in</h2>
        <p className="muted" style={{ margin: '.3rem 0 .8rem' }}>Going somewhere remote? Set a time to check in. {t('ci_how', { m: graceMin })}</p>
        {open ? (
          <div className="panel">
            <p className={open.status === 'open' ? '' : 'alert-box warn'}><b>
              {open.status === 'open' && t('ci_running', { when: fmtDateTime(open.due) })}
              {open.status === 'reminded' && t('ci_reminded', { when: fmtDateTime(open.contacts_told_after ?? open.due) })}
              {open.status === 'alerted' && (open.contacts_emailed
                ? t('ci_alerted', { when: fmtDateTime(open.alerted_at ?? open.due), n: open.contacts_emailed })
                : t('ci_alert_failed'))}
            </b></p>
            {open.note && <p className="muted small">{open.note}</p>}
            <div className="actions"><button className="btn primary" onClick={() => done(open.id)}>{t('ci_safe')}</button></div>
          </div>
        ) : contacts && contacts.length === 0 ? (
          <p className="alert-box soft">Add an emergency contact first, in <Link to="/account">your account</Link>.</p>
        ) : (
          <div className="panel" style={{ display: 'grid', gap: '.8rem' }}>
            <label className="field"><span>Check in within</span>
              <select value={hours} onChange={(e) => setHours(Number(e.target.value))}>
                {[2, 4, 6, 8, 12, 24, 48].map((h) => <option key={h} value={h}>{h} hours</option>)}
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
        <p className="small" style={{ marginBottom: '.6rem' }}>{savedAt ? t('off_saved', { when: fmtDateTime(savedAt) }) : t('off_never')}</p>
        <button className="btn" onClick={saveOffline}>{savedAt ? 'Save again with the latest information' : 'Save for offline use'}</button>
        {offline && <p className="hint" style={{ marginTop: '.5rem' }}>{offline}</p>}
      </section>
    </div>
  )
}

function ShareTab({ trip, onChange }: { trip: TripT; onChange: () => void }) {
  const { t } = useApp()
  const [copied, setCopied] = useState(false)
  const [days, setDays] = useState<number | 0>(0)       // 0: until three days after the trip
  const [err, setErr] = useState<unknown>(null)
  const live = trip.shared && !!trip.share_token
  const url = live ? `${window.location.origin}/t/${trip.share_token}` : null
  const expiredBefore = !live && !!trip.share_token
  async function call(json: Record<string, unknown> | null, method: 'POST' | 'DELETE' = 'POST') {
    setErr(null); setCopied(false)
    try { await api(`/api/trips/${trip.id}/share`, method === 'POST' ? { method, json: json ?? {} } : { method }); onChange() } catch (e) { setErr(e) }
  }
  const lengthPicker = (
    <label className="field" style={{ maxWidth: '18rem' }}><span>{t('sh_length')}</span>
      <select value={days} onChange={(e) => setDays(Number(e.target.value))}>
        <option value={0}>{t('sh_until_trip')}</option>
        {[1, 3, 7, 14, 30].map((n) => <option key={n} value={n}>{t('sh_days', { n })}</option>)}
      </select></label>
  )
  return (
    <div style={{ maxWidth: '40rem' }}>
      <p className="muted">Family can see your plan, the warnings in force at your destination and whether you have checked in. They cannot see your contacts or change anything.</p>
      {err ? <ErrorBox error={err} /> : null}
      {expiredBefore && <p className="alert-box soft" style={{ marginTop: '1rem' }}>{t('sh_expired')}</p>}
      {url ? (
        <div className="panel" style={{ marginTop: '1rem', display: 'grid', gap: '.7rem' }}>
          <input type="text" readOnly value={url} onFocus={(e) => e.currentTarget.select()} aria-label="Family link" />
          <p className="small">
            {trip.share_expires && t('sh_expires', { when: fmtDateTime(trip.share_expires) })}{' '}
            {trip.share_views ? t('sh_views', { n: trip.share_views, when: fmtDateTime(trip.share_last_viewed ?? '') }) : t('sh_views_none')}
          </p>
          <div className="actions" style={{ marginTop: 0 }}>
            <button className="btn primary" onClick={async () => { try { await navigator.clipboard.writeText(url); setCopied(true) } catch { /* select the box instead */ } }}>{copied ? t('sh_copied') : t('sh_copy')}</button>
            <a className="btn" href={`https://wa.me/?text=${encodeURIComponent(`My trip plan on Aagah: ${trip.title}. ${url}`)}`} target="_blank" rel="noreferrer">Send on WhatsApp</a>
          </div>
          <details>
            <summary className="small">{t('sh_update_length')}, {t('sh_renew').toLowerCase()} or {t('sh_stop').toLowerCase()}</summary>
            <div style={{ display: 'grid', gap: '.6rem', marginTop: '.6rem' }}>
              {lengthPicker}
              <div className="actions" style={{ marginTop: 0 }}>
                <button className="btn small" onClick={() => call(days ? { days } : {})}>{t('sh_update_length')}</button>
                <button className="btn small" onClick={() => call({ ...(days ? { days } : {}), renew: true })}>{t('sh_renew')}</button>
                <button className="btn small danger" onClick={() => call(null, 'DELETE')}>{t('sh_stop')}</button>
              </div>
              <p className="small muted">{t('sh_renew_note')}</p>
            </div>
          </details>
        </div>
      ) : (
        <div className="panel" style={{ marginTop: '1rem', display: 'grid', gap: '.7rem' }}>
          {lengthPicker}
          <div><button className="btn primary" onClick={() => call(days ? { days } : {})}>{t('sh_create')}</button></div>
        </div>
      )}
    </div>
  )
}
