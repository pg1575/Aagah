// A trip plan: overview, day by day, route, packing and kit. Used for fresh plans and saved trips.
import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import type { JourneyRoute, Plan } from '../lib/api'
import type { Key } from '../lib/strings'
import { useApp } from '../lib/app'
import { fmtDate, fmtDateTime, fmtRange, fmtTime, metres } from '../lib/format'
import { FindingsList, ForecastRow, LevelPill, MonthGrid, RiskSummaryBox, SeverityTag, WarningsList, YearStrips, InstamartBadge } from './blocks'
import { MapView } from './MapView'
import { CompactScene } from './CompactScene'

export type Tab = 'overview' | 'days' | 'route' | 'packing'

export function PlanHeader({ plan, extra }: { plan: Plan; extra?: ReactNode }) {
  const { t } = useApp()
  const d = plan.destination
  const s = plan.signals
  return (
    <div className="dest-head">
      <div>
        <p className="where">{plan.origin ? t('plan_from_to', { name: plan.origin.name }) : ''}{d.district}, {d.state}</p>
        <h1>{d.name}</h1>
        <p style={{ fontSize: '1.1rem', fontWeight: 600, marginTop: '.2rem' }}>
          {fmtRange(plan.start, plan.end)} · {t(s.days === 1 ? 'day_one' : 'days_n', { n: s.days })} · {t(s.people === 1 ? 'traveller_one' : 'travellers_n', { n: s.people })}
        </p>
        <div style={{ marginTop: '.7rem' }}><LevelPill level={s.level} /></div>
        {extra}
      </div>
      <CompactScene cell={d.cell} week={s.weeks[0]} label={d.name} />
    </div>
  )
}

export function PlanTabs({ tab, setTab, extra = [] }: { tab: string; setTab: (t: any) => void; extra?: [string, string][] }) {
  const { t } = useApp()
  const tabs: [string, string][] = [['overview', t('overview')], ['days', t('itinerary')], ['route', t('route')], ['packing', t('packing')], ...extra]
  return (
    <div className="tabs" role="tablist">
      {tabs.map(([k, label]) => <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)}>{label}</button>)}
    </div>
  )
}

export function Overview({ plan }: { plan: Plan }) {
  const { t } = useApp()
  const s = plan.signals
  const points = useMemo(() => [
    { lat: plan.destination.lat, lon: plan.destination.lon, label: plan.destination.name, kind: 'dest' as const },
    ...plan.days.flatMap((d) => d.stops.map((x) => ({ lat: x.lat, lon: x.lon, label: t('day_label', { n: d.day, name: x.name }), kind: 'stop' as const }))),
  ], [plan, t])
  return (
    <>
      {plan.risk && <RiskSummaryBox risk={plan.risk} />}
      {!plan.risk && s.notes.length > 0
        ? <ul className="notes">{s.notes.map((n, i) => <li key={i} className={n.kind}>{n.text}</li>)}</ul>
        : !plan.risk && <p className="alert-box ok">{t('plan_low_risk')}</p>}
      {plan.alerts.length > 0 && (
        <section className="section"><h2>{t('plan_warnings_now')}</h2><div style={{ marginTop: '.6rem' }}><WarningsList alerts={plan.alerts} empty="" /></div></section>
      )}
      <section className="section">
        <h2>{t('plan_forecast_dates')}</h2>
        {plan.forecast.length > 0
          ? <div style={{ marginTop: '.6rem' }}><ForecastRow days={plan.forecast} source={plan.forecast_source} /><p className="hint">{t('plan_updated_refresh')}</p></div>
          : <p className="muted" style={{ marginTop: '.4rem' }}>{t('plan_beyond_forecast')}</p>}
      </section>
      <section className="section">
        <h2>{t('plan_weeks_record')}</h2>
        <div style={{ marginTop: '.6rem' }}><YearStrips weeks={plan.climate} tripWeeks={s.weeks} /></div>
      </section>
      <section className="section">
        <h2>{t('plan_best_months')}</h2>
        <div style={{ marginTop: '.6rem' }}><MonthGrid months={plan.months} best={plan.best_months} /></div>
      </section>
      <section className="section">
        <h2>{t('map')}</h2>
        <div style={{ marginTop: '.6rem' }}><MapView center={plan.destination} points={points} route={plan.route?.coordinates} zoom={9} /></div>
      </section>
    </>
  )
}

export function DaysView({ plan }: { plan: Plan }) {
  const { t } = useApp()
  return (
    <ol className="days">
      {plan.days.map((d) => (
        <li key={d.day} className={`day ${d.kind}`}>
          <div className="num"><b>{d.day}</b><span>{fmtDate(d.date, { weekday: 'short', day: 'numeric', month: 'short' })}</span></div>
          <h3>{d.title || (d.kind === 'rest' ? t('day_rest') : t('day_free'))}</h3>
          {d.stops.length > 0 && (
            <ul className="stops">
              {d.stops.map((s) => (
                <li key={s.id}><Link to={`/p/${s.id}`}><b>{s.name}</b></Link> <span className="kind">{s.kind_label}{s.distance_km ? `, ${s.distance_km} km` : ''}</span>
                  {s.description && <span className="small muted" style={{ width: '100%' }}>{s.description}</span>}</li>
              ))}
            </ul>
          )}
          {d.notes.length > 0 && <ul className="dnotes">{d.notes.map((n, i) => <li key={i}>{n}</li>)}</ul>}
        </li>
      ))}
    </ol>
  )
}

const LABEL: Record<string, Key> = { fastest: 'route_lbl_fastest', lower_risk: 'route_lbl_lower_risk', alternative: 'route_lbl_alternative' }
const hhmm = fmtTime
const day = (iso: string) => fmtDate(iso.slice(0, 10), { weekday: 'short', day: 'numeric', month: 'short' })

function Timeline({ r }: { r: JourneyRoute }) {
  const { t } = useApp()
  return (
    <ol className="timeline">
      {r.waypoints.map((w) => {
        const fs = r.risk.findings.filter((f) => f.segment === w.n && f.kind !== 'data')
        const wx = w.weather
        return (
          <li key={w.n}>
            <div className="eta">{hhmm(w.eta)}<small>{day(w.eta)}</small><small>{t('km_n', { n: w.km })}</small></div>
            <div>
              <b>{w.name}</b> <span className="muted small">{w.district}, {w.state}{w.elevation != null ? ` · ${metres(w.elevation)}` : ''}</span>
              {wx && (wx.kind === 'forecast'
                ? <p className="wx">{t('route_wx_fc', { wx: `${wx.label ?? t('route_wx_mixed')}${wx.temp_c != null ? `, ${Math.round(wx.temp_c)} °C` : ''}`
                    + `${wx.rain_mm_h ? t('route_wx_rain', { n: wx.rain_mm_h }) : ''}${wx.visibility_m != null && wx.visibility_m < 5000 ? t('route_wx_vis', { n: wx.visibility_m }) : ''}` })}</p>
                : <p className="wx muted">{t('route_wx_beyond', { r: wx.rainy_pct ?? '', h: wx.heavy_pct ?? '' })}</p>)}
              {fs.length > 0 && <FindingsList findings={fs} />}
              {w.hospital && <p className="small muted">{t('route_hospital', { name: w.hospital.name, km: w.hospital.distance_km })}{' '}
                <a href={`https://www.google.com/maps/dir/?api=1&destination=${w.hospital.lat},${w.hospital.lon}`} target="_blank" rel="noreferrer">{t('directions')}</a></p>}
              {w.fuel && <p className="small muted">{t('route_fuel', { name: w.fuel.name, km: w.fuel.distance_km })}{' '}
                <a href={`https://www.google.com/maps/dir/?api=1&destination=${w.fuel.lat},${w.fuel.lon}`} target="_blank" rel="noreferrer">{t('directions')}</a></p>}
            </div>
          </li>
        )
      })}
    </ol>
  )
}

export function RouteView({ plan }: { plan: Plan }) {
  const { t } = useApp()
  const j = plan.journey
  const [pick, setPick] = useState(j?.recommended ?? 0)
  const r = plan.route
  if (!r) {
    return <p className="muted">{plan.origin ? (plan.request.mode === 'road' ? t('route_unavailable') : t('route_road_only')) : t('route_add_origin')}</p>
  }
  if (!j) {   // plans saved before journey checks existed
    return (
      <>
        <dl className="facts">
          <div><dt>{t('route_distance')}</dt><dd>{t('km_n', { n: Math.round(r.distance_km).toLocaleString('en-IN') })}</dd></div>
          <div><dt>{t('route_driving_time')}</dt><dd>{t('route_about_h', { n: r.duration_h.toFixed(1) })}</dd></div>
          <div><dt>{t('route_hills')}</dt><dd>{t('km_n', { n: r.hill_km })}</dd></div>
        </dl>
        {r.notes.length > 0 && <ul className="notes">{r.notes.map((n, i) => <li key={i} className="hills">{n}</li>)}</ul>}
        <p className="alert-box soft">{t('route_refresh_check')}</p>
      </>
    )
  }
  const cur = j.routes[pick] ?? j.routes[0]
  const top = Math.max(...cur.waypoints.map((x) => x.elevation ?? 0))
  return (
    <>
      <p className="muted">{t('route_leaving', { from: plan.origin?.name ?? '', day: day(j.depart), time: hhmm(j.depart), moto: j.vehicle === 'motorcycle' ? t('route_by_moto') : '' })}</p>
      {j.routes.length > 1 && (
        <div className="route-opts" role="group" aria-label={t('route_options')}>
          {j.routes.map((x, i) => (
            <button key={i} className="route-opt" aria-pressed={i === pick} onClick={() => setPick(i)}>
              <span className="lbls">{x.labels.map((l) => <span key={l} className="lbl">{LABEL[l] ? t(LABEL[l]) : l}</span>)}{x.recommended && <span className="lbl">{t('route_suggested')}</span>}</span>
              <SeverityTag level={x.risk.overall} /> <b>{t('route_km_h', { km: Math.round(x.distance_km).toLocaleString('en-IN'), h: x.total_h.toFixed(1) })}</b>
              <span className="small" style={{ display: 'block', marginTop: '.3rem' }}>{x.why}</span>
            </button>
          ))}
        </div>
      )}
      <dl className="facts">
        <div><dt>{t('route_distance')}</dt><dd>{t('km_n', { n: Math.round(cur.distance_km).toLocaleString('en-IN') })}</dd></div>
        <div><dt>{t('route_driving')}</dt><dd>{t('route_about_h', { n: cur.drive_h.toFixed(1) })}</dd></div>
        <div><dt>{t('route_arrive')}</dt><dd>{hhmm(cur.arrive)}, {day(cur.arrive)}</dd></div>
        <div><dt>{t('route_hills')}</dt><dd>{t('km_n', { n: cur.hill_km })}</dd></div>
        <div><dt>{t('route_highest')}</dt><dd>{metres(top)}</dd></div>
      </dl>
      {j.routes.length === 1 && <p className="small muted">{cur.why}</p>}
      <RiskSummaryBox risk={cur.risk} />
      <section className="section">
        <h2>{t('route_along')}</h2>
        <Timeline r={cur} />
      </section>
      {cur.alerts.length > 0 && <section className="section"><h2>{t('route_warnings')}</h2><div style={{ marginTop: '.6rem' }}><WarningsList alerts={cur.alerts} empty="" /></div></section>}
      <div style={{ marginTop: '1rem' }}><MapView center={plan.destination} route={cur.coordinates} points={[
        { lat: plan.destination.lat, lon: plan.destination.lon, label: plan.destination.name, kind: 'dest' },
        ...cur.waypoints.slice(0, -1).map((w) => ({ lat: w.lat, lon: w.lon, label: `${hhmm(w.eta)}: ${w.name}`, kind: 'stop' as const })),
      ]} /></div>
      <p className="hint">{j.road_status.note} {t('route_checked', { when: fmtDateTime(j.generated) })} {t('route_sources', { src: j.sources.join('; ') })}</p>
    </>
  )
}

export function PackingView({ plan, tripId }: { plan: Plan; tripId?: number }) {
  const { t } = useApp()
  const key = `aagah.pack.${tripId ?? 'draft'}`
  const [done, setDone] = useState<Record<string, boolean>>(() => {
    try { return JSON.parse(localStorage.getItem(key) || '{}') } catch { return {} }
  })
  useEffect(() => { try { localStorage.setItem(key, JSON.stringify(done)) } catch { /* ignore */ } }, [done, key])
  const groups = useMemo(() => {
    const g: Record<string, string[]> = {}
    plan.packing.forEach((p) => { (g[p.group] ??= []).push(p.text) })
    return g
  }, [plan])
  return (
    <>
      <div className="packing">
        {Object.entries(groups).map(([g, items]) => (
          <section key={g}>
            <h3>{g}</h3>
            {items.map((it) => (
              <label key={it}><input type="checkbox" checked={!!done[it]} onChange={(e) => setDone({ ...done, [it]: e.target.checked })} /> {it}</label>
            ))}
          </section>
        ))}
      </div>
      <section className="section">
        <h2>{t('kit_title')}</h2>
        <p className="muted" style={{ margin: '.3rem 0 .8rem' }}>{t('kit_intro')}</p>
        <ul className="list">
          {plan.kit.items.map((i) => (
            <li key={i.key}><div className="grow"><span className="k">{i.name}</span><br /><span className="small muted">{i.why}</span>
              {i.caution && <><br /><span className="small" style={{ color: 'var(--amber-ink)' }}>{i.caution}</span></>}</div>
              <span className="small muted">{i.group}</span></li>
          ))}
        </ul>
        <ul className="dnotes" style={{ marginTop: '.7rem' }}>{plan.kit.advice.map((a) => <li key={a}>{a}</li>)}</ul>
        {tripId ? (
          <div className="panel" style={{ marginTop: '1rem' }}>
            <h3>{t('kit_get')}</h3>
            <p className="muted small" style={{ margin: '.3rem 0 .5rem' }}>{t('kit_get_note')}</p>
            <InstamartBadge />
            <div className="actions" style={{ marginTop: '.6rem' }}><Link className="btn primary" to={`/trips/${tripId}/kit`}>{t('kit_shop')}</Link></div>
          </div>
        ) : <p className="hint" style={{ marginTop: '.7rem' }}>{t('kit_save_first')}</p>}
      </section>
    </>
  )
}
