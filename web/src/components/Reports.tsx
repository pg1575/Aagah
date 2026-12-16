// Traveller reports: a list (clearly not official) and a small form to send one for moderation.
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type TravellerReport } from '../lib/api'
import { useApp } from '../lib/app'
import { fmtDateTime } from '../lib/format'
import { ErrorBox } from './Layout'

export function ReportList({ reports, empty }: { reports: TravellerReport[]; empty?: string }) {
  const { t } = useApp()
  if (!reports.length) return empty ? <p className="muted small">{empty}</p> : null
  return (
    <>
      <p className="small muted" style={{ margin: '.2rem 0 .5rem' }}>{t('rp_label')}</p>
      <ul className="reports">
        {reports.map((r) => (
          <li key={r.id} className="report">
            <b>{r.kind_label}</b>{r.distance_km != null ? <span className="muted small"> · {r.distance_km} km</span> : null}
            {r.text && <p>{r.text}</p>}
            <p className="small muted">{r.place ? `${r.place}. ` : ''}Reported {fmtDateTime(r.created)}, {t('rp_expires', { when: fmtDateTime(r.expires) })}.</p>
          </li>
        ))}
      </ul>
    </>
  )
}

export function NearbyReports({ lat, lon, radius = 50 }: { lat: number; lon: number; radius?: number }) {
  const { t } = useApp()
  const [list, setList] = useState<TravellerReport[] | null>(null)
  useEffect(() => {
    api<{ reports: TravellerReport[] }>(`/api/reports?lat=${lat}&lon=${lon}&radius_km=${radius}`).then((r) => setList(r.reports)).catch(() => setList([]))
  }, [lat, lon, radius])
  if (list === null) return null
  return <ReportList reports={list} empty={t('rp_none')} />
}

export function ReportForm({ place }: { place?: { lat: number; lon: number; name: string } }) {
  const { t, user } = useApp()
  const [open, setOpen] = useState(false)
  const [kinds, setKinds] = useState<{ key: string; label: string }[]>([])
  const [kind, setKind] = useState('road_blocked')
  const [text, setText] = useState('')
  const [where, setWhere] = useState<'here' | 'place'>(place ? 'place' : 'here')
  const [busy, setBusy] = useState(false)
  const [done, setDone] = useState(false)
  const [err, setErr] = useState<unknown>(null)
  useEffect(() => { if (open && !kinds.length) api<{ kinds: { key: string; label: string }[] }>('/api/reports/kinds').then((r) => setKinds(r.kinds)).catch(() => undefined) }, [open, kinds.length])

  if (!user) return <p className="small"><Link to={`/signin?next=${encodeURIComponent(location.pathname + location.search)}`}>{t('rp_sign_in')}</Link></p>
  if (!open) return (
    <div>
      {done && <p className="alert-box ok" role="status">{t('rp_sent')}</p>}
      <button className="btn small" onClick={() => { setOpen(true); setDone(false) }}>{t('rp_add')}</button>
    </div>
  )

  async function send() {
    setErr(null); setBusy(true)
    try {
      let at = place && where === 'place' ? { lat: place.lat, lon: place.lon } : null
      if (!at) {
        at = await new Promise((res, rej) => navigator.geolocation
          ? navigator.geolocation.getCurrentPosition((p) => res({ lat: p.coords.latitude, lon: p.coords.longitude }),
            () => rej(new Error('Turn on location, or pick the place instead.')), { timeout: 10000 })
          : rej(new Error('This browser cannot share its location.')))
      }
      await api('/api/reports', { method: 'POST', json: { kind, text, ...at } })
      setDone(true); setOpen(false); setText('')
    } catch (e) { setErr(e) } finally { setBusy(false) }
  }

  return (
    <div className="panel" style={{ display: 'grid', gap: '.7rem', marginTop: '.6rem' }}>
      {err ? <ErrorBox error={err} /> : null}
      <label className="field"><span>{t('rp_kind')}</span>
        <select value={kind} onChange={(e) => setKind(e.target.value)}>
          {(kinds.length ? kinds : [{ key: 'road_blocked', label: 'Road blocked' }]).map((k) => <option key={k.key} value={k.key}>{k.label}</option>)}
        </select></label>
      <label className="field"><span>{t('rp_text')}</span>
        <textarea rows={2} maxLength={500} value={text} onChange={(e) => setText(e.target.value)} /></label>
      {place && (
        <div className="seg" role="group" aria-label={t('rp_where')}>
          <button aria-pressed={where === 'place'} onClick={() => setWhere('place')}>{t('rp_at_place', { place: place.name })}</button>
          <button aria-pressed={where === 'here'} onClick={() => setWhere('here')}>{t('rp_here')}</button>
        </div>
      )}
      <div className="actions" style={{ marginTop: 0 }}>
        <button className="btn primary" disabled={busy} onClick={send}>{t('rp_send')}</button>
        <button className="linkbtn" onClick={() => setOpen(false)}>Cancel</button>
      </div>
    </div>
  )
}
