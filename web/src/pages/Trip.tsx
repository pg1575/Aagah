import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, ApiError, type CheckIn, type Contact, type Trip as TripT } from '../lib/api'
import { useApp } from '../lib/app'
import { fmtDateTime } from '../lib/format'
import { ErrorBox, Loading, Page } from '../components/Layout'
import { DaysView, Overview, PackingView, PlanHeader, PlanTabs, RouteView } from '../components/PlanView'
import { cacheUrls, checkInDone } from '../lib/offline'
import { AskTrip } from '../components/AiBits'

type TabKey = 'overview' | 'days' | 'route' | 'packing' | 'safety' | 'share'

export default function Trip() {
  const { id } = useParams()
  const { user, loading, t } = useApp()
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
  if (!user) return <Page narrow><p>{t('trip_signin_see')}</p><div className="actions"><Link className="btn primary" to={`/signin?next=/trips/${id}`}>{t('nav_signin')}</Link></div></Page>
  if (error) return <Page><ErrorBox error={error} retry={load} /></Page>
  if (!trip) return <Page><Loading lines={6} /></Page>

  async function refresh() {
    setBusy(true); setNotice(null)
    try {
      const r = await api<TripT>(`/api/trips/${id}/refresh`, { method: 'POST' })
      setTrip(r)
      if (!r.proposal) setNotice(r.changes?.length ? t('trip_updated', { changes: r.changes.join(' ') }) : t('trip_updated_nochange'))
    } catch (e) { setError(e) } finally { setBusy(false) }
  }
  async function decide(accept: boolean) {
    setBusy(true)
    try {
      setTrip(await api<TripT>(accept ? `/api/trips/${id}/proposal/accept` : `/api/trips/${id}/proposal`, { method: accept ? 'POST' : 'DELETE' }))
      setNotice(accept ? t('trip_accepted') : t('trip_kept'))
    } catch (e) { setError(e) } finally { setBusy(false) }
  }
  async function remove() {
    if (!window.confirm(t('trip_delete_confirm'))) return
    await api(`/api/trips/${id}`, { method: 'DELETE' })
    nav('/trips')
  }

  return (
    <Page title={trip.title}>
      <PlanHeader plan={trip.plan} extra={
        <div className="actions">
          <button className="btn" onClick={refresh} disabled={busy}>{busy ? t('trip_refreshing') : t('trip_refresh')}</button>
          <button className="linkbtn" onClick={remove}>{t('trip_delete')}</button>
        </div>} />
      {notice && <p className="alert-box ok" role="status" style={{ marginTop: '1rem' }}>{notice}</p>}
      {trip.proposal && (
        <section className="panel proposal" style={{ marginTop: '1rem' }} aria-label={t('trip_proposal')}>
          <h2>{t('trip_proposal')}</h2>
          <p className="muted small">{t('trip_proposal_note')}</p>
          <ul style={{ margin: '.5rem 0 0', paddingLeft: '1.1rem' }}>{trip.proposal.changes.map((c) => <li key={c}>{c}</li>)}</ul>
          <div className="actions">
            <button className="btn primary" disabled={busy} onClick={() => decide(true)}>{t('trip_use_new')}</button>
            <button className="btn" disabled={busy} onClick={() => decide(false)}>{t('trip_keep')}</button>
          </div>
        </section>
      )}
      {trip.alerts.length > 0 && (
        <div className="alert-box soft" style={{ marginTop: '1rem' }}>
          <b>{t('trip_alerts_sent')}</b>
          <ul style={{ margin: '.3rem 0 0', paddingLeft: '1.1rem' }}>{trip.alerts.slice(0, 5).map((a) => <li key={a.id + a.created}>{a.headline} <span className="small muted">({fmtDateTime(a.created)})</span></li>)}</ul>
        </div>
      )}
      <PlanTabs tab={tab} setTab={setTab} extra={[['safety', t('safety')], ['share', t('share')]]} />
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
  const { t } = useApp()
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
      setMsg(t('trip_checkin_set', { later: grace ? t('trip_later_min', { n: grace }) : t('trip_later_then') }))
      load()
    } catch (e) { setErr(e) }
  }
  async function done(id: number) {
    // no connection: keep "I'm OK" on this phone with the time it was pressed, and send it when back online
    if (!navigator.onLine) { await checkInDone(id); setMsg(t('trip_checked_queued')); return }
    try {
      const r = await api<CheckIn & { told_contacts?: Record<string, number> }>(`/api/checkins/${id}/done`, { method: 'POST', json: { at: new Date().toISOString() } })
      setMsg(r.told_contacts ? t('trip_checked_told') : t('trip_checked_quiet'))
      load()
    } catch (e) {
      if (e instanceof ApiError) { setErr(e); return }
      await checkInDone(id); setMsg(t('trip_checked_queued'))
    }
  }
  async function saveOffline() {
    const d = trip.plan.destination
    const urls = [`/api/trips/${trip.id}`, `/api/emergency`, `/api/contacts`, `/api/help-near?lat=${d.lat}&lon=${d.lon}&limit=20`,
      d.place_id ? `/api/place/${d.place_id}` : `/api/destination/${d.pin}`, '/sos', `/trips/${trip.id}`]
    const r = await cacheUrls(urls)
    setOffline(r ? t('trip_offline_saved', { ok: r.ok, n: r.total }) : t('trip_offline_unsupported'))
  }

  return (
    <div style={{ display: 'grid', gap: '1.5rem' }}>
      {err ? <ErrorBox error={err} /> : null}
      {msg && <p className="alert-box ok" role="status">{msg}</p>}
      <section>
        <h2>{t('checkin')}</h2>
        <p className="muted" style={{ margin: '.3rem 0 .8rem' }}>{t('trip_checkin_intro')}</p>
        {open ? (
          <div className="panel">
            <p><b>{open.status === 'alerted' ? t('trip_ci_alerted')
              : open.status === 'due' ? t('trip_ci_due') : t('trip_ci_running')}</b>{' '}
              {t('trip_ci_due_by', { when: fmtDateTime(open.due) })}{open.status !== 'alerted' ? ` ${t('trip_ci_escalate', { when: fmtDateTime(open.escalate_at) })}` : ''}</p>
            {open.note && <p className="muted small">{open.note}</p>}
            <div className="actions"><button className="btn primary" onClick={() => done(open.id)}>{t('trip_im_safe')}</button></div>
          </div>
        ) : contacts && contacts.length === 0 ? (
          <p className="alert-box soft">{t('trip_add_contact_a')} <Link to="/account">{t('trip_your_account')}</Link>{t('trip_add_contact_b')}</p>
        ) : (
          <div className="panel" style={{ display: 'grid', gap: '.8rem' }}>
            <label className="field"><span>{t('trip_ci_within')}</span>
              <select value={hours} onChange={(e) => setHours(Number(e.target.value))}>
                {[2, 4, 6, 8, 12, 24, 48].map((h) => <option key={h} value={h}>{t('hours_n', { n: h })}</option>)}
              </select></label>
            <label className="field"><span>{t('trip_ci_wait')}</span>
              <select value={grace} onChange={(e) => setGrace(Number(e.target.value))}>
                {[0, 15, 30, 60, 120].map((m) => <option key={m} value={m}>{m ? t('trip_ci_wait_min', { n: m }) : t('trip_ci_now')}</option>)}
              </select></label>
            <label className="field"><span>{t('trip_ci_note')}</span>
              <input type="text" value={note} maxLength={300} placeholder={t('trip_ci_note_ph')} onChange={(e) => setNote(e.target.value)} /></label>
            <div><button className="btn primary" onClick={start}>{t('trip_ci_start')}</button></div>
          </div>
        )}
      </section>
      <section>
        <h2>{t('contacts')}</h2>
        {contacts === null ? <Loading lines={2} /> : contacts.length === 0 ? <p className="muted">{t('none_yet')}</p> : (
          <ul className="list" style={{ marginTop: '.6rem' }}>{contacts.map((c) => <li key={c.id}><div className="grow"><span className="k">{c.name}</span><br /><span className="small muted">{[c.phone, c.email].filter(Boolean).join(' · ')}</span></div>
            {c.phone && <a className="btn small" href={`tel:${c.phone}`}>{t('call')}</a>}</li>)}</ul>
        )}
        <p style={{ marginTop: '.6rem' }}><Link to="/account">{t('trip_manage_contacts')}</Link> · <Link to="/sos">{t('trip_open_sos')}</Link></p>
      </section>
      <section>
        <h2>{t('offline_pack')}</h2>
        <p className="muted" style={{ margin: '.3rem 0 .8rem' }}>{t('trip_offline_intro', { name: trip.plan.destination.name })}</p>
        <button className="btn" onClick={saveOffline}>{t('save_offline')}</button>
        {offline && <p className="hint" style={{ marginTop: '.5rem' }}>{offline}</p>}
      </section>
    </div>
  )
}

function ShareTab({ trip, onChange }: { trip: TripT; onChange: () => void }) {
  const { t } = useApp()
  const [copied, setCopied] = useState(false)
  const [hours, setHours] = useState<string>('')
  const url = trip.share_token ? `${window.location.origin}/t/${trip.share_token}` : null
  async function share() { await api(`/api/trips/${trip.id}/share`, { method: 'POST', json: { hours: hours ? Number(hours) : null } }); onChange() }
  async function stop() { await api(`/api/trips/${trip.id}/share`, { method: 'DELETE' }); onChange() }
  const expiry = (
    <label className="field"><span>{t('trip_link_works')}</span>
      <select value={hours} onChange={(e) => setHours(e.target.value)}>
        <option value="">{t('trip_until_after')}</option><option value="24">{t('hours_n', { n: 24 })}</option><option value="72">{t('days_n', { n: 3 })}</option><option value="168">{t('days_n', { n: 7 })}</option>
      </select></label>
  )
  return (
    <div style={{ maxWidth: '40rem' }}>
      <p className="muted">{t('trip_share_intro')}</p>
      {url ? (
        <div className="panel" style={{ marginTop: '1rem', display: 'grid', gap: '.7rem' }}>
          <input type="text" readOnly value={url} onFocus={(e) => e.currentTarget.select()} aria-label={t('trip_family_link')} />
          {trip.share_expires && <p className="small muted">{t('trip_works_until', { when: fmtDateTime(trip.share_expires) })}</p>}
          <div className="actions" style={{ marginTop: 0 }}>
            <button className="btn primary" onClick={async () => { try { await navigator.clipboard.writeText(url); setCopied(true) } catch { setCopied(false) } }}>{copied ? t('copied') : t('copy_link')}</button>
            <a className="btn" href={`https://wa.me/?text=${encodeURIComponent(`My trip plan on Aagah: ${trip.title}. ${url}`)}`} target="_blank" rel="noreferrer">{t('send_whatsapp')}</a>
            <button className="linkbtn" onClick={stop}>{t('trip_stop_share')}</button>
          </div>
          <div style={{ display: 'flex', gap: '.6rem', alignItems: 'end', flexWrap: 'wrap' }}>{expiry}<button className="btn small" onClick={share}>{t('trip_change_how_long')}</button></div>
        </div>
      ) : <div className="panel" style={{ marginTop: '1rem', display: 'grid', gap: '.7rem' }}>{expiry}<div><button className="btn primary" onClick={share}>{t('trip_create_link')}</button></div></div>}
    </div>
  )
}
