// A trip plan: overview, day by day, route, packing and kit. Used for fresh plans and saved trips.
import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import type { JourneyRoute, Plan } from '../lib/api'
import { fmtDate, fmtDateTime, fmtRange, fmtTime, metres } from '../lib/format'
import { FindingsList, ForecastRow, LevelPill, MonthGrid, RiskSummaryBox, SeverityTag, WarningsList, YearStrips, InstamartBadge } from './blocks'
import { MapView } from './MapView'
import { CompactScene } from './CompactScene'

export type Tab = 'overview' | 'days' | 'route' | 'packing'

export function PlanHeader({ plan, extra }: { plan: Plan; extra?: ReactNode }) {
  const d = plan.destination
  const s = plan.signals
  return (
    <div className="dest-head">
      <div>
        <p className="where">{plan.origin ? `${plan.origin.name} to ` : ''}{d.district}, {d.state}</p>
        <h1>{d.name}</h1>
        <p style={{ fontSize: '1.1rem', fontWeight: 600, marginTop: '.2rem' }}>
          {fmtRange(plan.start, plan.end)} · {s.days} {s.days === 1 ? 'day' : 'days'} · {s.people} {s.people === 1 ? 'traveller' : 'travellers'}
        </p>
        <div style={{ marginTop: '.7rem' }}><LevelPill level={s.level} /></div>
        {extra}
      </div>
      <CompactScene cell={d.cell} week={s.weeks[0]} label={d.name} />
    </div>
  )
}

export function PlanTabs({ tab, setTab, extra = [] }: { tab: string; setTab: (t: any) => void; extra?: [string, string][] }) {
  const tabs: [string, string][] = [['overview', 'Overview'], ['days', 'Day by day'], ['route', 'Route'], ['packing', 'Packing and kit'], ...extra]
  return (
    <div className="tabs" role="tablist">
      {tabs.map(([k, label]) => <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)}>{label}</button>)}
    </div>
  )
}

export function Overview({ plan }: { plan: Plan }) {
  const s = plan.signals
  const points = useMemo(() => [
    { lat: plan.destination.lat, lon: plan.destination.lon, label: plan.destination.name, kind: 'dest' as const },
    ...plan.days.flatMap((d) => d.stops.map((x) => ({ lat: x.lat, lon: x.lon, label: `Day ${d.day}: ${x.name}`, kind: 'stop' as const }))),
  ], [plan])
  return (
    <>
      {plan.risk && <RiskSummaryBox risk={plan.risk} />}
      {!plan.risk && s.notes.length > 0
        ? <ul className="notes">{s.notes.map((n, i) => <li key={i} className={n.kind}>{n.text}</li>)}</ul>
        : !plan.risk && <p className="alert-box ok">Rain, heat and cold are usually low here in your travel week.</p>}
      {plan.alerts.length > 0 && (
        <section className="section"><h2>Official warnings in force now</h2><div style={{ marginTop: '.6rem' }}><WarningsList alerts={plan.alerts} empty="" /></div></section>
      )}
      <section className="section">
        <h2>Forecast for your dates</h2>
        {plan.forecast.length > 0
          ? <div style={{ marginTop: '.6rem' }}><ForecastRow days={plan.forecast} source={plan.forecast_source} /><p className="hint">Updated when you refresh the trip.</p></div>
          : <p className="muted" style={{ marginTop: '.4rem' }}>Your trip starts beyond the 16-day forecast. Until then, the plan uses 26 years of weather records; refresh the trip in the last two weeks before you go.</p>}
      </section>
      <section className="section">
        <h2>Your weeks in the record</h2>
        <div style={{ marginTop: '.6rem' }}><YearStrips weeks={plan.climate} tripWeeks={s.weeks} /></div>
      </section>
      <section className="section">
        <h2>Best months here</h2>
        <div style={{ marginTop: '.6rem' }}><MonthGrid months={plan.months} best={plan.best_months} /></div>
      </section>
      <section className="section">
        <h2>Map</h2>
        <div style={{ marginTop: '.6rem' }}><MapView center={plan.destination} points={points} route={plan.route?.coordinates} zoom={9} /></div>
      </section>
    </>
  )
}

export function DaysView({ plan }: { plan: Plan }) {
  return (
    <ol className="days">
      {plan.days.map((d) => (
        <li key={d.day} className={`day ${d.kind}`}>
          <div className="num"><b>{d.day}</b><span>{fmtDate(d.date, { weekday: 'short', day: 'numeric', month: 'short' })}</span></div>
          <h3>{d.title || (d.kind === 'rest' ? 'Rest' : 'Free day')}</h3>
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

const LABEL: Record<string, string> = { fastest: 'Quickest', lower_risk: 'Fewer hazards', alternative: 'Alternative' }
const hhmm = fmtTime
const day = (iso: string) => fmtDate(iso.slice(0, 10), { weekday: 'short', day: 'numeric', month: 'short' })

function Timeline({ r }: { r: JourneyRoute }) {
  return (
    <ol className="timeline">
      {r.waypoints.map((w) => {
        const fs = r.risk.findings.filter((f) => f.segment === w.n && f.kind !== 'data')
        const wx = w.weather
        return (
          <li key={w.n}>
            <div className="eta">{hhmm(w.eta)}<small>{day(w.eta)}</small><small>{w.km} km</small></div>
            <div>
              <b>{w.name}</b> <span className="muted small">{w.district}, {w.state}{w.elevation != null ? ` · ${metres(w.elevation)}` : ''}</span>
              {wx && (wx.kind === 'forecast'
                ? <p className="wx">Forecast when you are there: {wx.label ?? 'mixed'}{wx.temp_c != null ? `, ${Math.round(wx.temp_c)} °C` : ''}
                    {wx.rain_mm_h ? `, ${wx.rain_mm_h} mm rain an hour` : ''}{wx.visibility_m != null && wx.visibility_m < 5000 ? `, visibility about ${wx.visibility_m} m` : ''}.</p>
                : <p className="wx muted">Beyond the forecast: typically rain on {wx.rainy_pct}% of days this week; heavy rain in {wx.heavy_pct}% of years (record, not a forecast).</p>)}
              {fs.length > 0 && <FindingsList findings={fs} />}
              {w.hospital && <p className="small muted">Nearest hospital on the map: {w.hospital.name}, {w.hospital.distance_km} km.{' '}
                <a href={`https://www.google.com/maps/dir/?api=1&destination=${w.hospital.lat},${w.hospital.lon}`} target="_blank" rel="noreferrer">Directions</a></p>}
              {w.fuel && <p className="small muted">Nearest fuel on the map: {w.fuel.name}, {w.fuel.distance_km} km.{' '}
                <a href={`https://www.google.com/maps/dir/?api=1&destination=${w.fuel.lat},${w.fuel.lon}`} target="_blank" rel="noreferrer">Directions</a></p>}
            </div>
          </li>
        )
      })}
    </ol>
  )
}

export function RouteView({ plan }: { plan: Plan }) {
  const j = plan.journey
  const [pick, setPick] = useState(j?.recommended ?? 0)
  const r = plan.route
  if (!r) {
    return <p className="muted">{plan.origin ? (plan.request.mode === 'road' ? 'Road routing was not available when this plan was made. Refresh the trip to try again.' : 'The road journey check is for trips by road.') : 'Add where you are starting from to check the road journey.'}</p>
  }
  if (!j) {   // plans saved before journey checks existed
    return (
      <>
        <dl className="facts">
          <div><dt>Distance</dt><dd>{Math.round(r.distance_km).toLocaleString('en-IN')} km</dd></div>
          <div><dt>Driving time</dt><dd>about {r.duration_h.toFixed(1)} h</dd></div>
          <div><dt>Hill stretches</dt><dd>{r.hill_km} km</dd></div>
        </dl>
        {r.notes.length > 0 && <ul className="notes">{r.notes.map((n, i) => <li key={i} className="hills">{n}</li>)}</ul>}
        <p className="alert-box soft">Refresh this trip to check the weather and warnings at the times you would pass each place.</p>
      </>
    )
  }
  const cur = j.routes[pick] ?? j.routes[0]
  const top = Math.max(...cur.waypoints.map((x) => x.elevation ?? 0))
  return (
    <>
      <p className="muted">Leaving {plan.origin?.name} {day(j.depart)} at {hhmm(j.depart)}{j.vehicle === 'motorcycle' ? ' by motorcycle' : ''}. We check the forecast and official warnings for the time you would reach each place.</p>
      {j.routes.length > 1 && (
        <div className="route-opts" role="group" aria-label="Route options">
          {j.routes.map((x, i) => (
            <button key={i} className="route-opt" aria-pressed={i === pick} onClick={() => setPick(i)}>
              <span className="lbls">{x.labels.map((l) => <span key={l} className="lbl">{LABEL[l] ?? l}</span>)}{x.recommended && <span className="lbl">· Suggested</span>}</span>
              <SeverityTag level={x.risk.overall} /> <b>{Math.round(x.distance_km).toLocaleString('en-IN')} km, {x.total_h.toFixed(1)} h</b>
              <span className="small" style={{ display: 'block', marginTop: '.3rem' }}>{x.why}</span>
            </button>
          ))}
        </div>
      )}
      <dl className="facts">
        <div><dt>Distance</dt><dd>{Math.round(cur.distance_km).toLocaleString('en-IN')} km</dd></div>
        <div><dt>Driving</dt><dd>about {cur.drive_h.toFixed(1)} h</dd></div>
        <div><dt>With breaks, arrive</dt><dd>{hhmm(cur.arrive)}, {day(cur.arrive)}</dd></div>
        <div><dt>Hill stretches</dt><dd>{cur.hill_km} km</dd></div>
        <div><dt>Highest point</dt><dd>{metres(top)}</dd></div>
      </dl>
      {j.routes.length === 1 && <p className="small muted">{cur.why}</p>}
      <RiskSummaryBox risk={cur.risk} />
      <section className="section">
        <h2>Along the way</h2>
        <Timeline r={cur} />
      </section>
      {cur.alerts.length > 0 && <section className="section"><h2>Official warnings touching this route</h2><div style={{ marginTop: '.6rem' }}><WarningsList alerts={cur.alerts} empty="" /></div></section>}
      <div style={{ marginTop: '1rem' }}><MapView center={plan.destination} route={cur.coordinates} points={[
        { lat: plan.destination.lat, lon: plan.destination.lon, label: plan.destination.name, kind: 'dest' },
        ...cur.waypoints.slice(0, -1).map((w) => ({ lat: w.lat, lon: w.lon, label: `${hhmm(w.eta)}: ${w.name}`, kind: 'stop' as const })),
      ]} /></div>
      <p className="hint">{j.road_status.note} Checked {fmtDateTime(j.generated)}. All times are India time (IST).
        Sources: {j.sources.join('; ')}. Hospitals and fuel are OpenStreetMap points, not checked by Aagah. Arrival times are estimates: OSRM driving time × 1.25 for Indian roads, slower on hill roads, with a 20-minute break every 2½ hours.</p>
    </>
  )
}

export function PackingView({ plan, tripId }: { plan: Plan; tripId?: number }) {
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
        <h2>Trip kit</h2>
        <p className="muted" style={{ margin: '.3rem 0 .8rem' }}>Over-the-counter essentials for this trip, each with the reason it is in the kit.</p>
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
            <h3>Get this kit delivered with Instamart</h3>
            <p className="muted small" style={{ margin: '.3rem 0 .5rem' }}>Find these essentials and place your order through Instamart, right here in Aagah. You see every product and the total before anything is ordered.</p>
            <InstamartBadge />
            <div className="actions" style={{ marginTop: '.6rem' }}><Link className="btn primary" to={`/trips/${tripId}/kit`}>Shop the kit</Link></div>
          </div>
        ) : <p className="hint" style={{ marginTop: '.7rem' }}>Save the trip to order the kit through Instamart.</p>}
      </section>
    </>
  )
}
