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
        if (!navigator.geolocation) { setError(new Error(t('alerts_no_geo'))); return }
        navigator.geolocation.getCurrentPosition((p) => setPos({ lat: p.coords.latitude, lon: p.coords.longitude }),
          () => setError(new Error(t('alerts_loc_off'))), { timeout: 10000 })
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
    setPush(r === 'ok' ? t('alerts_push_on')
      : r === 'denied' ? t('alerts_push_denied') : t('alerts_push_unsupported'))
  }

  return (
    <Page title={t('nav_alerts')}>
      <h1>{t('alerts_title')}</h1>
      <p className="muted" style={{ margin: '.4rem 0 1rem', maxWidth: '44rem' }}>{t('alerts_intro')}</p>
      <div className="section-head">
        <div className="seg" role="group" aria-label={t('alerts_which')}>
          <button aria-pressed={scope === 'india'} onClick={() => setScope('india')}>{t('alerts_india')}</button>
          <button aria-pressed={scope === 'near'} onClick={() => setScope('near')}>{t('alerts_near')}</button>
          <button aria-pressed={scope === 'cancelled'} onClick={() => setScope('cancelled')}>{t('alerts_cancelled')}</button>
        </div>
        {user && <button className="btn small" onClick={enablePush}>{t('alerts_notify')}</button>}
      </div>
      {push && <p className="alert-box ok">{push}</p>}
      {data && all.length > 0 && (
        <div className="filters" role="group" aria-label={t('alerts_filter')}>
          <label>{t('alerts_hazard')}<select value={hazard} onChange={(e) => setHazard(e.target.value)}><option value="">{t('all')}</option>{options.hazards.map((h) => <option key={h}>{h}</option>)}</select></label>
          <label>{t('alerts_severity')}<select value={severity} onChange={(e) => setSeverity(e.target.value)}><option value="">{t('all')}</option>{SEVERITIES.map((h) => <option key={h}>{h}</option>)}</select></label>
          <label>{t('alerts_issuer')}<select value={issuer} onChange={(e) => setIssuer(e.target.value)}><option value="">{t('all')}</option>{options.issuers.map((h) => <option key={h}>{h}</option>)}</select></label>
          <label>{t('alerts_place')}<input type="search" value={q} placeholder={t('alerts_place_ph')} onChange={(e) => setQ(e.target.value)} /></label>
          {filtered && <button className="btn small" onClick={() => { setHazard(''); setSeverity(''); setIssuer(''); setQ('') }}>{t('alerts_clear')}</button>}
        </div>
      )}
      {data && <p className="muted small" role="status">{t(scope === 'cancelled' ? 'alerts_count_cancelled' : 'alerts_count_force', { n: filtered ? t('n_of', { a: shown.length, b: all.length }) : all.length })}</p>}
      {error ? <ErrorBox error={error} /> : null}
      <div style={{ marginTop: '1rem' }}>
        {error ? null : data === null ? <div className="skeleton" style={{ height: 240 }} /> :
          <WarningsList alerts={shown} stale={data.stale ? data : null}
            empty={filtered ? t('alerts_no_match') : scope === 'near' ? t('alerts_none_near')
              : scope === 'cancelled' ? t('alerts_none_cancelled') : t('alerts_none')} />}
      </div>
    </Page>
  )
}
