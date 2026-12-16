// Which outside sources Aagah depends on, and whether they have been answering.
import { useEffect, useState } from 'react'
import { api, type DataSource } from '../lib/api'
import { useApp } from '../lib/app'
import { ErrorBox, Loading, Page } from '../components/Layout'
import { fmtDateTime } from '../lib/format'

const LABEL = { ok: 'src_ok', degraded: 'src_degraded', down: 'src_down', not_checked: 'src_not_checked' } as const

export default function Sources() {
  const { t } = useApp()
  const [list, setList] = useState<DataSource[] | null>(null)
  const [error, setError] = useState<unknown>(null)
  useEffect(() => {
    const load = () => api<{ sources: DataSource[] }>('/api/sources').then((r) => setList(r.sources)).catch(setError)
    load()
    const id = window.setInterval(load, 30000)
    return () => window.clearInterval(id)
  }, [])
  const when = (s: number | null) => (s ? fmtDateTime(new Date(s * 1000).toISOString()) : '—')
  return (
    <Page title={t('src_title')} narrow>
      <h1>{t('src_title')}</h1>
      <p className="muted" style={{ margin: '.4rem 0 1rem' }}>{t('src_intro')}</p>
      {error ? <ErrorBox error={error} /> : !list ? <Loading lines={4} /> : (
        <ul className="sources">
          {list.map((s) => (
            <li key={s.key} className={`source src-${s.status}`}>
              <div className="source-head">
                <b>{s.name}</b>
                <span className={`status-chip src-chip-${s.status}`}>{t(LABEL[s.status])}</span>
              </div>
              {s.official && <p className="small">{t('src_official')}</p>}
              <dl className="kv" style={{ marginTop: ".9rem" }}>
                <dt>{t('src_used_for')}</dt><dd>{s.used_for}</dd>
                <dt>{t('src_licence')}</dt><dd>{s.licence}</dd>
                <dt>{t('src_last_ok')}</dt><dd>{when(s.last_ok)}</dd>
                {s.last_error && <><dt>{t('src_last_error')}</dt><dd>{s.last_error} ({when(s.last_error_at)})</dd></>}
              </dl>
              <p className="small"><a href={s.url} target="_blank" rel="noopener noreferrer">{s.url.replace('https://', '')}</a></p>
            </li>
          ))}
        </ul>
      )}
    </Page>
  )
}
