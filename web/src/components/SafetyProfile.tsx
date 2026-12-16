// "Safety here" on a place page: each part labelled by where it comes from, plus what Aagah does not know,
// and a form to report a local problem (moderated before anyone sees it).
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type Alert, type HelpPoint } from '../lib/api'
import { useApp } from '../lib/app'
import { fmtDateTime } from '../lib/format'
import type { Key } from '../lib/strings'
import { WarningsList } from './blocks'

type Report = { id: number; kind: string; kind_label: string; text: string; place: string | null; created: string; label: string; note: string | null; distance_km: number }
type Profile = {
  official: { warnings: Alert[]; stale: boolean; updated: number }
  help: { nearest: Record<string, HelpPoint | null>; hospitals_10km: number; police_10km: number; downloaded?: string }
  typical: { heavy_rain_months: string[]; hot_months: string[]; cold_night_months: string[]; terrain: string[] }
  community: { reports: Report[] }; unknown: string[]; emergency: { number: string; label: string }[]
}
const KINDS: [string, Key][] = [['blocked_road', 'rep_blocked_road'], ['waterlogging', 'rep_waterlogging'], ['disruption', 'rep_disruption'],
  ['facility_closed', 'rep_facility_closed'], ['wrong_listing', 'rep_wrong_listing'], ['safety_issue', 'rep_safety_issue']]
const NEAR: [string, Key][] = [['hospital', 'help_hospital'], ['police', 'help_police'], ['pharmacy', 'help_pharmacy'], ['fuel', 'help_fuel']]

function Tag({ children }: { children: string }) { return <span className="src-tag">{children}</span> }

export function SafetyProfile({ lat, lon, cell, elevation, place }: { lat: number; lon: number; cell: number; elevation: number | null; place: string }) {
  const { t, user } = useApp()
  const [p, setP] = useState<Profile | null | 'failed'>(null)
  const [open, setOpen] = useState(false)
  const [kind, setKind] = useState('blocked_road')
  const [text, setText] = useState('')
  const [msg, setMsg] = useState<string | null>(null)
  useEffect(() => {
    api<Profile>(`/api/safety-profile?lat=${lat}&lon=${lon}&cell=${cell}${elevation != null ? `&elevation=${elevation}` : ''}`).then(setP).catch(() => setP('failed'))
  }, [lat, lon, cell, elevation])
  async function send() {
    try {
      const r = await api<{ message: string }>('/api/reports', { method: 'POST', json: { kind, lat, lon, place, text } })
      setMsg(r.message); setOpen(false); setText('')
    } catch (e) { setMsg(e instanceof Error ? e.message : t('could_not_send')) }
  }
  if (p === null) return <div className="skeleton" style={{ height: 160 }} />
  if (p === 'failed') return <p className="alert-box soft">{t('safety_failed')}</p>
  const typ = p.typical
  return (
    <div className="safety-profile">
      <div className="sp-block"><h3>{t('sp_official')} <Tag>{t('sp_tag_official')}</Tag></h3>
        <WarningsList alerts={p.official.warnings} stale={p.official.stale ? p.official : null} empty={t('no_warnings')} /></div>

      <div className="sp-block"><h3>{t('sp_help')} <Tag>{t('sp_tag_map')}</Tag></h3>
        <ul className="sp-near">{NEAR.map(([k, label]) => { const h = p.help.nearest[k]; return (
          <li key={k}><b>{t(label)}</b>{h ? <> {h.name}, {t('km_n', { n: h.distance_km })}{' '}
            <a href={`https://www.google.com/maps/dir/?api=1&destination=${h.lat},${h.lon}`} target="_blank" rel="noreferrer">{t('directions')}</a></> : <span className="muted"> {t('sp_none_60')}</span>}</li>) })}</ul>
        <p className="small muted">{t('sp_counts', { h: p.help.hospitals_10km, p: p.help.police_10km, dl: p.help.downloaded ? t('sp_downloaded', { d: p.help.downloaded }) : '' })}</p></div>

      <div className="sp-block"><h3>{t('sp_typical')} <Tag>{t('src_climatology')}</Tag></h3>
        <ul className="small">
          <li>{t('sp_heavy_months', { m: typ.heavy_rain_months.join(', ') || t('no_month') })}</li>
          <li>{t('sp_hot_months', { m: typ.hot_months.join(', ') || t('no_month') })}</li>
          <li>{t('sp_cold_months', { m: typ.cold_night_months.join(', ') || t('no_month') })}</li>
          {typ.terrain.map((x) => <li key={x}>{x}</li>)}
        </ul></div>

      <div className="sp-block"><h3>{t('sp_community')} <Tag>{t('sp_tag_community')}</Tag></h3>
        {p.community.reports.length ? <ul className="findings">{p.community.reports.map((r) => (
          <li key={r.id} className="finding moderate"><b>{r.kind_label}</b> <span className="src-tag">{r.label}</span>
            <span className="small muted"> · {t('km_n', { n: r.distance_km })} · {fmtDateTime(r.created)} IST</span>
            <p className="small">{r.text}</p>{r.note && <p className="small"><b>{t('aagah_colon')}</b> {r.note}</p>}</li>))}</ul>
          : <p className="small muted">{t('sp_no_reports')}</p>}
        {msg && <p className="alert-box ok" role="status">{msg}</p>}
        {user ? (open ? (
          <div className="panel" style={{ display: 'grid', gap: '.6rem', marginTop: '.5rem' }}>
            <label className="field"><span>{t('report_kind')}</span>
              <select value={kind} onChange={(e) => setKind(e.target.value)}>{KINDS.map(([k, l]) => <option key={k} value={k}>{t(l)}</option>)}</select></label>
            <label className="field"><span>{t('report_text')}</span>
              <textarea rows={3} maxLength={600} value={text} onChange={(e) => setText(e.target.value)} placeholder={t('report_hint')} /></label>
            <p className="small muted">{t('report_rules')}</p>
            <div className="actions"><button className="btn primary" disabled={text.trim().length < 10} onClick={send}>{t('report_send')}</button>
              <button className="btn" onClick={() => setOpen(false)}>{t('cancel')}</button></div>
          </div>) : <button className="btn small" style={{ marginTop: '.5rem' }} onClick={() => setOpen(true)}>{t('report_problem')}</button>)
          : <p className="small"><Link to="/signin">{t('nav_signin')}</Link> {t('report_signin')}</p>}
      </div>

      <div className="sp-block"><h3>{t('sp_unknown')}</h3>
        <ul className="small">{p.unknown.map((x) => <li key={x}>{x}</li>)}</ul>
        <div className="chips">{p.emergency.map((e) => <a key={e.number} className="chip" href={`tel:${e.number}`}>{e.number} · {e.label}</a>)}</div></div>
    </div>
  )
}
