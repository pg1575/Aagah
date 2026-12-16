// One official warning: the message as issued, its lifecycle, the earlier and later messages, and the area on a map.
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, type AlertDetail as Detail } from '../lib/api'
import { useApp } from '../lib/app'
import { ErrorBox, Loading, Page } from '../components/Layout'
import { StatusChip } from '../components/blocks'
import { MapView } from '../components/MapView'
import { fmtDateTime } from '../lib/format'

export default function AlertDetail() {
  const { id = '' } = useParams()
  const { t } = useApp()
  const [a, setA] = useState<Detail | null>(null)
  const [error, setError] = useState<unknown>(null)

  useEffect(() => {
    setA(null); setError(null)
    api<Detail>(`/api/alerts/${encodeURIComponent(id)}`).then(setA).catch(setError)
  }, [id])

  const rings = a?.polygons ?? []
  const boundary: GeoJSON.Feature | null = rings.length
    ? { type: 'Feature', properties: {}, geometry: { type: 'MultiPolygon', coordinates: rings.map((r) => [r]) } } : null
  const center = rings.length
    ? (() => { const pts = rings.flat(); return { lon: pts.reduce((s, p) => s + p[0], 0) / pts.length, lat: pts.reduce((s, p) => s + p[1], 0) / pts.length } })()
    : a?.bbox ? { lon: (a.bbox[0] + a.bbox[2]) / 2, lat: (a.bbox[1] + a.bbox[3]) / 2 } : null
  const when = (s: string | null | undefined) => (s ? fmtDateTime(s) : '—')

  return (
    <Page title={a?.event || t('al_title')} narrow>
      <p className="small"><Link to="/alerts">← {t('al_back')}</Link></p>
      {error ? <ErrorBox error={error} /> : !a ? <Loading lines={6} /> : (
        <article className={`alert-detail warning ${a.severity}${a.status && a.status !== 'active' ? ' off' : ''}`}>
          <h1 style={{ marginBottom: '.3rem' }}>{a.event || 'Warning'}</h1>
          <p>
            {a.status && <StatusChip status={a.status} />}{' '}
            <span className="meta">{t('al_severity')}: <b>{a.severity}</b>{a.urgency ? ` · ${a.urgency}` : ''}{a.certainty ? ` · ${a.certainty}` : ''}</span>
          </p>
          {a.status === 'updated' && a.replaced_by && (
            <p className="alert-box warn">{t('al_st_updated')}. <Link to={`/alerts/${a.replaced_by}`}>{t('al_see_newer')}</Link></p>
          )}
          {a.status === 'cancelled' && <p className="alert-box">{t('al_st_cancelled')}.</p>}
          {a.status === 'exercise' && <p className="alert-box">{t('al_st_exercise')}.</p>}
          <p className="lead" style={{ margin: '.8rem 0' }}>{a.headline}</p>
          {a.description && a.description !== a.headline && <p>{a.description}</p>}
          {a.instruction && a.status !== 'cancelled' && <p style={{ marginTop: '.6rem' }}><b>{t('al_what_to_do')}:</b> {a.instruction}</p>}
          <dl className="kv" style={{ marginTop: ".9rem" }}>
            <dt>{t('al_area')}</dt><dd>{a.area || '—'}</dd>
            <dt>{t('al_issued_by')}</dt><dd>{a.sender || '—'}</dd>
            <dt>{t('al_sent')}</dt><dd>{when(a.sent)}</dd>
            <dt>{t('al_from')}</dt><dd>{when(a.effective)}</dd>
            <dt>{t('al_until')}</dt><dd>{when(a.expires)}</dd>
            {a.first_seen && <><dt>{t('al_first_seen')}</dt><dd>{when(a.first_seen)}</dd></>}
          </dl>
          {center && <div style={{ marginTop: '1rem' }}><MapView center={center} boundary={boundary} zoom={rings.length ? 7 : 6} height={320} /></div>}
          {a.chain.length > 0 && (
            <section style={{ marginTop: '1.2rem' }}>
              <h2>{t('al_chain')}</h2>
              <ul className="chain">
                {a.chain.map((c) => (
                  <li key={c.id}>
                    <span className="meta">{c.relation === 'earlier' ? t('al_earlier') : t('al_later')} · {when(c.sent)} · {c.msg_type} · {c.severity}</span>{' '}
                    <StatusChip status={c.status} />
                    <p><Link to={`/alerts/${c.id}`}>{c.headline || c.id}</Link></p>
                  </li>
                ))}
              </ul>
            </section>
          )}
          <p className="small muted" style={{ marginTop: '1rem' }}>
            {a.source}{a.cap_id ? `, message ${a.cap_id}` : ''}.{' '}
            {a.source_url && <a href={a.source_url} target="_blank" rel="noopener noreferrer">{t('al_original')}</a>}
          </p>
        </article>
      )}
    </Page>
  )
}
