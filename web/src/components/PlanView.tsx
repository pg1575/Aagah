// A trip plan: overview, day by day, route, packing and kit. Used for fresh plans and saved trips.
import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import type { Plan } from '../lib/api'
import { fmtDate, fmtRange, metres } from '../lib/format'
import { ForecastRow, LevelPill, MonthGrid, WarningsList, YearStrips, InstamartBadge } from './blocks'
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
      {s.notes.length > 0
        ? <ul className="notes">{s.notes.map((n, i) => <li key={i} className={n.kind}>{n.text}</li>)}</ul>
        : <p className="alert-box ok">Rain, heat and cold are usually low here in your travel week.</p>}
      {plan.alerts.length > 0 && (
        <section className="section"><h2>Official warnings in force now</h2><div style={{ marginTop: '.6rem' }}><WarningsList alerts={plan.alerts} empty="" /></div></section>
      )}
      <section className="section">
        <h2>Forecast for your dates</h2>
        {plan.forecast.length > 0
          ? <><div style={{ marginTop: '.6rem' }}><ForecastRow days={plan.forecast} source={plan.forecast_source ?? undefined} fetched={plan.forecast_fetched ?? null} /></div><p className="hint">Updated when you refresh the trip.</p></>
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

export function RouteView({ plan }: { plan: Plan }) {
  const r = plan.route
  if (!r) {
    return <p className="muted">{plan.origin ? 'Road routing is only for trips by road.' : 'Add where you are starting from to check the road route.'}</p>
  }
  const top = Math.max(...r.samples.map((x) => x.elevation ?? 0))
  const q = plan.request
  return (
    <>
      {q.origin && <p className="alert-box soft" style={{ marginTop: 0 }}>
        See this drive hour by hour, with the forecast at the time you reach each stretch, official warnings, and
        hospitals and fuel on the way. <Link to={`/journey?from=${encodeURIComponent(q.origin)}&to=${encodeURIComponent(q.destination)}&date=${q.start}`}>Open the journey check</Link>
      </p>}
      <dl className="facts">
        <div><dt>Distance</dt><dd>{Math.round(r.distance_km).toLocaleString('en-IN')} km</dd></div>
        <div><dt>Driving time</dt><dd>about {r.duration_h.toFixed(1)} h</dd></div>
        <div><dt>Hill stretches</dt><dd>{r.hill_km} km</dd></div>
        <div><dt>Highest point</dt><dd>{metres(top)}</dd></div>
      </dl>
      {r.notes.length > 0 && <ul className="notes">{r.notes.map((n, i) => <li key={i} className="hills">{n}</li>)}</ul>}
      {r.alerts.length > 0 && <section className="section"><h2>Warnings along the route now</h2><div style={{ marginTop: '.6rem' }}><WarningsList alerts={r.alerts} empty="" /></div></section>}
      <div style={{ marginTop: '1rem' }}><MapView center={plan.destination} route={r.coordinates} points={[
        { lat: plan.destination.lat, lon: plan.destination.lon, label: plan.destination.name, kind: 'dest' },
        ...(plan.origin ? [{ lat: plan.origin.lat, lon: plan.origin.lon, label: plan.origin.name, kind: 'stop' as const }] : []),
      ]} /></div>
      <p className="hint">Route from {r.source}; driving time adjusted for Indian roads and hill stretches. Check road status before you leave.</p>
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
