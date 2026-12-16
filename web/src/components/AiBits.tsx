// The AI planner and trip assistant. Both appear only when the server has Claude switched on.
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { api, type Plan } from '../lib/api'
import { ErrorBox } from './Layout'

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

const EXAMPLES = [
  'Five relaxed days in Munnar with my parents in July, driving from Kochi',
  'A week in Ladakh in September, two friends, we love monasteries',
  'Weekend in Rishikesh from Delhi with two kids next month',
]

export function AiPlanBox({ onPlan }: { onPlan: (plan: Plan, note: AiNoteT) => void }) {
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
      <label className="field"><span>Describe your trip</span>
        <textarea rows={3} required minLength={8} maxLength={1200} value={text} onChange={(e) => setText(e.target.value)}
          placeholder={EXAMPLES[0]} /></label>
      <div className="chips">
        {EXAMPLES.slice(1).map((x) => <button type="button" key={x} className="chip" onClick={() => setText(x)}>{x}</button>)}
      </div>
      {error ? <ErrorBox error={error} /> : null}
      <div className="actions" style={{ marginTop: 0 }}>
        <button className="btn primary" type="submit" disabled={busy || text.trim().length < 8}>
          {busy ? 'Reading your trip, then checking weather and roads…' : 'Plan it for me'}</button>
      </div>
      <p className="hint">Claude turns your words into the settings below; the plan itself comes from weather records, forecasts and official warnings. Or fill in the form yourself.</p>
    </form>
  )
}

export function AiNote({ note }: { note: AiNoteT }) {
  return (
    <section className="ai-note" aria-label="Summary written by Claude">
      <p>{note.summary}</p>
      <p className="hint">
        Written by Claude from this plan. We read your trip as {note.understood.destination}
        {note.understood.origin ? `, from ${note.understood.origin}` : ''}
        {note.understood.assumed.length ? `; we assumed: ${note.understood.assumed.join('; ')}` : ''}. Change anything with “Change the plan”.
      </p>
    </section>
  )
}

interface Turn { role: 'user' | 'assistant'; content: string }
const ASK_IDEAS = ['Is this trip all right for someone over 60?', 'Where is the nearest hospital?', 'What if it rains on day 2?']

export function AskTrip({ plan }: { plan: Plan }) {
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
      <h2>Ask about this trip</h2>
      <div className="ask" aria-live="polite">
        {turns.map((t, i) => <p key={i} className={`turn ${t.role}`}>{t.content}</p>)}
        {busy && <p className="turn assistant muted">Looking at your plan…</p>}
        <div ref={end} />
      </div>
      {turns.length === 0 && (
        <div className="chips" style={{ marginBottom: '.6rem' }}>
          {ASK_IDEAS.map((x) => <button key={x} type="button" className="chip" onClick={() => ask(x)} disabled={busy}>{x}</button>)}
        </div>
      )}
      {error ? <ErrorBox error={error} /> : null}
      <form onSubmit={(e) => { e.preventDefault(); ask(q) }} style={{ display: 'flex', gap: '.5rem' }}>
        <input aria-label="Your question" value={q} onChange={(e) => setQ(e.target.value)} maxLength={600} placeholder="Ask anything about this trip" style={{ flex: 1 }} />
        <button className="btn primary" type="submit" disabled={busy || !q.trim()}>Ask</button>
      </form>
      <p className="hint">Answers by Claude from your plan, nearby help points, places and official warnings. In an emergency call 112.</p>
    </section>
  )
}
