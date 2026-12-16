import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { api, type DestinationData, type Forecast } from '../lib/api'
import { useApp } from '../lib/app'
import { KIND_LABEL, kindLabel, metres, weekIndex, weekLabel } from '../lib/format'
import { ErrorBox, Loading, Page } from '../components/Layout'
import { CompactScene } from '../components/CompactScene'
import { ForecastRow, HelpList, MonthGrid, Photo, PlaceGrid, YearStrips } from '../components/blocks'
import { useImages } from '../lib/images'
import { SafetyProfile } from '../components/SafetyProfile'
import { MapView } from '../components/MapView'

export default function Destination() {
  const { pin, qid } = useParams()
  const [params] = useSearchParams()
  const townName = params.get('name')
  const { t } = useApp()
  const [data, setData] = useState<DestinationData | null>(null)
  const [error, setError] = useState<unknown>(null)
  const [forecast, setForecast] = useState<Forecast | null | 'off'>(null)
  const [boundary, setBoundary] = useState<GeoJSON.Feature | null>(null)

  const load = useCallback(() => {
    setError(null)
    setData(null)
    api<DestinationData>(qid ? `/api/place/${qid}` : `/api/destination/${pin}${townName ? `?name=${encodeURIComponent(townName)}` : ''}`).then(setData).catch(setError)
  }, [pin, qid, townName])
  useEffect(load, [load])

  useEffect(() => {
    if (!data) return
    const { lat, lon } = data.spot
    api<Forecast>(`/api/forecast?lat=${lat}&lon=${lon}`).then(setForecast).catch(() => setForecast('off'))
    api<GeoJSON.Feature>(`/api/boundary?lat=${lat}&lon=${lon}`).then(setBoundary).catch(() => setBoundary(null))
  }, [data])

  const heroImg = useImages([data?.place?.image ? data.place.id : null])[data?.place?.id ?? '']
  const week = weekIndex(new Date())
  const points = useMemo(() => data ? [
    { lat: data.spot.lat, lon: data.spot.lon, label: data.spot.name, kind: 'dest' as const },
    ...data.places.slice(0, 12).map((p) => ({ lat: p.lat, lon: p.lon, label: p.name, kind: 'place' as const })),
    ...data.help.filter((h) => h.kind === 'hospital' || h.kind === 'police').map((h) => ({ lat: h.lat, lon: h.lon, label: h.name, kind: 'help' as const })),
  ] : [], [data])

  if (error) return <Page title={t('not_found')}><ErrorBox error={error} retry={load} /></Page>
  if (!data) return <Page><Loading lines={6} /></Page>
  const s = data.spot
  const now = { rainy: data.climate.rainy[week], heavy: data.climate.heavy[week], hot: data.climate.hot[week], cold: data.climate.cold[week] }

  return (
    <Page title={s.name}>
      {heroImg && data.place && <Photo img={heroImg} alt={`${data.place.name}, ${s.district}, ${s.state}`} hero />}
      <div className="dest-head">
        <div>
          <p className="where">{data.place ? `${data.place.kind in KIND_LABEL ? kindLabel(t, data.place.kind) : t('place')} · ` : ''}{t('pin_label', { pin: s.pin })}{data.offices.length ? `, ${data.offices.slice(0, 3).join(', ')}` : ''}</p>
          <h1>{s.name}</h1>
          <p className="muted" style={{ fontSize: '1.1rem' }}>{s.district}, {s.state}</p>
          {data.place?.description && <p style={{ marginTop: '.4rem' }}>{data.place.description.charAt(0).toUpperCase() + data.place.description.slice(1)}</p>}
          <dl className="facts">
            {s.elevation != null && <div><dt>{t('dest_height')}</dt><dd>{metres(s.elevation)}</dd></div>}
            <div><dt>{t('best_months')}</dt><dd>{data.best_months.join(', ')}</dd></div>
          </dl>
          <div className="actions">
            <Link className="btn primary" to={`/plan?to=${encodeURIComponent(qid || (townName ? `${s.pin}|${townName}` : s.pin))}`}>{t('plan_here')}</Link>
            {data.place?.heritage && <span className="chip">{data.place.heritage.split('|')[0]}</span>}
          </div>
        </div>
        <CompactScene cell={s.cell} week={week} label={s.name} />
      </div>

      <section className="section">
        <h2>{t('this_year')}: {weekLabel(week)}</h2>
        <p style={{ margin: '.3rem 0 .8rem', fontSize: '1.08rem' }}>
          {t('dest_now', { r: now.rainy, h: now.heavy, hot: now.hot, c: now.cold })}
        </p>
        <YearStrips weeks={data.climate} />
      </section>

      <section className="section">
        <h2>{t('best_months')}</h2>
        <p className="muted" style={{ margin: '.2rem 0 .7rem' }}>{t('dest_scored')}</p>
        <MonthGrid months={data.months} best={data.best_months} />
      </section>

      <section className="section">
        <h2>{t('forecast')}</h2>
        {forecast === null ? <div className="skeleton" style={{ height: 120, marginTop: 8 }} /> : forecast === 'off'
          ? <p className="muted">{t('dest_no_fc')}</p>
          : <ForecastRow days={forecast.days} source={forecast.source} fetched={forecast.fetched} />}
      </section>

      <section className="section">
        <h2>{t('safety_here')}</h2>
        <div style={{ marginTop: '.6rem' }}><SafetyProfile lat={s.lat} lon={s.lon} cell={s.cell} elevation={s.elevation} place={`${s.name}, ${s.district}`} /></div>
      </section>

      <section className="section">
        <h2>{t('map')}</h2>
        <div style={{ marginTop: '.6rem' }}><MapView center={s} points={points} boundary={boundary} zoom={9.5} /></div>
        <p className="hint">{t('dest_map_hint', { name: s.name })}</p>
      </section>

      {data.places.length > 0 && (
        <section className="section">
          <h2>{t('nearby')}</h2>
          <div style={{ marginTop: '.6rem' }}><PlaceGrid places={data.places} /></div>
        </section>
      )}

      <section className="section">
        <h2>{t('help_nearby')}</h2>
        <div style={{ marginTop: '.6rem' }}><HelpList help={data.help} here={s} /></div>
      </section>
    </Page>
  )
}
