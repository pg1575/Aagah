// Operations page for staff (roles from AAGAH_ADMIN_EMAILS). Counts and source health only; no traveller data.
import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, ApiError } from '../lib/api'
import { useApp } from '../lib/app'
import { fmtDateTime } from '../lib/format'
import { ErrorBox, Loading, Page } from '../components/Layout'

type Source = { key: string; name: string; data: string; status: string; last_ok: string | null; last_error: string | null; failures: number; error: string; calls: number; errors_total: number }
type Status = {
  you: { email: string; role: string; can_refresh: boolean }; generated: string; sources: Source[]
  warnings: { active: number; cancelled: number; stale: boolean; updated: number; by_severity: Record<string, number>; by_issuer: Record<string, number>; without_geometry: number; failed_to_load: number }
  notifications_24h: { purpose: string; status: string; count: number }[]
  recent_failures: { when: string; channel: string; purpose: string; target: string; attempts: number; detail: string }[]
  checkins: { running: number; due: number; contacts_told: number }; trips: { on_now: number; starting_16_days: number }; users: number
  ai: { enabled: boolean; model: string | null; calls: number; errors: number; input_tokens: number; output_tokens: number }
  images: { licences_shipped: number; usable: number }; integrations: Record<string, string | boolean | null>
  audit: { when: string; actor: string; role: string; action: string; detail: string }[]
  reports_pending: number; can_moderate: boolean
}
type Rep = { id: number; kind_label: string; text: string; place: string | null; created: string; flags: string[]; lat: number; lon: number }
const STATUS_TEXT: Record<string, string> = { ok: 'Working', degraded: 'Degraded', down: 'Down', unknown: 'Not used yet' }

export default function Admin() {
  const { user, loading } = useApp()
  const [d, setD] = useState<Status | null>(null)
  const [err, setErr] = useState<unknown>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const [reps, setReps] = useState<Rep[]>([])
  const load = useCallback(() => {
    api<Status>('/api/admin/status').then((x) => { setD(x); if (x.can_moderate) api<{ reports: Rep[] }>('/api/admin/reports').then((r) => setReps(r.reports)).catch(() => undefined) }).catch(setErr)
  }, [])
  useEffect(() => { if (user) load() }, [user, load])
  if (loading) return <Page><Loading /></Page>
  if (!user) return <Page narrow><p>Sign in with a staff account.</p><Link className="btn primary" to="/signin?next=/admin">Sign in</Link></Page>
  if (err) return <Page narrow>{err instanceof ApiError && err.status === 404 ? <p>This page is only for Aagah staff.</p> : <ErrorBox error={err} retry={load} />}</Page>
  if (!d) return <Page><Loading lines={8} /></Page>

  async function refresh() {
    try { const r = await api<{ new: number }>('/api/admin/refresh-warnings', { method: 'POST' }); setMsg(`Warnings refreshed: ${r.new} new.`); load() }
    catch (e) { setMsg(e instanceof Error ? e.message : 'Failed') }
  }
  const td = { padding: '.35rem .5rem', borderTop: '1px solid var(--line)', verticalAlign: 'top' } as const
  return (
    <Page title="Operations">
      <h1>Operations</h1>
      <p className="muted small">Signed in as {d.you.email} ({d.you.role.replace('_', ' ')}). Generated {fmtDateTime(d.generated)} IST. <button className="linkbtn" onClick={load}>Reload</button></p>
      {msg && <p className="alert-box ok" role="status">{msg}</p>}

      <section className="section"><h2>Data sources</h2>
        <div className="table-wrap"><table style={{ width: '100%', borderCollapse: 'collapse', marginTop: '.5rem' }}><thead><tr>{['Source', 'Status', 'Last worked', 'Last failed', 'Calls / errors', 'Last error'].map((h) => <th key={h} style={{ textAlign: 'left', ...td }}>{h}</th>)}</tr></thead>
          <tbody>{d.sources.map((s) => (
            <tr key={s.key}><td style={td}><b>{s.name}</b><br /><span className="small muted">{s.data}</span></td>
              <td style={td}><span className={`sev ${s.status === 'ok' ? 'low' : s.status === 'down' ? 'high' : s.status === 'degraded' ? 'moderate' : 'info'}`}>{STATUS_TEXT[s.status] ?? s.status}</span></td>
              <td style={td}>{s.last_ok ? fmtDateTime(s.last_ok) : '—'}</td><td style={td}>{s.last_error ? fmtDateTime(s.last_error) : '—'}</td>
              <td style={td}>{s.calls} / {s.errors_total}</td><td style={td} className="small">{s.error || '—'}</td></tr>))}</tbody></table></div>
      </section>

      <section className="section"><h2>Official warnings</h2>
        {d.warnings.stale && <p className="alert-box soft">The warning feed is stale: travellers see an out-of-date notice.</p>}
        <dl className="facts">
          <div><dt>In force</dt><dd>{d.warnings.active}</dd></div><div><dt>Cancelled (kept)</dt><dd>{d.warnings.cancelled}</dd></div>
          <div><dt>Without map area</dt><dd>{d.warnings.without_geometry}</dd></div><div><dt>Could not load</dt><dd>{d.warnings.failed_to_load}</dd></div>
          <div><dt>Last update</dt><dd>{d.warnings.updated ? fmtDateTime(new Date(d.warnings.updated * 1000).toISOString()) : 'never'}</dd></div>
        </dl>
        <p className="small">By severity as issued: {Object.entries(d.warnings.by_severity).map(([k, v]) => `${k} ${v}`).join(', ') || 'none'}.
          {' '}By issuer: {Object.entries(d.warnings.by_issuer).map(([k, v]) => `${k} ${v}`).join(', ') || 'none'}.</p>
        {d.you.can_refresh && <button className="btn small" onClick={refresh}>Refresh warnings now</button>}
      </section>

      <section className="section"><h2>Notifications, last 24 hours</h2>
        <p className="muted small">“Accepted” means the mail or push service took the message, not that anyone read it.</p>
        {d.notifications_24h.length ? <ul className="small">{d.notifications_24h.map((n) => <li key={n.purpose + n.status}>{n.purpose.replace(/_/g, ' ')}: {n.count} {n.status.replace('_', ' ')}</li>)}</ul> : <p className="muted">None.</p>}
        {d.recent_failures.length > 0 && <><h3>Recent failures</h3><ul className="small" style={{ overflowWrap: 'anywhere' }}>{d.recent_failures.map((f, i) => <li key={i}>{fmtDateTime(f.when)} · {f.channel} {f.purpose} to {f.target} · {f.attempts} tries · {f.detail}</li>)}</ul></>}
      </section>

      <section className="section"><h2>Trips and check-ins</h2>
        <dl className="facts">
          <div><dt>Trips under way</dt><dd>{d.trips.on_now}</dd></div><div><dt>Starting within 16 days</dt><dd>{d.trips.starting_16_days}</dd></div>
          <div><dt>Check-ins running</dt><dd>{d.checkins.running}</dd></div><div><dt>Due now</dt><dd>{d.checkins.due}</dd></div>
          <div><dt>Contacts told (missed)</dt><dd>{d.checkins.contacts_told}</dd></div><div><dt>Accounts</dt><dd>{d.users}</dd></div>
        </dl>
      </section>

      <section className="section"><h2>AI, photos and integrations</h2>
        <p className="small">AI planner: {d.ai.enabled ? `on (${d.ai.model}); ${d.ai.calls} calls, ${d.ai.errors} errors, ${d.ai.input_tokens.toLocaleString('en-IN')} input and ${d.ai.output_tokens.toLocaleString('en-IN')} output tokens since the server started` : 'off (no API key)'}.</p>
        <p className="small">Place photo licences shipped: {d.images.usable} usable of {d.images.licences_shipped}.</p>
        <ul className="small">{Object.entries(d.integrations).map(([k, v]) => <li key={k}>{k.replace(/_/g, ' ')}: {v === true ? 'set up' : v === false || v == null ? 'not set up' : String(v)}</li>)}</ul>
      </section>

      {d.can_moderate && <section className="section"><h2>Reports waiting for a moderator ({d.reports_pending})</h2>
        {reps.length === 0 ? <p className="muted">None waiting.</p> : <ul className="findings">{reps.map((r) => <ReportRow key={r.id} r={r} done={load} />)}</ul>}
      </section>}

      {d.audit.length > 0 && <section className="section"><h2>Audit log</h2>
        <ul className="small">{d.audit.map((a, i) => <li key={i}>{fmtDateTime(a.when)} · {a.actor} ({a.role}) · {a.action} · {a.detail}</li>)}</ul></section>}
    </Page>
  )
}

function ReportRow({ r, done }: { r: Rep; done: () => void }) {
  const [note, setNote] = useState('')
  const [err, setErr] = useState<string | null>(null)
  async function act(action: string) {
    try { await api(`/api/admin/reports/${r.id}`, { method: 'POST', json: { action, note } }); done() } catch (e) { setErr(e instanceof Error ? e.message : 'Failed') }
  }
  return (
    <li className="finding moderate">
      <b>{r.kind_label}</b> <span className="small muted">{r.place ?? `${r.lat.toFixed(3)}, ${r.lon.toFixed(3)}`} · {fmtDateTime(r.created)}</span>
      {r.flags.length > 0 && <span className="sev high"> Contains {r.flags.map((f) => f.replace('contains_', '')).join(' and ')}</span>}
      <p className="small">{r.text}</p>
      <input type="text" placeholder="Note (shown with verified reports)" value={note} onChange={(e) => setNote(e.target.value)} style={{ width: '100%' }} />
      {err && <p className="small" style={{ color: 'var(--red-ink)' }}>{err}</p>}
      <div className="actions"><button className="btn small" onClick={() => act('publish')}>Publish as community report</button>
        <button className="btn small" onClick={() => act('verify')}>Verified by Aagah</button><button className="linkbtn" onClick={() => act('reject')}>Reject</button></div>
    </li>
  )
}
