// Official warnings: across India or where I am, with filters, and recently cancelled warnings.
import { useEffect, useMemo, useState } from 'react'
import { api, type AlertsResponse } from '../lib/api'
import { useApp } from '../lib/app'
import { ErrorBox, Page } from '../components/Layout'
import { WarningsList } from '../components/blocks'
import { subscribePush } from '../lib/offline'

const SEVERITIES = ['Extreme', 'Severe', 'Moderate', 'Minor']

export default function Alerts() {
  const { t, user } = useApp()
  const [scope, setScope] = useState<'near' | 'india' | 'cancelled'>('india')
  const [data, setData] = useState<AlertsResponse | null>(null)
  const [error, setError] = useState<unknown>(null)
  const [pos, setPos] = useState<{ lat: number; lon: number } | null>(null)
  const [push, setPush] = useState<string | null>(null)
  const [hazard, setHazard] = useState('')
  const [severity, setSeverity] = useState('')
  const [issuer, setIssuer] = useState('')
  const [q, setQ] = useState('')

  useEffect(() => {
    setData(null); setError(null)
    if (scope === 'near') {
      if (!pos) {
        if (!navigator.geolocation) { setError(new Error('This device cannot share its location. Use All of India instead.')); return }
        navigator.geolocation.getCurrentPosition((p) => setPos({ lat: p.coords.latitude, lon: p.coords.longitude }),
          () => setError(new Error('Turn on location to see warnings where you are. Your location is only used for this search.')), { timeout: 10000 })
        return
      }
      api<AlertsResponse>(`/api/alerts?lat=${pos.lat}&lon=${pos.lon}`).then(setData).catch(setError)
    } else {
      api<AlertsResponse>(`/api/alerts?limit=300${scope === 'cancelled' ? '&status=cancelled' : ''}`).then(setData).catch(setError)
    }
  }, [scope, pos])

  const all = data?.alerts ?? []
  const options = useMemo(() => ({
    hazards: [...new Set(all.map((a) => a.event).filter(Boolean))].sort(),
    issuers: [...new Set(all.map((a) => a.sender).filter(Boolean))].sort(),
  }), [all])
  const shown = all.filter((a) => (!hazard || a.event === hazard) && (!severity || a.severity === severity) &&
    (!issuer || a.sender === issuer) && (!q || `${a.area} ${a.headline}`.toLowerCase().includes(q.toLowerCase())))
  const filtered = shown.length !== all.length

  async function enablePush() {
    const r = await subscribePush().catch(() => 'unsupported' as const)
    setPush(r === 'ok' ? 'Notifications are on. We will tell you when a warning covers one of your trips.'
      : r === 'denied' ? 'Notifications are blocked for Aagah in your browser settings.' : 'This browser cannot receive notifications. Install Aagah to your home screen and try again.')
  }

  return (
    <Page title={t('nav_alerts')}>
      <h1>Official warnings</h1>
      <p className="muted" style={{ margin: '.4rem 0 1rem', maxWidth: '44rem' }}>From NDMA’s SACHET system, which carries warnings from IMD, CWC, GSI, DGRE, INCOIS, state disaster authorities and others. Aagah checks it every 10 minutes and shows each warning as issued: we never change its severity.</p>
      <div className="section-head">
        <div className="seg" role="group" aria-label="Which warnings">
          <button aria-pressed={scope === 'india'} onClick={() => setScope('india')}>All of India</button>
          <button aria-pressed={scope === 'near'} onClick={() => setScope('near')}>Where I am</button>
          <button aria-pressed={scope === 'cancelled'} onClick={() => setScope('cancelled')}>Recently cancelled</button>
        </div>
        {user && <button className="btn small" onClick={enablePush}>Notify me about my trips</button>}
      </div>
      {push && <p className="alert-box ok">{push}</p>}
      {data && all.length > 0 && (
        <div className="filters" role="group" aria-label="Filter warnings">
          <label>Hazard<select value={hazard} onChange={(e) => setHazard(e.target.value)}><option value="">All</option>{options.hazards.map((h) => <option key={h}>{h}</option>)}</select></label>
          <label>Severity as issued<select value={severity} onChange={(e) => setSeverity(e.target.value)}><option value="">All</option>{SEVERITIES.map((h) => <option key={h}>{h}</option>)}</select></label>
          <label>Issued by<select value={issuer} onChange={(e) => setIssuer(e.target.value)}><option value="">All</option>{options.issuers.map((h) => <option key={h}>{h}</option>)}</select></label>
          <label>Place or text<input type="search" value={q} placeholder="District, state…" onChange={(e) => setQ(e.target.value)} /></label>
          {filtered && <button className="btn small" onClick={() => { setHazard(''); setSeverity(''); setIssuer(''); setQ('') }}>Clear filters</button>}
        </div>
      )}
      {data && <p className="muted small" role="status">{filtered ? `${shown.length} of ${all.length}` : all.length} {scope === 'cancelled' ? 'cancelled' : 'in force'}.</p>}
      {error ? <ErrorBox error={error} /> : null}
      <div style={{ marginTop: '1rem' }}>
        {error ? null : data === null ? <div className="skeleton" style={{ height: 240 }} /> :
          <WarningsList alerts={shown} stale={data.stale ? data : null}
            empty={filtered ? 'No warning matches these filters.' : scope === 'near' ? 'No official warning covers where you are right now.'
              : scope === 'cancelled' ? 'No warnings were cancelled recently.' : 'No warnings in force right now.'} />}
      </div>
    </Page>
  )
}
