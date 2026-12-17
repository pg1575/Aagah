// Building blocks for destination, plan and trip pages.
import { Link } from 'react-router-dom'
import type { Alert, AlertStatus, ForecastDay, MonthRow, Place, Weeks, HelpPoint } from '../lib/api'
import { useState } from 'react'
import { useApp } from '../lib/app'
import { usePhotos } from './Photos'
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

// Forecast skill falls with lead time; these groups say how to use each part. They are not accuracy claims.
const LEAD = [
  { upto: 3, label: 'Next 3 days', hint: 'most reliable' },
  { upto: 7, label: 'Days 4–7', hint: 'good for planning' },
  { upto: 10, label: 'Days 8–10', hint: 'trend only' },
  { upto: 16, label: 'Days 11–16', hint: 'outlook, often changes' },
]

export function ForecastRow({ days, source, fetched }: { days: ForecastDay[]; source?: string; fetched?: string | null }) {
  const at = fetched ? new Date(fetched).toLocaleString('en-IN', { hour: '2-digit', minute: '2-digit', day: 'numeric', month: 'short', timeZone: 'Asia/Kolkata' }) : null
  return (
    <>
    <div className="forecast" role="list">
      {days.map((d, i) => {
        const g = LEAD.findIndex((x) => i < x.upto)
        const first = i === 0 || LEAD.findIndex((x) => i - 1 < x.upto) !== g
        const danger = d.flags.some((f) => ['heavy_rain', 'very_heavy_rain', 'thunder', 'snow'].includes(f))
        const warn = !danger && d.flags.length > 0
        return (
          <div role="listitem" key={d.date} className={`fday${danger ? ' danger' : warn ? ' warn' : ''}${g >= 2 ? ' outlook' : ''}`}>
            <span className={`lead${first ? '' : ' hidden'}`}>{first ? <>{LEAD[g]?.label}<br /><span className="muted">{LEAD[g]?.hint}</span></> : '\u00a0'}</span>
            <b>{fmtDate(d.date, { weekday: 'short', day: 'numeric' })}</b>
            <span className="t">{Math.round(d.tmax)}°<span className="muted" style={{ fontWeight: 600 }}> / {Math.round(d.tmin)}°</span></span>
            <span style={{ display: 'block' }}>{d.label}</span>
            <span className="rain">{d.rain_mm >= 0.5 ? `${Math.round(d.rain_mm)} mm` : 'Dry'}{d.rain_chance != null && d.rain_mm >= 0.5 ? ` · ${d.rain_chance}%` : ''}</span>
            <div>{d.flags.map((f) => <span className="flag" key={f}>{FLAG_TEXT[f] ?? f}</span>)}</div>
          </div>
        )
      })}
    </div>
    {source && <p className="hint">Forecast: {source}{at ? `, fetched ${at} IST` : ''}. A forecast, not a promise; check again nearer the day. Days further ahead change more.</p>}
    </>
  )
}

export function WarningsList({ alerts, empty }: { alerts: Alert[]; empty: string }) {
  if (!alerts.length) return <p className="alert-box ok">{empty}</p>
  return (
    <ul className="warnings">
      {alerts.map((a) => (
        <li key={a.id} className={`warning ${a.severity}${a.status && a.status !== 'active' ? ' off' : ''}`}>
          <span className="ev">{a.event || 'Warning'}</span>{' '}
          <span className="meta">Official severity: <b>{a.severity}</b>{a.urgency ? `, ${a.urgency.toLowerCase()}` : ''}</span>
          {a.status && <StatusChip status={a.status} />}
          <p>{a.headline}</p>
          {a.instruction && a.status !== 'cancelled' && <p className="small"><b>What to do:</b> {a.instruction}</p>}
          <p className="meta">{a.area}{a.expires ? `. Until ${fmtDateTime(a.expires)}` : ''}. Issued by {a.sender || 'the authorities'} via NDMA SACHET.{' '}
            <Link to={`/alerts/${encodeURIComponent(a.id)}`}>Details</Link></p>
        </li>
      ))}
    </ul>
  )
}

export function PlaceGrid({ places, showDistance = true }: { places: Place[]; showDistance?: boolean }) {
  const photos = usePhotos(places.filter((p) => p.image).map((p) => p.id))
  const [broken, setBroken] = useState<Set<string>>(() => new Set())
  return (
    <div className="places">
      {places.map((p) => (
        <Link key={p.id} to={`/p/${p.id}`} className={`place${photos[p.id] && !broken.has(p.id) ? ' has-photo' : ''}`}>
          {photos[p.id] && !broken.has(p.id) && <img className="place-thumb" src={photos[p.id]!.thumb_url} alt="" loading="lazy" decoding="async" referrerPolicy="no-referrer"
            onError={() => setBroken((b) => new Set(b).add(p.id))} />}
          <span className="kind">{KIND_LABEL[p.kind] ?? p.kind}</span>
          <span className="name">{p.name}</span>
          {p.heritage?.includes('World Heritage') && <span className="unesco">UNESCO World Heritage</span>}
          {p.description && <span className="desc">{p.description.charAt(0).toUpperCase() + p.description.slice(1)}</span>}
          <span className="meta">
            {showDistance && p.distance_km != null ? `${p.distance_km} km away · ` : `${p.district}, ${p.state} · `}
            {p.best_months?.length ? `Best: ${p.best_months.slice(0, 4).join(', ')}` : p.elevation ? `${Math.round(p.elevation)} m` : ''}
          </span>
          {photos[p.id] && !broken.has(p.id) && (
            <span className="photo-credit" title={`Photo: ${photos[p.id]!.artist}, ${photos[p.id]!.licence}, via Wikimedia Commons`}>
              Photo: {shortName(photos[p.id]!.artist)}, {photos[p.id]!.licence}, Wikimedia Commons
            </span>)}
        </Link>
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

const STATUS_KEY = { active: 'al_st_active', updated: 'al_st_updated', cancelled: 'al_st_cancelled', expired: 'al_st_expired', exercise: 'al_st_exercise' } as const

export function StatusChip({ status }: { status: AlertStatus }) {
  const { t } = useApp()
  return <span className={`status-chip st-${status}`}>{t(STATUS_KEY[status])}</span>
}

/** The first author's name, short enough for a card; the full credit is on the place page. */
function shortName(artist: string): string {
  const first = artist.split(/;|, edited by| derivative work/i)[0].trim()
  return first.length > 40 ? `${first.slice(0, 38)}…` : first
}
