// The AI planner and trip assistant. Both appear only when the server has Claude switched on.
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { api, type Plan } from '../lib/api'
import { ErrorBox } from './Layout'
import { useApp } from '../lib/app'

let status: Promise<boolean> | null = null
export function useAiEnabled(): boolean {
  const [on, setOn] = useState(false)
  useEffect(() => {
    status ??= api<{ enabled: boolean }>('/api/ai/status').then((r) => r.enabled).catch(() => false)
    status.then(setOn)
  }, [])
  return on
}

export interface AiNoteT { summary: string; understood: { destination: string; origin: string | null; assumed: string[] } }

const EXAMPLES = ['ai_ex1', 'ai_ex2', 'ai_ex3'] as const

export function AiPlanBox({ onPlan }: { onPlan: (plan: Plan, note: AiNoteT) => void }) {
  const { t } = useApp()
  const on = useAiEnabled()
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)
  if (!on) return null

  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true); setError(null)
    try {
      const r = await api<{ plan: Plan } & AiNoteT>('/api/ai/plan', { method: 'POST', json: { text } })
      onPlan(r.plan, { summary: r.summary, understood: r.understood })
    } catch (err) { setError(err) } finally { setBusy(false) }
  }

  return (
    <form className="panel ai-box" onSubmit={submit}>
      <label className="field"><span>{t('ai_describe')}</span>
        <textarea rows={3} required minLength={8} maxLength={1200} value={text} onChange={(e) => setText(e.target.value)}
          placeholder={t(EXAMPLES[0])} /></label>
      <div className="chips">
        {EXAMPLES.slice(1).map((x) => <button type="button" key={x} className="chip" onClick={() => setText(t(x))}>{t(x)}</button>)}
      </div>
      {error ? <ErrorBox error={error} /> : null}
      <div className="actions" style={{ marginTop: 0 }}>
        <button className="btn primary" type="submit" disabled={busy || text.trim().length < 8}>
          {busy ? t('ai_busy') : t('ai_plan_it')}</button>
      </div>
      <p className="hint">{t('ai_hint')}</p>
    </form>
  )
}

export function AiNote({ note }: { note: AiNoteT }) {
  const { t } = useApp()
  return (
    <section className="ai-note" aria-label={t('ai_note_aria')}>
      <p>{note.summary}</p>
      <p className="hint">
        {t('ai_note', { dest: note.understood.destination,
          origin: note.understood.origin ? t('ai_from', { o: note.understood.origin }) : '',
          assumed: note.understood.assumed.length ? t('ai_assumed', { a: note.understood.assumed.join('; ') }) : '' })}
      </p>
    </section>
  )
}

interface Turn { role: 'user' | 'assistant'; content: string }
const ASK_IDEAS = ['ask_ex1', 'ask_ex2', 'ask_ex3'] as const

export function AskTrip({ plan }: { plan: Plan }) {
  const { t } = useApp()
  const on = useAiEnabled()
  const [turns, setTurns] = useState<Turn[]>([])
  const [q, setQ] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const end = useRef<HTMLDivElement>(null)
  useEffect(() => { end.current?.scrollIntoView({ block: 'nearest' }) }, [turns])
  if (!on) return null

  async function ask(question: string) {
    if (!question.trim()) return
    setBusy(true); setError(null)
    const history = turns
    setTurns([...history, { role: 'user', content: question }])
    setQ('')
    try {
      const r = await api<{ answer: string }>('/api/ai/ask', { method: 'POST', json: { question, plan, history } })
      setTurns([...history, { role: 'user', content: question }, { role: 'assistant', content: r.answer }])
    } catch (err) { setError(err); setTurns(history); setQ(question) } finally { setBusy(false) }
  }

  return (
    <section className="section">
      <h2>{t('ask_title')}</h2>
      <div className="ask" aria-live="polite">
        {turns.map((x, i) => <p key={i} className={`turn ${x.role}`}>{x.content}</p>)}
        {busy && <p className="turn assistant muted">{t('ask_busy')}</p>}
        <div ref={end} />
      </div>
      {turns.length === 0 && (
        <div className="chips" style={{ marginBottom: '.6rem' }}>
          {ASK_IDEAS.map((x) => <button key={x} type="button" className="chip" onClick={() => ask(t(x))} disabled={busy}>{t(x)}</button>)}
        </div>
      )}
      {error ? <ErrorBox error={error} /> : null}
      <form onSubmit={(e) => { e.preventDefault(); ask(q) }} style={{ display: 'flex', gap: '.5rem' }}>
        <input aria-label={t('ask_q_aria')} value={q} onChange={(e) => setQ(e.target.value)} maxLength={600} placeholder={t('ask_ph')} style={{ flex: 1 }} />
        <button className="btn primary" type="submit" disabled={busy || !q.trim()}>{t('ask_btn')}</button>
      </form>
      <p className="hint">{t('ask_hint')}</p>
    </section>
  )
}
