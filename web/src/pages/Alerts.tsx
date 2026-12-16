// Official warnings in force: near me, or across India.
import { useEffect, useState } from 'react'
import { api, type Alert } from '../lib/api'
import { useApp } from '../lib/app'
import { ErrorBox, Page } from '../components/Layout'
import { WarningsList } from '../components/blocks'
import { subscribePush } from '../lib/offline'

export default function Alerts() {
  const { t, user } = useApp()
  const [scope, setScope] = useState<'near' | 'india'>('india')
  const [alerts, setAlerts] = useState<Alert[] | null>(null)
  const [error, setError] = useState<unknown>(null)
  const [pos, setPos] = useState<{ lat: number; lon: number } | null>(null)
  const [push, setPush] = useState<string | null>(null)

  useEffect(() => {
    setAlerts(null); setError(null)
    if (scope === 'near') {
      if (!pos) {
        navigator.geolocation?.getCurrentPosition((p) => setPos({ lat: p.coords.latitude, lon: p.coords.longitude }),
          () => { setError(new Error('Turn on location to see warnings where you are.')); setAlerts([]) }, { timeout: 10000 })
        return
      }
      api<{ alerts: Alert[] }>(`/api/alerts?lat=${pos.lat}&lon=${pos.lon}`).then((r) => setAlerts(r.alerts)).catch(setError)
    } else {
      api<{ alerts: Alert[] }>('/api/alerts?limit=80').then((r) => setAlerts(r.alerts)).catch(setError)
    }
  }, [scope, pos])

  async function enablePush() {
    const r = await subscribePush().catch(() => 'unsupported' as const)
    setPush(r === 'ok' ? 'Notifications are on. We will tell you when a warning covers one of your trips.'
      : r === 'denied' ? 'Notifications are blocked for Aagah in your browser settings.' : 'This browser cannot receive notifications. Install Aagah to your home screen and try again.')
  }

  return (
    <Page title={t('nav_alerts')}>
      <h1>Official warnings in force</h1>
      <p className="muted" style={{ margin: '.4rem 0 1rem', maxWidth: '42rem' }}>From NDMA’s SACHET system: IMD, CWC, GSI, INCOIS, state disaster authorities and others. Updated every 10 minutes.</p>
      <div className="section-head">
        <div className="seg" role="group">
          <button aria-pressed={scope === 'india'} onClick={() => setScope('india')}>All of India</button>
          <button aria-pressed={scope === 'near'} onClick={() => setScope('near')}>Where I am</button>
        </div>
        {user && <button className="btn small" onClick={enablePush}>Notify me about my trips</button>}
      </div>
      {push && <p className="alert-box ok">{push}</p>}
      {error ? <ErrorBox error={error} /> : null}
      <div style={{ marginTop: '1rem' }}>
        {alerts === null ? <div className="skeleton" style={{ height: 240 }} /> : <WarningsList alerts={alerts} empty={scope === 'near' ? 'No official warning covers where you are right now.' : 'No warnings in force right now.'} />}
      </div>
    </Page>
  )
}
