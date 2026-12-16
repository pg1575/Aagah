// Journey check: the drive stretch by stretch, at the hour you will be there.
import { useEffect, useMemo, useState, type FormEvent } from 'react'
import { ReportForm, ReportList } from '../components/Reports'
import { Link, useSearchParams } from 'react-router-dom'
import { api, type SearchHit, type TravellerReport } from '../lib/api'
import { useApp } from '../lib/app'
import { ErrorBox, Page } from '../components/Layout'
import { SearchBox } from '../components/SearchBox'
import { MapView, type MapPoint } from '../components/MapView'

interface Finding { level: string; kind: string; text: string; source: string; applies: string | null; official_severity: string | null }
interface Stretch {
  n: number; from_km: number; to_km: number; arrive: string; place: string; lat: number; lon: number; top_m: number | null
  level: string; findings: Finding[]; forecast: Record<string, number | string | null> | null; forecast_note: string | null; line: number[][]
}
interface Stop { name: string; kind: string; lat: number; lon: number; district?: string }
interface Option {
  label: string; why: string; distance_km: number; drive_h: number; level: string; arrive: string
  counts: Record<string, number>; stretches: Stretch[]; stops: Stop[]; coordinates: number[][]; traveller_reports?: TravellerReport[]
}
interface Result { origin: { name: string; district: string }; destination: { name: string; district: string }; depart: string
  options: Option[]; not_checked: string[]; sources: string[] }

const LAST = 'aagah.journey.last'
const today = () => new Date(Date.now() + 5.5 * 3600e3).toISOString().slice(0, 10)
const tomorrow = () => new Date(Date.now() + 29.5 * 3600e3).toISOString().slice(0, 10)
const hhmm = (iso: string) => iso.slice(11, 16)
const dayOf = (iso: string) => new Date(iso).toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric', month: 'short', timeZone: 'Asia/Kolkata' })

export default function Journey() {
  const { t } = useApp()
  const [params] = useSearchParams()
  const saved = useMemo(() => { try { return JSON.parse(sessionStorage.getItem(LAST) || 'null') } catch { return null } }, [])
  const [from, setFrom] = useState<{ ref: string; label: string } | null>(saved?.from ?? null)
  const [to, setTo] = useState<{ ref: string; label: string } | null>(saved?.to ?? null)
  const [date, setDate] = useState<string>(params.get('date') || (saved?.date >= today() ? saved.date : tomorrow()))
  const [time, setTime] = useState<string>(saved?.time || '07:00')
  const [res, setRes] = useState<Result | null>(saved?.res ?? null)
  const [pick, setPick] = useState(0)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)

  useEffect(() => {   // arriving from a plan: ?from=&to=&date=
    const f = params.get('from'), d = params.get('to')
    if (f) api<{ spot: { name: string; district: string } }>(`/api/resolve?ref=${encodeURIComponent(f)}`)
      .then((r) => setFrom({ ref: f, label: `${r.spot.name}, ${r.spot.district}` })).catch(() => {})
    if (d) api<{ spot: { name: string; district: string } }>(`/api/resolve?ref=${encodeURIComponent(d)}`)
      .then((r) => setTo({ ref: d, label: `${r.spot.name}, ${r.spot.district}` })).catch(() => {})
  }, [params])
  useEffect(() => {
    try { sessionStorage.setItem(LAST, JSON.stringify({ from, to, date, time, res })) } catch { /* full */ }
  }, [from, to, date, time, res])

  async function check(e: FormEvent) {
    e.preventDefault()
    if (!from || !to) { setError(new Error(t('journey_need_both'))); return }
    setBusy(true); setError(null)
    try {
      setRes(await api<Result>('/api/journey', { method: 'POST', json: { origin: from.ref, destination: to.ref, date, depart: time } }))
      setPick(0)
    } catch (err) { setError(err) } finally { setBusy(false) }
  }

  const opt = res?.options[pick]
  const points: MapPoint[] = useMemo(() => !opt ? [] : [
    ...opt.stretches.map((s) => ({ lat: s.lat, lon: s.lon, label: `${hhmm(s.arrive)} ${s.place.split(',')[0]}`, kind: 'stop' as const })),
    ...opt.stops.filter((s) => s.kind === 'hospital').map((s) => ({ lat: s.lat, lon: s.lon, label: '', kind: 'help' as const })),
  ], [opt])
  const segments = useMemo(() => opt?.stretches.map((s) => ({ line: s.line, level: s.level })) ?? [], [opt])

  return (
    <Page title={t('journey_title')}>
      <p className="lede muted">{t('journey_lede')}</p>
      {error ? <ErrorBox error={error} /> : null}
      <form className="planform panel" onSubmit={check}>
        <SearchBox label={t('journey_from')} placeholder={t('search_placeholder')} initial={from?.label}
          onSelect={(h: SearchHit) => setFrom({ ref: h.ref, label: h.label })} />
        <SearchBox label={t('journey_to')} placeholder={t('search_placeholder')} initial={to?.label}
          onSelect={(h: SearchHit) => setTo({ ref: h.ref, label: h.label })} />
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '.8rem' }}>
          <label className="field"><span>{t('journey_date')}</span>
            <input type="date" required min={today()} value={date} onChange={(e) => setDate(e.target.value)} /></label>
          <label className="field"><span>{t('journey_time')}</span>
            <input type="time" required value={time} onChange={(e) => setTime(e.target.value)} /></label>
        </div>
        <button className="btn primary" type="submit" disabled={busy}>{busy ? t('journey_busy') : t('journey_go')}</button>
      </form>

      {res && opt && (
        <section className="section" aria-live="polite">
          <h2 style={{ marginBottom: '.3rem' }}>{res.origin.name} → {res.destination.name}</h2>
          <p className="muted" style={{ marginTop: 0 }}>
            {t('journey_leave')} {dayOf(res.depart)} {hhmm(res.depart)} · {opt.distance_km.toLocaleString('en-IN')} km ·
            {' '}{t('journey_about')} {opt.drive_h} h {t('journey_driving')} · {t('journey_arrive')} {dayOf(opt.arrive)} {hhmm(opt.arrive)}
          </p>
          {res.options.length > 1 && (
            <div className="seg" role="group" aria-label={t('journey_routes')} style={{ marginBottom: '.8rem' }}>
              {res.options.map((o, i) => (
                <button key={i} aria-pressed={i === pick} onClick={() => setPick(i)}>{o.label} · {o.distance_km.toFixed(0)} km</button>
              ))}
            </div>
          )}
          <Verdict opt={opt} />
          <p className="hint">{t('journey_why')}: {opt.why}.</p>
          <MapView center={{ lat: opt.stretches[0].lat, lon: opt.stretches[0].lon }} segments={segments} points={points} height={380} />
          <p className="hint">{t('journey_map_key')}</p>

          <h3 style={{ marginTop: '1.4rem' }}>{t('journey_by_stretch')}</h3>
          <ol className="stretches">
            {opt.stretches.map((s) => <StretchRow key={s.n} s={s} />)}
          </ol>

          {opt.stops.length > 0 && <>
            <h3>{t('journey_on_the_way')}</h3>
            <ul className="list">
              {opt.stops.slice(0, 16).map((h, i) => (
                <li key={i}><span className="kind">{h.kind === 'fuel' ? t('journey_fuel') : t('journey_hospital')}</span>
                  <span className="grow">{h.name}{h.district ? <span className="muted">, {h.district}</span> : null}</span>
                  <a className="small" target="_blank" rel="noreferrer" href={`https://www.google.com/maps/dir/?api=1&destination=${h.lat},${h.lon}`}>{t('journey_directions')}</a></li>
              ))}
            </ul>
            <p className="hint">{t('journey_osm_note')}</p>
          </>}

          <h3 style={{ marginTop: '1.4rem' }}>{t('rp_on_route')}</h3>
          <ReportList reports={opt.traveller_reports ?? []} empty={t('rp_none')} />
          <div style={{ marginTop: '.5rem' }}><ReportForm /></div>

          <div className="alert-box soft" style={{ marginTop: '1.2rem' }}>
            <b>{t('journey_not_checked')}</b>
            <ul style={{ margin: '.4rem 0 0' }}>{res.not_checked.map((x) => <li key={x}>{x}</li>)}</ul>
          </div>
          <p className="hint">{t('journey_sources')}: {res.sources.join(' · ')}.</p>
          <div className="actions"><Link className="btn" to="/plan">{t('journey_plan_it')}</Link></div>
        </section>
      )}
    </Page>
  )
}

function Verdict({ opt }: { opt: Option }) {
  const { t } = useApp()
  const high = opt.counts.high || 0, medium = opt.counts.medium || 0
  const cls = opt.level === 'high' ? 'alert-box' : opt.level === 'medium' ? 'alert-box warn' : 'alert-box ok'
  const text = opt.level === 'high' ? t('journey_v_high').replace('{n}', String(high))
    : opt.level === 'medium' ? t('journey_v_medium').replace('{n}', String(medium))
    : t('journey_v_none')
  return <p className={cls} role="status"><b>{text}</b> {t('journey_v_tail')}</p>
}

const LEVEL_WORD: Record<string, string> = { high: 'journey_l_high', medium: 'journey_l_medium', low: 'journey_l_low', info: 'journey_l_info' }

function StretchRow({ s }: { s: Stretch }) {
  const { t } = useApp()
  return (
    <li className={`stretch ${s.level}`}>
      <div className="stretch-head">
        <span className="tnum stretch-time">{hhmm(s.arrive)}</span>
        <span className="grow"><b>{s.place}</b> <span className="muted small">km {s.from_km}–{s.to_km}{s.top_m != null ? ` · ${t('journey_up_to')} ${s.top_m.toLocaleString('en-IN')} m` : ''}</span></span>
        <span className={`level ${s.level === 'info' ? 'low' : s.level}`}>{t(LEVEL_WORD[s.level] as never)}</span>
      </div>
      {s.findings.length > 0 ? (
        <ul className="findings">
          {s.findings.map((f, i) => (
            <li key={i} className={f.level}>
              <span>{f.text}</span>
              <span className="small muted"> {f.official_severity ? `${t('journey_official')}: ${f.official_severity}. ` : ''}{f.source}{f.applies && f.kind !== 'warning' ? `, ${t('journey_for')} ${hhmm(f.applies)}` : ''}</span>
            </li>
          ))}
        </ul>
      ) : <p className="small muted" style={{ margin: '.3rem 0 0' }}>{t('journey_nothing_found')}</p>}
      {s.forecast_note && <p className="small muted" style={{ margin: '.3rem 0 0' }}>{s.forecast_note}</p>}
    </li>
  )
}
