// Building blocks for destination, plan and trip pages.
import { useState } from 'react'
import { Link } from 'react-router-dom'
import type { Alert, Finding, ForecastDay, ImageMeta, MonthRow, Place, RiskSummary, Severity, Weeks, HelpPoint } from '../lib/api'
import { useImages } from '../lib/images'
import { useApp } from '../lib/app'
import { MONTHS, fmtDate, fmtDateTime, KIND_LABEL, HELP_LABEL, weekIndex, weekLabel } from '../lib/format'

const EDGES: Record<string, number[]> = { rainy: [5, 20, 35, 50, 70], heavy: [3, 10, 20, 35, 50], hot: [5, 25, 50, 75, 90], cold: [5, 25, 50, 75, 90] }
const ROWS: { key: keyof Weeks; label: string; unit: string }[] = [
  { key: 'rainy', label: 'Rainy days', unit: 'of days had rain' },
  { key: 'heavy', label: 'Heavy rain', unit: 'of years had a heavy-rain day' },
  { key: 'hot', label: '40 °C days', unit: 'of years had a 40 °C day' },
  { key: 'cold', label: 'Cold nights', unit: 'of years had a night at 5 °C or colder' },
]

export function YearStrips({ weeks, tripWeeks = [] }: { weeks: Weeks; tripWeeks?: number[] }) {
  const { theme } = useApp()
  const now = weekIndex(new Date())
  return (
    <div className="strip-wrap">
      {ROWS.map((r) => (
        <div className={`strip-row ${r.key}`} key={r.key}>
          <span className="strip-label">{r.label}</span>
          <div className="strip" role="img" aria-label={`${r.label} by week; highest ${Math.max(...weeks[r.key])}% around ${weekLabel(weeks[r.key].indexOf(Math.max(...weeks[r.key])))}`}>
            {weeks[r.key].map((v, i) => {
              const b = EDGES[r.key].filter((e) => v >= e).length
              return <i key={i} className={`b${b}${tripWeeks.includes(i) ? ' trip' : ''}${i === now ? ' now' : ''}`}
                title={`Week of ${weekLabel(i)}: ${v}% ${r.unit}`} />
            })}
          </div>
        </div>
      ))}
      <div className="strip-row" aria-hidden="true"><span /><div className="axis12">{MONTHS.map((m) => <span key={m}>{m}</span>)}</div></div>
      <p className="hint" style={{ marginTop: '.6rem' }}>{theme === 'dark' ? 'Brighter' : 'Darker'} means more often. {tripWeeks.length ? 'Outlined weeks are your trip. ' : ''}The dot marks this week. Hover or tap a week for the number.</p>
    </div>
  )
}

export function MonthGrid({ months, best }: { months: MonthRow[]; best: string[] }) {
  return (
    <div className="months">
      {months.map((m) => (
        <div key={m.month} className={`month${best.includes(m.month) ? ' best' : ''}`} title={`${m.month}: rain on ${m.rain}% of days; heavy rain in ${m.heavy}% of years; 40 °C day in ${m.hot}%; 5 °C night in ${m.cold}%`}>
          <b>{m.month}</b><span>{m.label}</span>
          <div className="bar" aria-hidden="true"><i style={{ width: `${m.score}%` }} /></div>
        </div>
      ))}
    </div>
  )
}

const FLAG_TEXT: Record<string, string> = {
  heavy_rain: 'Heavy rain', very_heavy_rain: 'Very heavy rain', heat: '40 °C+', cold: '5 °C or below', wind: 'Strong gusts',
  thunder: 'Thunderstorm', snow: 'Snow', uv: 'Very high UV',
}

// Forecast skill falls with lead time; group the days so the cards say how far to trust them.
// These are display groups, not accuracy guarantees.
const HORIZONS: { upto: number; label: string; note: string }[] = [
  { upto: 3, label: 'Next 3 days', note: 'Most reliable' },
  { upto: 7, label: 'Days 4 to 7', note: 'Good for planning' },
  { upto: 10, label: 'Days 8 to 10', note: 'Trend only' },
  { upto: 16, label: 'Days 11 to 16', note: 'Rough outlook, can change a lot' },
]

function leadDays(date: string): number {
  const today = new Date(); today.setHours(0, 0, 0, 0)
  return Math.round((new Date(date + 'T00:00:00').getTime() - today.getTime()) / 86400000) + 1
}

function ForecastCard({ d }: { d: ForecastDay }) {
  const danger = d.flags.some((f) => ['heavy_rain', 'very_heavy_rain', 'thunder', 'snow'].includes(f))
  const warn = !danger && d.flags.length > 0
  return (
    <div role="listitem" className={`fday${danger ? ' danger' : warn ? ' warn' : ''}`}>
      <b>{fmtDate(d.date, { weekday: 'short', day: 'numeric' })}</b>
      <span className="t">{Math.round(d.tmax)}°<span className="muted" style={{ fontWeight: 600 }}> / {Math.round(d.tmin)}°</span></span>
      <span style={{ display: 'block' }}>{d.label}</span>
      <span className="rain">{d.rain_mm >= 0.5 ? `${Math.round(d.rain_mm)} mm` : 'Dry'}{d.rain_chance != null && d.rain_mm >= 0.5 ? ` · ${d.rain_chance}%` : ''}</span>
      <div>{d.flags.map((f) => <span className="flag" key={f}>{FLAG_TEXT[f] ?? f}</span>)}</div>
    </div>
  )
}

export function ForecastRow({ days, source, fetched }: { days: ForecastDay[]; source?: string | null; fetched?: string | null }) {
  const groups = HORIZONS.map((h, i) => ({ ...h, days: days.filter((d) => {
    const n = leadDays(d.date); return n <= h.upto && n > (i ? HORIZONS[i - 1].upto : -99)
  }) })).filter((g) => g.days.length)
  return (
    <>
      <div className="forecast-groups">
        {groups.map((g, i) => (
          <section key={g.label} className={`fgroup h${i}`} aria-label={`${g.label}: ${g.note}`}>
            <p className="fgroup-head"><b>{g.label}</b> <span>{g.note}</span></p>
            <div className="forecast" role="list">{g.days.map((d) => <ForecastCard key={d.date} d={d} />)}</div>
          </section>
        ))}
      </div>
      {(source || fetched) && (
        <p className="hint">Forecast, not observed weather. Source: {source ?? 'unknown'}{fetched && fetched !== 'test' ? `, updated ${fmtDateTime(fetched)}` : ''}.
          {' '}Forecasts further ahead are less certain; check again closer to the day.</p>
      )}
    </>
  )
}

const SEV_RANK: Record<string, number> = { Extreme: 4, Severe: 3, Moderate: 2, Minor: 1, Unknown: 0 }

export function WarningsList({ alerts, empty, stale, failed }: { alerts: Alert[]; empty: string; stale?: { updated: number } | null; failed?: boolean }) {
  // Never let a missing or out-of-date feed read as "no warnings".
  if (failed) return <p className="alert-box soft" role="status">We could not load official warnings just now. This does not mean there are none: check the IMD Mausam or NDMA SACHET app.</p>
  const staleBox = stale ? (
    <p className="alert-box soft" role="status">
      {stale.updated ? `Official warnings last updated ${fmtDateTime(new Date(stale.updated * 1000).toISOString())}. ` : ''}
      We could not reach the NDMA warning service recently, so this list may be out of date or incomplete.
    </p>) : null
  if (!alerts.length) return <>{staleBox ?? <p className="alert-box ok">{empty}</p>}</>
  return (
    <>
      {staleBox}
      <ul className="warnings">
        {alerts.map((a) => (
          <li key={a.id} className={`warning ${a.severity}`}>
            <span className="ev">{a.event || 'Warning'}</span>{' '}
            <span className={`sev-tag s${SEV_RANK[a.severity] ?? 0}`} title="Severity as issued by the authority">Issued as {a.severity}</span>
            {a.urgency && <span className="meta">, {a.urgency.toLowerCase()}</span>}
            <p>{a.headline}</p>
            {a.instruction && <p className="small"><b>What to do:</b> {a.instruction}</p>}
            <p className="meta">{a.area}{a.effective ? `. From ${fmtDateTime(a.effective)}` : ''}{a.expires ? ` until ${fmtDateTime(a.expires)}` : ''}.
              {' '}Issued by {a.sender || 'the authorities'}, received via NDMA SACHET{a.retrieved ? ` (fetched ${fmtDateTime(a.retrieved)})` : ''}.
              {a.cancelled ? ` Cancelled ${fmtDateTime(a.cancelled)}.` : ''}</p>
          </li>
        ))}
      </ul>
    </>
  )
}

const SEV_TEXT: Record<Severity, string> = { severe: 'Severe', high: 'High', moderate: 'Moderate', low: 'Low', info: 'Note' }
const SEV_ICON: Record<Severity, string> = { severe: '‼', high: '!', moderate: '▲', low: '•', info: 'i' }
const KIND_TEXT: Record<string, string> = { official: 'Official warning', forecast: 'Forecast', climatology: 'Typical weather (record)',
  terrain: 'Terrain', route: 'Route estimate', data: 'Data limit' }

export function SeverityTag({ level }: { level: Severity }) {
  return <span className={`sev ${level}`}><span aria-hidden="true">{SEV_ICON[level]}</span> {SEV_TEXT[level]}</span>
}

export function FindingsList({ findings, max }: { findings: Finding[]; max?: number }) {
  const shown = max ? findings.slice(0, max) : findings
  return (
    <ul className="findings">
      {shown.map((f, i) => (
        <li key={i} className={`finding ${f.severity}`}>
          <div className="fhead"><SeverityTag level={f.severity} /> <b>{f.title}</b>
            {f.where && <span className="muted small"> · {f.where}</span>}
            {f.when && <span className="muted small"> · {fmtDateTime(f.when)}</span>}</div>
          <p className="small">{f.detail}</p>
          {f.advice && <p className="small"><b>What to do:</b> {f.advice}</p>}
          <p className="meta">{KIND_TEXT[f.source_kind] ?? f.source_kind}: {f.source}
            {f.official_severity ? `. Issued as ${f.official_severity}` : ''}{f.confidence && f.source_kind !== 'data' ? `. Confidence: ${f.confidence}` : ''}.</p>
        </li>
      ))}
    </ul>
  )
}

export function RiskSummaryBox({ risk }: { risk: RiskSummary }) {
  const main = risk.findings.filter((f) => f.kind !== 'data')
  const serious = main.filter((f) => f.severity === 'high' || f.severity === 'severe')
  return (
    <section className="risk-box" aria-label="What we found for this trip">
      <div className="risk-head">
        <SeverityTag level={risk.overall} />
        <span>{risk.overall === 'info' || risk.overall === 'low'
          ? 'Nothing serious found in the data we checked.'
          : `The most serious thing we found is rated ${SEV_TEXT[risk.overall].toLowerCase()}. The overall rating is always the most serious finding, never an average.`}</span>
      </div>
      {serious.length > 0 && <FindingsList findings={serious} />}
      {main.length > serious.length && (
        <details><summary>{main.length - serious.length} more finding{main.length - serious.length === 1 ? '' : 's'}</summary>
          <FindingsList findings={main.filter((f) => !serious.includes(f))} /></details>
      )}
      {risk.limitations.length > 0 && (
        <div className="limits"><b>What we could not check</b>
          <ul>{risk.limitations.map((f, i) => <li key={i} className="small">{f.title}: {f.detail}</li>)}</ul></div>
      )}
    </section>
  )
}

export function Photo({ img, alt, hero = false }: { img: ImageMeta; alt: string; hero?: boolean }) {
  const [broken, setBroken] = useState(false)
  if (broken) return null
  return (
    <figure className={hero ? 'photo hero-photo' : 'photo'}>
      <img src={hero ? img.hero : img.url} alt={alt} loading={hero ? 'eager' : 'lazy'} decoding="async"
        width={img.width} height={img.height} onError={() => setBroken(true)} />
      <figcaption>
        <a href={img.page} target="_blank" rel="noreferrer" title={img.credit}>Photo: {img.artist}</a>
        {', '}{img.licence_url ? <a href={img.licence_url} target="_blank" rel="noreferrer license">{img.licence}</a> : img.licence}, Wikimedia Commons
      </figcaption>
    </figure>
  )
}

export function PlaceGrid({ places, showDistance = true }: { places: Place[]; showDistance?: boolean }) {
  const imgs = useImages(places.map((p) => (p.image ? p.id : null)))
  return (
    <div className="places">
      {places.map((p) => (
        <div key={p.id} className={`place-wrap${imgs[p.id] ? ' has-photo' : ''}`}>
        {imgs[p.id] && <Photo img={imgs[p.id]!} alt={`${p.name}, ${p.district}`} />}
        <Link to={`/p/${p.id}`} className="place">
          <span className="kind">{KIND_LABEL[p.kind] ?? p.kind}</span>
          <span className="name">{p.name}</span>
          {p.heritage?.includes('World Heritage') && <span className="unesco">UNESCO World Heritage</span>}
          {p.description && <span className="desc">{p.description.charAt(0).toUpperCase() + p.description.slice(1)}</span>}
          <span className="meta">
            {showDistance && p.distance_km != null ? `${p.distance_km} km away · ` : `${p.district}, ${p.state} · `}
            {p.best_months?.length ? `Best: ${p.best_months.slice(0, 4).join(', ')}` : p.elevation ? `${Math.round(p.elevation)} m` : ''}
          </span>
        </Link>
        </div>
      ))}
    </div>
  )
}

export function HelpList({ help, here }: { help: HelpPoint[]; here?: { lat: number; lon: number } }) {
  const maps = (q: string) => here ? `https://www.google.com/maps/search/${encodeURIComponent(q)}/@${here.lat},${here.lon},13z` : '#'
  return (
    <>
      {here && (
        <div className="chips" style={{ marginBottom: '.7rem' }}>
          <a className="chip" href={maps('hospital')} target="_blank" rel="noreferrer">Hospitals on the map</a>
          <a className="chip" href={maps('police station')} target="_blank" rel="noreferrer">Police on the map</a>
          <a className="chip" href={maps('pharmacy')} target="_blank" rel="noreferrer">Pharmacies on the map</a>
        </div>
      )}
      {help.length > 0 ? (
        <ul className="list">
          {help.map((h) => (
            <li key={h.id}>
              <div className="grow"><span className="k">{h.name}</span><br /><span className="small muted">{HELP_LABEL[h.kind] ?? h.kind}, {h.district}</span></div>
              <a className="tnum small" href={`https://www.google.com/maps/dir/?api=1&destination=${h.lat},${h.lon}`} target="_blank" rel="noreferrer"
                aria-label={`Directions to ${h.name}, ${h.distance_km} km`}>{h.distance_km} km</a>
            </li>
          ))}
        </ul>
      ) : <p className="muted">No hospitals or stations in our data near here; use the map links above.</p>}
      <p className="hint" style={{ marginTop: '.5rem' }}>Tap a distance for directions. Places from © OpenStreetMap contributors, Wikidata and GeoNames; call before you go.</p>
    </>
  )
}

export function InstamartBadge() {
  const logo = '/icons/instamart-square.png'
  return (
    <span className="im-badge">
      <img src={logo} alt="" width={32} height={32} onError={(e) => { (e.currentTarget.style.display = 'none'); (e.currentTarget.nextElementSibling as HTMLElement).style.display = 'inline-grid' }} />
      <span className="im-slot" aria-hidden="true" style={{ display: 'none' }} title="Add the official Instamart square logo">logo</span>
      <span>Powered by Instamart</span>
    </span>
  )
}

export function LevelPill({ level }: { level: string }) {
  const text = level === 'high' ? 'High risk, plan carefully' : level === 'medium' ? 'Some risk, be prepared' : 'Low risk'
  return <span className={`level ${level}`}>{text}</span>
}
