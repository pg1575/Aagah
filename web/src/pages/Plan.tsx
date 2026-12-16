import { useEffect, useState, type FormEvent } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { api, ApiError, type Plan as PlanT, type PlanRequest, type SearchHit, type Trip } from '../lib/api'
import { useApp } from '../lib/app'
import { KIND_LABEL, todayISO } from '../lib/format'
import { ErrorBox, Page } from '../components/Layout'
import { SearchBox } from '../components/SearchBox'
import { DaysView, Overview, PackingView, PlanHeader, PlanTabs, RouteView, type Tab } from '../components/PlanView'
import { AiNote, AiPlanBox, AskTrip, type AiNoteT } from '../components/AiBits'

const INTERESTS = ['nature', 'heritage', 'spiritual', 'museum', 'garden']
const DRAFT = 'aagah.plan.draft'
// the form and the last plan, so going to a place page and back brings them back (this tab only)
const LAST = 'aagah.plan.last'
type Place = { ref: string; label: string } | null
interface Last { to: Place; from: Place; form: typeof DEFAULT_FORM; plan: PlanT | null; note: AiNoteT | null; tab: Tab }
const DEFAULT_FORM = { start: todayISO(14), days: 4, adults: 2, children: 0, seniors: 0, mode: 'road' as PlanRequest['mode'],
  interests: ['nature', 'heritage', 'spiritual'], pace: 'balanced' as PlanRequest['pace'], max_altitude_m: '', vehicle: 'car' as 'car' | 'motorcycle', depart_hour: '6' }

function readLast(toParam: string | null): Last | null {
  try {
    const d = JSON.parse(sessionStorage.getItem(LAST) || 'null') as Last | null
    if (!d) return null
    if (d.form.start < todayISO(0)) d.form.start = todayISO(14)         // a stale date from an old visit
    // arriving with a different destination keeps the rest of the form but not the old plan
    if (toParam && d.to?.ref !== toParam) return { ...d, to: null, plan: null, note: null, tab: 'overview' }
    return d
  } catch { return null }
}

export default function Plan() {
  const { t, user } = useApp()
  const nav = useNavigate()
  const [params] = useSearchParams()
  const [last] = useState(() => readLast(params.get('to')))
  const [to, setTo] = useState<Place>(last?.to ?? null)
  const [from, setFrom] = useState<Place>(last?.from ?? null)
  const [form, setForm] = useState(last?.form ?? DEFAULT_FORM)
  const [plan, setPlan] = useState<PlanT | null>(last?.plan ?? null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const [tab, setTab] = useState<Tab>(last?.tab ?? 'overview')
  const [saving, setSaving] = useState(false)
  const [note, setNote] = useState<AiNoteT | null>(last?.note ?? null)

  useEffect(() => {
    try { sessionStorage.setItem(LAST, JSON.stringify({ to, from, form, plan, note, tab })) } catch { /* full or blocked */ }
  }, [to, from, form, plan, note, tab])

  // prefill destination from ?to=, or bring back a plan made before signing in
  useEffect(() => {
    const ref = params.get('to')
    if (ref && ref !== to?.ref) api<{ spot: { name: string; district: string } }>(`/api/resolve?ref=${encodeURIComponent(ref)}`)
      .then((r) => setTo({ ref, label: `${r.spot.name}, ${r.spot.district}` })).catch(() => undefined)
    if (params.get('resume')) {
      try {
        const d = JSON.parse(sessionStorage.getItem(DRAFT) || 'null')
        if (d) setPlan(d)
      } catch { /* ignore */ }
    }
  }, [params])

  useEffect(() => {
    if (params.get('resume') && plan && user && !saving) save(plan)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user, plan])

  async function submit(e: FormEvent) {
    e.preventDefault()
    if (!to) { setError(new Error('Choose where you are going from the list.')); return }
    setBusy(true); setError(null)
    try {
      const body: PlanRequest = { destination: to.ref, origin: from?.ref ?? null, start: form.start, days: Number(form.days),
        adults: Number(form.adults), children: Number(form.children), seniors: Number(form.seniors), mode: form.mode,
        interests: form.interests, pace: form.pace, max_altitude_m: form.max_altitude_m ? Number(form.max_altitude_m) : null,
        vehicle: form.vehicle, depart_hour: Number(form.depart_hour) }
      const p = await api<PlanT>('/api/plan', { method: 'POST', json: body })
      setPlan(p)
      setNote(null)
      setTab('overview')
      window.scrollTo({ top: 0, behavior: 'smooth' })
    } catch (err) { setError(err) } finally { setBusy(false) }
  }

  async function save(p: PlanT) {
    if (!user) {
      try { sessionStorage.setItem(DRAFT, JSON.stringify(p)) } catch { /* ignore */ }
      nav(`/signin?next=${encodeURIComponent('/plan?resume=1')}`)
      return
    }
    setSaving(true)
    try {
      const trip = await api<Trip>('/api/trips', { method: 'POST', json: { plan: p } })
      try { sessionStorage.removeItem(DRAFT); sessionStorage.removeItem(LAST) } catch { /* ignore */ }
      nav(`/trips/${trip.id}`)
    } catch (err) {
      setError(err instanceof ApiError ? err : new Error('Could not save the trip.'))
      setSaving(false)
    }
  }

  const pick = (set: (v: { ref: string; label: string }) => void) => (h: SearchHit) =>
    set({ ref: h.ref, label: h.kind === 'pin' ? `${h.label}, ${h.sub}` : `${h.label}, ${h.sub}` })

  if (plan) {
    return (
      <Page title={`Plan: ${plan.destination.name}`}>
        <PlanHeader plan={plan} extra={
          <div className="actions">
            <button className="btn primary" onClick={() => save(plan)} disabled={saving}>{user ? t('save_trip') : t('sign_in_to_save')}</button>
            <button className="btn" onClick={() => { setPlan(null); setNote(null) }}>Change the plan</button>
          </div>} />
        {error ? <ErrorBox error={error} /> : null}
        <PlanTabs tab={tab} setTab={setTab} />
        {tab === 'overview' && <>{note && <AiNote note={note} />}<Overview plan={plan} /><AskTrip plan={plan} /></>}
        {tab === 'days' && <DaysView plan={plan} />}
        {tab === 'route' && <RouteView plan={plan} />}
        {tab === 'packing' && <PackingView plan={plan} />}
      </Page>
    )
  }

  return (
    <Page title={t('plan_title')} narrow>
      <h1>{t('plan_title')}</h1>
      <p className="muted" style={{ margin: '.4rem 0 1.2rem' }}>We check your dates against 26 years of weather records, today’s forecast and official warnings, then plan each day around them.</p>
      {error ? <ErrorBox error={error} /> : null}
      <AiPlanBox onPlan={(p, n) => {
        const r = p.request
        setPlan(p); setNote(n); setTab('overview')
        setTo({ ref: r.destination, label: `${p.destination.name}, ${p.destination.district}` })
        if (p.origin && r.origin) setFrom({ ref: r.origin, label: `${p.origin.name}, ${p.origin.district}` })
        setForm({ start: r.start, days: r.days, adults: r.adults, children: r.children, seniors: r.seniors, mode: r.mode,
          interests: r.interests, pace: r.pace, max_altitude_m: r.max_altitude_m ? String(r.max_altitude_m) : '',
          vehicle: r.vehicle ?? 'car', depart_hour: String(r.depart_hour ?? 6) })
        window.scrollTo({ top: 0, behavior: 'smooth' })
      }} />
      <form className="planform panel" onSubmit={submit}>
        <div className="wide">
          <SearchBox label={t('to')} placeholder={t('search_placeholder')} initial={to?.label ?? ''} onSelect={pick(setTo)} className="light" places />
        </div>
        <div className="wide">
          <SearchBox label={t('from')} placeholder="Where you start, for the road route" initial={from?.label ?? ''} onSelect={pick(setFrom)} places />
        </div>
        <label className="field"><span>{t('start')}</span>
          <input type="date" required min={todayISO()} value={form.start} onChange={(e) => setForm({ ...form, start: e.target.value })} /></label>
        <label className="field"><span>{t('days')}</span>
          <input type="number" min={1} max={30} required value={form.days} onChange={(e) => setForm({ ...form, days: Number(e.target.value) })} /></label>
        <fieldset className="field wide"><legend>Who is going</legend>
          <div className="people3">
            <label className="field"><span className="small">{t('adults')}</span><input type="number" min={0} max={20} value={form.adults} onChange={(e) => setForm({ ...form, adults: Number(e.target.value) })} /></label>
            <label className="field"><span className="small">{t('children')}</span><input type="number" min={0} max={20} value={form.children} onChange={(e) => setForm({ ...form, children: Number(e.target.value) })} /></label>
            <label className="field"><span className="small">{t('seniors')}</span><input type="number" min={0} max={20} value={form.seniors} onChange={(e) => setForm({ ...form, seniors: Number(e.target.value) })} /></label>
          </div>
        </fieldset>
        <fieldset className="field wide"><legend>{t('mode')}</legend>
          <div className="seg" role="group">
            {(['road', 'train', 'flight'] as const).map((m) => <button type="button" key={m} aria-pressed={form.mode === m} onClick={() => setForm({ ...form, mode: m })}>{t(m)}</button>)}
          </div>
        </fieldset>
        {form.mode === 'road' && (<>
          <fieldset className="field"><legend>{t('vehicle')}</legend>
            <div className="seg" role="group">
              {(['car', 'motorcycle'] as const).map((v) => <button type="button" key={v} aria-pressed={form.vehicle === v} onClick={() => setForm({ ...form, vehicle: v })}>{t(v)}</button>)}
            </div>
          </fieldset>
          <label className="field"><span>{t('depart_time')}</span>
            <select value={form.depart_hour} onChange={(e) => setForm({ ...form, depart_hour: e.target.value })}>
              {Array.from({ length: 24 }, (_, h) => <option key={h} value={h}>{new Date(2000, 0, 1, h).toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit' })}</option>)}
            </select>
            <span className="small muted">{t('depart_hint')}</span></label>
        </>)}
        <fieldset className="field wide"><legend>{t('interests')}</legend>
          <div className="chips">
            {INTERESTS.map((k) => (
              <button type="button" key={k} className="chip" aria-pressed={form.interests.includes(k)}
                onClick={() => setForm({ ...form, interests: form.interests.includes(k) ? form.interests.filter((x) => x !== k) : [...form.interests, k] })}>{KIND_LABEL[k]}</button>
            ))}
          </div>
        </fieldset>
        <fieldset className="field"><legend>{t('pace')}</legend>
          <div className="seg" role="group">
            {(['relaxed', 'balanced', 'packed'] as const).map((p) => <button type="button" key={p} aria-pressed={form.pace === p} onClick={() => setForm({ ...form, pace: p })}>{t(p)}</button>)}
          </div>
        </fieldset>
        <label className="field"><span>{t('highest')}</span>
          <input type="number" min={0} max={9000} step={10} value={form.max_altitude_m} placeholder="For passes and treks" onChange={(e) => setForm({ ...form, max_altitude_m: e.target.value })} /></label>
        <div className="wide actions" style={{ marginTop: 0 }}>
          <button className="btn primary" type="submit" disabled={busy}>{busy ? 'Checking weather, warnings and roads…' : t('make_plan')}</button>
        </div>
      </form>
    </Page>
  )
}
