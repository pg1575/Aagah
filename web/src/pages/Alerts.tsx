// Alert centre: warnings in force, warnings where I am, and the history of every warning seen, with filters.
import { useEffect, useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api, type Alert, type AlertHistory } from '../lib/api'
import { useApp } from '../lib/app'
import type { Key } from '../lib/strings'
import { ErrorBox, Page } from '../components/Layout'
import { WarningsList } from '../components/blocks'
import { subscribePush } from '../lib/offline'
import { fmtDateTime } from '../lib/format'

type Tab = 'now' | 'near' | 'history'
const SEVERITIES = ['Extreme', 'Severe', 'Moderate', 'Minor'] as const
const STATUSES = ['all', 'active', 'updated', 'cancelled', 'expired', 'exercise'] as const

export default function Alerts() {
  const { t, user } = useApp()
  const [params, setParams] = useSearchParams()
  const tab = (['now', 'near', 'history'].includes(params.get('tab') ?? '') ? params.get('tab') : 'now') as Tab
  const sev = params.getAll('severity')
  const type = params.get('type') ?? ''
  const q = params.get('q') ?? ''
  const status = params.get('status') ?? 'all'
  const days = Number(params.get('days') ?? 7) || 7

  const [live, setLive] = useState<Alert[] | null>(null)
  const [hist, setHist] = useState<AlertHistory | null>(null)
  const [updated, setUpdated] = useState<number | null>(null)
  const [error, setError] = useState<unknown>(null)
  const [pos, setPos] = useState<{ lat: number; lon: number } | null>(null)
  const [push, setPush] = useState<string | null>(null)
  const [text, setText] = useState(q)
  useEffect(() => { setText((cur) => (cur.trim() === q.trim() ? cur : q)) }, [q])

  // Always start from the address bar as it is now, not from a copy kept by an earlier render (a delayed search
  // would otherwise put back a filter that was just switched off).
  function set(changes: Record<string, string | string[] | null>) {
    const next = new URLSearchParams(window.location.search)
    for (const [k, v] of Object.entries(changes)) {
      next.delete(k)
      if (Array.isArray(v)) v.forEach((x) => next.append(k, x))
      else if (v) next.set(k, v)
    }
    if (next.toString() !== window.location.search.replace(/^\?/, '')) setParams(next, { replace: true })
  }

  // typing waits a moment before it filters
  useEffect(() => { const id = window.setTimeout(() => set({ q: text.trim() ? text : null }), 300); return () => window.clearTimeout(id) }, [text])  // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    setError(null)
    if (tab === 'history') {
      setHist(null)
      // "All" leaves out drills and tests; pick that status to see them
      const u = new URLSearchParams({ days: String(days), limit: '200' })
      if (status !== 'all') u.set('status', status)
      sev.forEach((s) => u.append('severity', s))
      if (type) u.set('event', type)
      if (q) u.set('q', q)
      api<AlertHistory>(`/api/alerts/history?${u}`).then((r) => { setHist(r); setUpdated(r.updated) }).catch(setError)
      return
    }
    setLive(null)
    if (tab === 'near') {
      if (!pos) {
        if (!navigator.geolocation) { setError(new Error('This browser cannot share your location.')); setLive([]); return }
        navigator.geolocation.getCurrentPosition((p) => setPos({ lat: p.coords.latitude, lon: p.coords.longitude }),
          () => { setError(new Error('Turn on location to see warnings where you are.')); setLive([]) }, { timeout: 10000 })
        return
      }
      api<{ alerts: Alert[]; updated: number }>(`/api/alerts?lat=${pos.lat}&lon=${pos.lon}`).then((r) => { setLive(r.alerts); setUpdated(r.updated) }).catch(setError)
    } else {
      api<{ alerts: Alert[]; updated: number }>('/api/alerts?limit=300').then((r) => { setLive(r.alerts); setUpdated(r.updated) }).catch(setError)
    }
  }, [tab, pos, tab === 'history' ? params.toString() : ''])  // eslint-disable-line react-hooks/exhaustive-deps

  // filters for the live lists run here; history is filtered on the server
  const shown = useMemo(() => {
    if (tab === 'history') return hist?.items ?? null
    if (!live) return null
    const needle = q.trim().toLowerCase()
    return live.filter((a) => (!sev.length || sev.includes(a.severity)) && (!type || a.event === type) &&
      (!needle || `${a.area} ${a.headline} ${a.event} ${a.sender}`.toLowerCase().includes(needle)))
  }, [tab, live, hist, q, type, sev.join()])  // eslint-disable-line react-hooks/exhaustive-deps

  const types = useMemo(() => {
    if (tab === 'history') return Object.keys(hist?.facets.event ?? {}).filter((e) => e !== 'Not stated')
    return [...new Set((live ?? []).map((a) => a.event).filter(Boolean))].sort()
  }, [tab, live, hist])
  const counts = useMemo(() => {
    if (tab === 'history') return hist?.facets.severity ?? {}
    const c: Record<string, number> = {}
    for (const a of live ?? []) c[a.severity] = (c[a.severity] ?? 0) + 1
    return c
  }, [tab, live, hist])
  const filtered = sev.length > 0 || !!type || !!q || (tab === 'history' && (status !== 'all' || days !== 7))

  async function enablePush() {
    const r = await subscribePush().catch(() => 'unsupported' as const)
    setPush(r === 'ok' ? 'Notifications are on. We will tell you when a warning covers one of your trips.'
      : r === 'denied' ? 'Notifications are blocked for Aagah in your browser settings.' : 'This browser cannot receive notifications. Install Aagah to your home screen and try again.')
  }

  return (
    <Page title={t('al_title')}>
      <h1>{t('al_title')}</h1>
      <p className="muted" style={{ margin: '.4rem 0 1rem', maxWidth: '44rem' }}>{t('al_intro')}</p>
      <div className="section-head">
        <div className="seg" role="group" aria-label="Which warnings">
          <button aria-pressed={tab === 'now'} onClick={() => set({ tab: null })}>{t('al_tab_now')}</button>
          <button aria-pressed={tab === 'near'} onClick={() => set({ tab: 'near' })}>{t('al_tab_near')}</button>
          <button aria-pressed={tab === 'history'} onClick={() => set({ tab: 'history' })}>{t('al_tab_history')}</button>
        </div>
        {user && <button className="btn small" onClick={enablePush}>Notify me about my trips</button>}
      </div>
      {push && <p className="alert-box ok">{push}</p>}

      <div className="alert-filters">
        <label className="grow">
          <span className="sr-only">{t('al_search')}</span>
          <input type="search" value={text} placeholder={t('al_search')} onChange={(e) => setText(e.target.value)} />
        </label>
        <div className="chips" role="group" aria-label={t('al_severity')}>
          {SEVERITIES.map((s) => (
            <button key={s} className={`chip sev-${s}`} aria-pressed={sev.includes(s)}
              onClick={() => {
                const cur = new URLSearchParams(window.location.search).getAll('severity')
                set({ severity: cur.includes(s) ? cur.filter((x) => x !== s) : [...cur, s] })
              }}>
              {s}{counts[s] ? ` · ${counts[s]}` : ''}
            </button>
          ))}
        </div>
        <label>
          <span className="sr-only">{t('al_type')}</span>
          <select value={type} onChange={(e) => set({ type: e.target.value || null })}>
            <option value="">{t('al_any_type')}</option>
            {types.map((e) => <option key={e} value={e}>{e}</option>)}
            {type && !types.includes(type) && <option value={type}>{type}</option>}
          </select>
        </label>
        {tab === 'history' && (
          <>
            <label>
              <span className="sr-only">{t('al_status')}</span>
              <select value={status} onChange={(e) => set({ status: e.target.value === 'all' ? null : e.target.value })}>
                {STATUSES.map((s) => <option key={s} value={s}>{s === 'all' ? `${t('al_status')}: ${t('al_all')}` : t(`al_st_${s}` as Key)}{hist?.facets.status[s] ? ` (${hist.facets.status[s]})` : ''}</option>)}
              </select>
            </label>
            <label>
              <span className="sr-only">{t('al_period')}</span>
              <select value={days} onChange={(e) => set({ days: e.target.value === '7' ? null : e.target.value })}>
                {[1, 3, 7, 30, 90].map((n) => <option key={n} value={n}>{t('al_last_days', { n })}</option>)}
              </select>
            </label>
          </>
        )}
        {filtered && <button className="btn small" onClick={() => { setText(''); setParams(new URLSearchParams(tab === 'now' ? '' : `tab=${tab}`), { replace: true }) }}>{t('al_clear')}</button>}
      </div>

      {error ? <ErrorBox error={error} /> : null}
      <p className="muted small" style={{ margin: '.6rem 0' }} aria-live="polite">
        {shown ? t('al_count', { n: tab === 'history' ? hist?.total ?? 0 : shown.length }) : ''}
        {updated ? ` · checked ${fmtDateTime(new Date(updated * 1000).toISOString())}` : ''}
      </p>
      <div>
        {shown === null ? <div className="skeleton" style={{ height: 240 }} />
          : shown.length === 0 && filtered ? <p className="alert-box">{t('al_none_match')}</p>
            : <WarningsList alerts={shown} empty={tab === 'near' ? 'No official warning covers where you are right now.' : tab === 'history' ? 'No warnings seen in this period.' : 'No warnings in force right now.'} />}
      </div>
      <p className="alert-box warn" style={{ marginTop: '1rem' }}>{t('al_not_safe')}</p>
      <p className="small muted" style={{ marginTop: '.6rem' }}><Link to="/status">{t('src_title')}</Link></p>
    </Page>
  )
}
