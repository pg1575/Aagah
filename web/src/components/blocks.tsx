// Building blocks for destination, plan and trip pages.
import { useState } from 'react'
import { Link } from 'react-router-dom'
import type { Alert, Finding, ForecastDay, ImageMeta, MonthRow, Place, RiskSummary, Severity, Weeks, HelpPoint } from '../lib/api'
import { useImages } from '../lib/images'
import { Facility } from './Facility'
import { useApp } from '../lib/app'
import { MONTHS, fmtDate, fmtDateTime, kindLabel, weekIndex, weekLabel } from '../lib/format'
import type { Key } from '../lib/strings'

const EDGES: Record<string, number[]> = { rainy: [5, 20, 35, 50, 70], heavy: [3, 10, 20, 35, 50], hot: [5, 25, 50, 75, 90], cold: [5, 25, 50, 75, 90] }
const ROWS: { key: keyof Weeks; label: Key; unit: Key }[] = [
  { key: 'rainy', label: 'metric_rainy', unit: 'strip_unit_rainy' },
  { key: 'heavy', label: 'metric_heavy', unit: 'strip_unit_heavy' },
  { key: 'hot', label: 'metric_hot', unit: 'strip_unit_hot' },
  { key: 'cold', label: 'metric_cold', unit: 'strip_unit_cold' },
]

export function YearStrips({ weeks, tripWeeks = [] }: { weeks: Weeks; tripWeeks?: number[] }) {
  const { theme, t } = useApp()
  const now = weekIndex(new Date())
  return (
    <div className="strip-wrap">
      {ROWS.map((r) => (
        <div className={`strip-row ${r.key}`} key={r.key}>
          <span className="strip-label">{t(r.label)}</span>
          <div className="strip" role="img" aria-label={t('strip_aria', { label: t(r.label), max: Math.max(...weeks[r.key]), week: weekLabel(weeks[r.key].indexOf(Math.max(...weeks[r.key]))) })}>
            {weeks[r.key].map((v, i) => {
              const b = EDGES[r.key].filter((e) => v >= e).length
              return <i key={i} className={`b${b}${tripWeeks.includes(i) ? ' trip' : ''}${i === now ? ' now' : ''}`}
                title={t('strip_title', { week: weekLabel(i), v, unit: t(r.unit) })} />
            })}
          </div>
        </div>
      ))}
      <div className="strip-row" aria-hidden="true"><span /><div className="axis12">{MONTHS.map((m) => <span key={m}>{m}</span>)}</div></div>
      <p className="hint" style={{ marginTop: '.6rem' }}>{t(theme === 'dark' ? 'strip_brighter' : 'strip_darker')} {tripWeeks.length ? `${t('strip_trip')} ` : ''}{t('strip_dot')}</p>
    </div>
  )
}

export function MonthGrid({ months, best }: { months: MonthRow[]; best: string[] }) {
  const { t } = useApp()
  return (
    <div className="months">
      {months.map((m) => (
        <div key={m.month} className={`month${best.includes(m.month) ? ' best' : ''}`} title={t('month_title', { m: m.month, r: m.rain, h: m.heavy, hot: m.hot, c: m.cold })}>
          <b>{m.month}</b><span>{m.label}</span>
          <div className="bar" aria-hidden="true"><i style={{ width: `${m.score}%` }} /></div>
        </div>
      ))}
    </div>
  )
}

const FLAGS = ['heavy_rain', 'very_heavy_rain', 'heat', 'cold', 'wind', 'thunder', 'snow', 'uv']

// Forecast skill falls with lead time; group the days so the cards say how far to trust them.
// These are display groups, not accuracy guarantees.
const HORIZONS: { upto: number; label: Key; note: Key }[] = [
  { upto: 3, label: 'hz_3', note: 'hz_3_note' },
  { upto: 7, label: 'hz_7', note: 'hz_7_note' },
  { upto: 10, label: 'hz_10', note: 'hz_10_note' },
  { upto: 16, label: 'hz_16', note: 'hz_16_note' },
]

function leadDays(date: string): number {
  const today = new Date(); today.setHours(0, 0, 0, 0)
  return Math.round((new Date(date + 'T00:00:00').getTime() - today.getTime()) / 86400000) + 1
}

function ForecastCard({ d }: { d: ForecastDay }) {
  const { t } = useApp()
  const danger = d.flags.some((f) => ['heavy_rain', 'very_heavy_rain', 'thunder', 'snow'].includes(f))
  const warn = !danger && d.flags.length > 0
  return (
    <div role="listitem" className={`fday${danger ? ' danger' : warn ? ' warn' : ''}`}>
      <b>{fmtDate(d.date, { weekday: 'short', day: 'numeric' })}</b>
      <span className="t">{Math.round(d.tmax)}°<span className="muted" style={{ fontWeight: 600 }}> / {Math.round(d.tmin)}°</span></span>
      <span style={{ display: 'block' }}>{d.label}</span>
      <span className="rain">{d.rain_mm >= 0.5 ? `${Math.round(d.rain_mm)} mm` : t('fc_dry')}{d.rain_chance != null && d.rain_mm >= 0.5 ? ` · ${d.rain_chance}%` : ''}</span>
      <div>{d.flags.map((f) => <span className="flag" key={f}>{FLAGS.includes(f) ? t(`flag_${f}` as Key) : f}</span>)}</div>
    </div>
  )
}

export function ForecastRow({ days, source, fetched }: { days: ForecastDay[]; source?: string | null; fetched?: string | null }) {
  const { t } = useApp()
  const groups = HORIZONS.map((h, i) => ({ ...h, days: days.filter((d) => {
    const n = leadDays(d.date); return n <= h.upto && n > (i ? HORIZONS[i - 1].upto : -99)
  }) })).filter((g) => g.days.length)
  return (
    <>
      <div className="forecast-groups">
        {groups.map((g, i) => (
          <section key={g.label} className={`fgroup h${i}`} aria-label={`${t(g.label)}: ${t(g.note)}`}>
            <p className="fgroup-head"><b>{t(g.label)}</b> <span>{t(g.note)}</span></p>
            <div className="forecast" role="list">{g.days.map((d) => <ForecastCard key={d.date} d={d} />)}</div>
          </section>
        ))}
      </div>
      {(source || fetched) && (
        <p className="hint">{t('fc_hint', { src: source ?? t('unknown'), updated: fetched && fetched !== 'test' ? t('fc_updated', { when: fmtDateTime(fetched) }) : '' })}
          {' '}{t('fc_ahead')}</p>
      )}
    </>
  )
}

const SEV_RANK: Record<string, number> = { Extreme: 4, Severe: 3, Moderate: 2, Minor: 1, Unknown: 0 }

export function WarningsList({ alerts, empty, stale, failed }: { alerts: Alert[]; empty: string; stale?: { updated: number } | null; failed?: boolean }) {
  const { t } = useApp()
  // Never let a missing or out-of-date feed read as "no warnings".
  if (failed) return <p className="alert-box soft" role="status">{t('warn_failed')}</p>
  const staleBox = stale ? (
    <p className="alert-box soft" role="status">
      {stale.updated
        ? t('warn_stale', { when: fmtDateTime(new Date(stale.updated * 1000).toISOString()) })
        : t('warn_loading')}
    </p>) : null
  if (!alerts.length) return <>{staleBox ?? <p className="alert-box ok">{empty}</p>}</>
  return (
    <>
      {staleBox}
      <ul className="warnings">
        {alerts.map((a) => (
          <li key={a.id} className={`warning ${a.severity}`}>
            <span className="ev">{a.event || t('warning')}</span>{' '}
            <span className={`sev-tag s${SEV_RANK[a.severity] ?? 0}`} title={t('warn_sev_title')}>{t('warn_issued_as', { sev: a.severity })}</span>
            {a.urgency && <span className="meta">, {a.urgency.toLowerCase()}</span>}
            <p>{a.headline}</p>
            {a.instruction && <p className="small"><b>{t('what_to_do')}</b> {a.instruction}</p>}
            <p className="meta">{t('warn_area', { area: a.area, from: a.effective ? t('warn_from', { when: fmtDateTime(a.effective) }) : '', until: a.expires ? t('warn_until', { when: fmtDateTime(a.expires) }) : '' })}
              {' '}{t('warn_issued_by', { sender: a.sender || t('warn_authorities'), fetched: a.retrieved ? t('warn_fetched', { when: fmtDateTime(a.retrieved) }) : '' })}
              {a.cancelled ? ` ${t('warn_cancelled', { when: fmtDateTime(a.cancelled) })}` : ''}</p>
          </li>
        ))}
      </ul>
    </>
  )
}

const SEV_TEXT: Record<Severity, Key> = { severe: 'sev_severe', high: 'sev_high', moderate: 'sev_moderate', low: 'sev_low', info: 'sev_info' }
const SEV_ICON: Record<Severity, string> = { severe: '‼', high: '!', moderate: '▲', low: '•', info: 'i' }
const KIND_TEXT: Record<string, Key> = { official: 'src_official', forecast: 'src_forecast', climatology: 'src_climatology',
  terrain: 'src_terrain', route: 'src_route', data: 'src_data' }

export function SeverityTag({ level }: { level: Severity }) {
  const { t } = useApp()
  return <span className={`sev ${level}`}><span aria-hidden="true">{SEV_ICON[level]}</span> {t(SEV_TEXT[level])}</span>
}

export function FindingsList({ findings, max }: { findings: Finding[]; max?: number }) {
  const { t } = useApp()
  const shown = max ? findings.slice(0, max) : findings
  return (
    <ul className="findings">
      {shown.map((f, i) => (
        <li key={i} className={`finding ${f.severity}`}>
          <div className="fhead"><SeverityTag level={f.severity} /> <b>{f.title}</b>
            {f.where && <span className="muted small"> · {f.where}</span>}
            {f.when && <span className="muted small"> · {fmtDateTime(f.when)}</span>}</div>
          <p className="small">{f.detail}</p>
          {f.advice && <p className="small"><b>{t('what_to_do')}</b> {f.advice}</p>}
          <p className="meta">{t('find_meta', { kind: KIND_TEXT[f.source_kind] ? t(KIND_TEXT[f.source_kind]) : f.source_kind, source: f.source,
            issued: f.official_severity ? t('find_issued', { sev: f.official_severity }) : '', conf: f.confidence && f.source_kind !== 'data' ? t('find_conf', { c: f.confidence }) : '' })}</p>
        </li>
      ))}
    </ul>
  )
}

export function RiskSummaryBox({ risk }: { risk: RiskSummary }) {
  const { t } = useApp()
  const main = risk.findings.filter((f) => f.kind !== 'data')
  const serious = main.filter((f) => f.severity === 'high' || f.severity === 'severe')
  return (
    <section className="risk-box" aria-label={t('risk_aria')}>
      <div className="risk-head">
        <SeverityTag level={risk.overall} />
        <span>{risk.overall === 'info' || risk.overall === 'low'
          ? t('risk_none')
          : t('risk_rated', { sev: t(SEV_TEXT[risk.overall]).toLowerCase() })}</span>
      </div>
      {serious.length > 0 && <FindingsList findings={serious} />}
      {main.length > serious.length && (
        <details><summary>{t(main.length - serious.length === 1 ? 'more_finding_one' : 'more_findings', { n: main.length - serious.length })}</summary>
          <FindingsList findings={main.filter((f) => !serious.includes(f))} /></details>
      )}
      {risk.limitations.length > 0 && (
        <div className="limits"><b>{t('risk_limits')}</b>
          <ul>{risk.limitations.map((f, i) => <li key={i} className="small">{f.title}: {f.detail}</li>)}</ul></div>
      )}
    </section>
  )
}

export function Photo({ img, alt, hero = false }: { img: ImageMeta; alt: string; hero?: boolean }) {
  const { t } = useApp()
  const [broken, setBroken] = useState(false)
  if (broken) return null
  return (
    <figure className={hero ? 'photo hero-photo' : 'photo'}>
      <img src={hero ? img.hero : img.url} alt={alt} loading={hero ? 'eager' : 'lazy'} decoding="async"
        width={img.width} height={img.height} onError={() => setBroken(true)} />
      <figcaption>
        <a href={img.page} target="_blank" rel="noreferrer" title={img.credit}>{t('photo_by', { artist: img.artist })}</a>
        {', '}{img.licence_url ? <a href={img.licence_url} target="_blank" rel="noreferrer license">{img.licence}</a> : img.licence}, Wikimedia Commons
      </figcaption>
    </figure>
  )
}

export function PlaceGrid({ places, showDistance = true }: { places: Place[]; showDistance?: boolean }) {
  const { t } = useApp()
  const imgs = useImages(places.map((p) => (p.image ? p.id : null)))
  return (
    <div className="places">
      {places.map((p) => (
        <div key={p.id} className={`place-wrap${imgs[p.id] ? ' has-photo' : ''}`}>
        {imgs[p.id] && <Photo img={imgs[p.id]!} alt={`${p.name}, ${p.district}`} />}
        <Link to={`/p/${p.id}`} className="place">
          <span className="kind">{kindLabel(t, p.kind)}</span>
          <span className="name">{p.name}</span>
          {p.heritage?.includes('World Heritage') && <span className="unesco">{t('unesco')}</span>}
          {p.description && <span className="desc">{p.description.charAt(0).toUpperCase() + p.description.slice(1)}</span>}
          <span className="meta">
            {showDistance && p.distance_km != null ? `${t('km_away', { n: p.distance_km })} · ` : `${p.district}, ${p.state} · `}
            {p.best_months?.length ? t('best_label', { m: p.best_months.slice(0, 4).join(', ') }) : p.elevation ? `${Math.round(p.elevation)} m` : ''}
          </span>
        </Link>
        </div>
      ))}
    </div>
  )
}

export function HelpList({ help, here }: { help: HelpPoint[]; here?: { lat: number; lon: number } }) {
  const { t } = useApp()
  const maps = (q: string) => here ? `https://www.google.com/maps/search/${encodeURIComponent(q)}/@${here.lat},${here.lon},13z` : '#'
  return (
    <>
      {here && (
        <div className="chips" style={{ marginBottom: '.7rem' }}>
          <a className="chip" href={maps('hospital')} target="_blank" rel="noreferrer">{t('help_hosp_map')}</a>
          <a className="chip" href={maps('police station')} target="_blank" rel="noreferrer">{t('help_police_map')}</a>
          <a className="chip" href={maps('pharmacy')} target="_blank" rel="noreferrer">{t('help_pharm_map')}</a>
        </div>
      )}
      {help.length > 0 ? (
        <ul className="list">{help.map((h) => <Facility key={h.id} h={h} />)}</ul>
      ) : <p className="muted">{t('help_none')}</p>}
      <p className="hint" style={{ marginTop: '.5rem' }}>{t('help_note')}</p>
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
  const { t } = useApp()
  const text = level === 'high' ? t('level_high') : level === 'medium' ? t('level_medium') : t('level_low')
  return <span className={`level ${level}`}>{text}</span>
}
