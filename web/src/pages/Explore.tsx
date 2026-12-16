import { useEffect, useMemo, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { api, type Place } from '../lib/api'
import { useApp } from '../lib/app'
import { MONTHS, kindLabel } from '../lib/format'
import { ErrorBox, Page } from '../components/Layout'
import { PlaceGrid } from '../components/blocks'
import { SearchBox, hitTarget } from '../components/SearchBox'
import { MapView } from '../components/MapView'

const KINDS = ['destination', 'nature', 'heritage', 'spiritual', 'museum', 'garden']

export default function Explore() {
  const { t } = useApp()
  const nav = useNavigate()
  const [params, setParams] = useSearchParams()
  const month = Number(params.get('month') || new Date().getMonth() + 1)
  const state = params.get('state') || ''
  const kind = params.get('kind') || ''
  const [states, setStates] = useState<string[]>([])
  const [places, setPlaces] = useState<Place[] | null>(null)
  const [total, setTotal] = useState(0)
  const [error, setError] = useState<unknown>(null)
  const [limit, setLimit] = useState(24)

  useEffect(() => { api<{ states: string[] }>('/api/states').then((r) => setStates(r.states)).catch(() => undefined) }, [])
  useEffect(() => { setLimit(24) }, [month, state, kind])
  useEffect(() => {
    setError(null)
    const q = new URLSearchParams({ month: String(month), limit: String(limit) })
    if (state) q.set('state', state)
    if (kind) q.set('kind', kind)
    api<{ places: Place[]; total: number }>(`/api/places?${q}`).then((r) => { setPlaces(r.places); setTotal(r.total) }).catch(setError)
  }, [month, state, kind, limit])

  function set(k: string, v: string) {
    const p = new URLSearchParams(params)
    if (v) p.set(k, v); else p.delete(k)
    setParams(p, { replace: true })
  }

  const points = useMemo(() => (places ?? []).map((p) => ({ lat: p.lat, lon: p.lon, label: p.name, kind: 'place' as const })), [places])

  return (
    <Page title={t('nav_explore')}>
      <h1>{t('exp_title', { month: MONTHS[month - 1] })}</h1>
      <p className="muted" style={{ margin: '.4rem 0 1rem', maxWidth: '40rem' }}>
        {t('exp_intro', { places: total ? t('exp_n_places', { n: total.toLocaleString('en-IN') }) : t('exp_places') })}
      </p>
      <SearchBox placeholder={t('search_placeholder')} onSelect={(h) => nav(hitTarget(h))} />
      <div className="panel" style={{ marginTop: '1rem', display: 'grid', gap: '.9rem' }}>
        <div style={{ display: 'grid', gap: '.8rem', gridTemplateColumns: 'repeat(auto-fit, minmax(12rem, 1fr))' }}>
          <label className="field"><span>{t('exp_month')}</span>
            <select value={month} onChange={(e) => set('month', e.target.value)}>
              {MONTHS.map((m, i) => <option key={m} value={i + 1}>{m}</option>)}
            </select>
          </label>
          <label className="field"><span>{t('exp_state')}</span>
            <select value={state} onChange={(e) => set('state', e.target.value)}>
              <option value="">{t('alerts_india')}</option>
              {states.map((s) => <option key={s} value={s}>{s}</option>)}
            </select>
          </label>
        </div>
        <div className="chips" role="group" aria-label={t('exp_kind')}>
          <button className="chip" aria-pressed={!kind} onClick={() => set('kind', '')}>{t('exp_everything')}</button>
          {KINDS.map((k) => <button key={k} className="chip" aria-pressed={kind === k} onClick={() => set('kind', k)}>{kindLabel(t, k)}</button>)}
        </div>
      </div>

      {error ? <ErrorBox error={error} /> : (
        <>
          {places && places.length > 0 && <div style={{ marginTop: '1.2rem' }}><MapView center={{ lat: 22.5, lon: 80 }} zoom={3.6} points={points} height={320} /></div>}
          <div style={{ marginTop: '1.2rem' }}>
            {places === null ? <div className="skeleton" style={{ height: 300 }} /> : places.length === 0
              ? <p className="empty">{t('exp_none')}</p>
              : <PlaceGrid places={places} showDistance={false} />}
          </div>
          {places && places.length < total && (
            <div className="actions"><button className="btn" onClick={() => setLimit((l) => l + 24)}>{t('show_more')}</button></div>
          )}
        </>
      )}
    </Page>
  )
}
