// Admin and moderation. Admins see everything; moderators see the overview and the report queue.
import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type DataSource, type SentMessage, type TravellerReport } from '../lib/api'
import { useApp } from '../lib/app'
import { ErrorBox, Loading, Page } from '../components/Layout'
import { fmtDateTime } from '../lib/format'

interface Overview {
  users: number; trips: number; upcoming_trips: number; family_links: number
  checkins: { running: number; overdue_now: number; all: number }
  messages_7d: Record<string, number>; warnings: { in_force: number; logged: number; checked: number | null }
  ai: { enabled: boolean; calls_24h: number }; reports: Record<string, number>; sources: DataSource[]; role: string
}
interface AuditRow { id: number; created: string; actor: string; action: string; target: string; detail: Record<string, unknown> }
interface UserRow { id: number; who: string; role: string | null; role_from_settings: boolean; created: string | null; trips: number }

type Tab = 'overview' | 'reports' | 'messages' | 'users' | 'audit'

export default function Admin() {
  const { t, user, loading } = useApp()
  const role = user?.role ?? null
  const [tab, setTab] = useState<Tab>('overview')
  if (loading) return <Page><Loading /></Page>
  if (!role) {
    return (
      <Page title={t('ad_title')} narrow>
        <h1>{t('ad_title')}</h1>
        <p style={{ marginTop: '.6rem' }}>{user ? 'Your account does not have admin or moderator access.' : <><Link to="/signin?next=/admin">Sign in</Link> with an admin or moderator account.</>}</p>
      </Page>
    )
  }
  const tabs: [Tab, string][] = [['overview', 'Overview'], ['reports', 'Traveller reports']]
  if (role === 'admin') tabs.push(['messages', 'Messages'], ['users', 'Users and roles'], ['audit', 'Audit log'])
  return (
    <Page title={t('ad_title')}>
      <h1>{t('ad_title')}</h1>
      <p className="muted small" style={{ margin: '.3rem 0 1rem' }}>Signed in as {role}. Personal details are shown masked. Every change here is recorded in the audit log.</p>
      <div className="seg" role="group" aria-label="Admin sections" style={{ marginBottom: '1rem', flexWrap: 'wrap' }}>
        {tabs.map(([k, label]) => <button key={k} aria-pressed={tab === k} onClick={() => setTab(k)}>{label}</button>)}
      </div>
      {tab === 'overview' && <OverviewTab />}
      {tab === 'reports' && <ReportsTab />}
      {tab === 'messages' && <MessagesTab />}
      {tab === 'users' && <UsersTab />}
      {tab === 'audit' && <AuditTab />}
    </Page>
  )
}

function Stat({ n, label }: { n: number | string; label: string }) {
  return <div className="stat"><b>{n}</b><span>{label}</span></div>
}

function OverviewTab() {
  const [o, setO] = useState<Overview | null>(null)
  const [err, setErr] = useState<unknown>(null)
  useEffect(() => { api<Overview>('/api/admin/overview').then(setO).catch(setErr) }, [])
  if (err) return <ErrorBox error={err} />
  if (!o) return <Loading lines={4} />
  const m = o.messages_7d
  return (
    <div style={{ display: 'grid', gap: '1.4rem' }}>
      <div className="stats">
        <Stat n={o.users} label="Accounts" />
        <Stat n={o.upcoming_trips} label={`Upcoming trips (of ${o.trips})`} />
        <Stat n={o.family_links} label="Trips with a family link" />
        <Stat n={o.checkins.running} label="Check-ins running" />
        <Stat n={o.checkins.overdue_now} label="Check-ins overdue (contacts told)" />
        <Stat n={o.warnings.in_force} label={`Warnings in force (${o.warnings.logged} logged)`} />
        <Stat n={o.reports.pending ?? 0} label="Reports waiting" />
        <Stat n={o.ai.enabled ? o.ai.calls_24h : 'off'} label="AI planner calls, 24 h" />
      </div>
      <section>
        <h2>Messages in the last 7 days</h2>
        <p className="small muted">Sent {m.sent ?? 0} · accepted by push service {m.accepted ?? 0} · failed {m.failed ?? 0} · not sent, no provider {m.not_sent ?? 0} · not sent, no device {m.no_device ?? 0}</p>
        {(m.not_sent ?? 0) > 0 && <p className="alert-box warn" style={{ marginTop: '.5rem' }}>Some messages were not sent because no email or SMS provider is set up on this server. Check-in alerts and SOS emails will not reach anyone until it is.</p>}
      </section>
      <section>
        <h2>Data sources</h2>
        <ul className="list" style={{ marginTop: '.5rem' }}>
          {o.sources.map((s) => (
            <li key={s.key}><div className="grow"><span className="k">{s.name}</span><br />
              <span className="small muted">{s.requests_ok} ok · {s.requests_failed} failed{s.last_error ? ` · last problem: ${s.last_error}` : ''}</span></div>
              <span className={`status-chip src-chip-${s.status}`}>{s.status.replace('_', ' ')}</span></li>
          ))}
        </ul>
        <p className="small" style={{ marginTop: '.4rem' }}><Link to="/status">Public status page</Link> · <Link to="/alerts?tab=history">Warning history</Link></p>
      </section>
    </div>
  )
}

function ReportsTab() {
  const [status, setStatus] = useState('pending')
  const [list, setList] = useState<TravellerReport[] | null>(null)
  const [err, setErr] = useState<unknown>(null)
  const [reason, setReason] = useState<Record<number, string>>({})
  const load = useCallback(() => { setList(null); api<{ reports: TravellerReport[] }>(`/api/admin/reports?status=${status}`).then((r) => setList(r.reports)).catch(setErr) }, [status])
  useEffect(load, [load])
  async function act(id: number, action: 'approve' | 'reject' | 'resolve') {
    setErr(null)
    try { await api(`/api/admin/reports/${id}`, { method: 'POST', json: { action, reason: reason[id] ?? '' } }); load() } catch (e) { setErr(e) }
  }
  return (
    <div>
      <label className="field" style={{ maxWidth: '16rem' }}><span>Show</span>
        <select value={status} onChange={(e) => setStatus(e.target.value)}>
          {['pending', 'approved', 'rejected', 'resolved', 'all'].map((s) => <option key={s} value={s}>{s}</option>)}
        </select></label>
      {err ? <ErrorBox error={err} /> : null}
      {list === null ? <Loading lines={3} /> : list.length === 0 ? <p className="muted" style={{ marginTop: '.8rem' }}>Nothing here.</p> : (
        <ul className="reports" style={{ marginTop: '.8rem' }}>
          {list.map((r) => (
            <li key={r.id} className="report">
              <b>{r.kind_label}</b> <span className="small muted">· {r.status}{r.expired ? ' · expired' : ''} · {fmtDateTime(r.created)}</span>
              {r.text && <p>{r.text}</p>}
              <p className="small muted">{r.place} · <a href={`https://www.openstreetmap.org/?mlat=${r.lat}&mlon=${r.lon}#map=13/${r.lat}/${r.lon}`} target="_blank" rel="noreferrer">map</a>{r.reason ? ` · reason: ${r.reason}` : ''}</p>
              <div className="actions" style={{ marginTop: '.4rem', alignItems: 'center' }}>
                {r.status !== 'approved' && <button className="btn small primary" onClick={() => act(r.id, 'approve')}>Approve</button>}
                {r.status !== 'rejected' && <>
                  <input type="text" placeholder="Reason (needed to reject)" maxLength={300} value={reason[r.id] ?? ''} aria-label="Reason"
                    onChange={(e) => setReason({ ...reason, [r.id]: e.target.value })} style={{ maxWidth: '16rem' }} />
                  <button className="btn small" onClick={() => act(r.id, 'reject')}>Reject</button></>}
                {r.status === 'approved' && <button className="btn small" onClick={() => act(r.id, 'resolve')}>Mark cleared</button>}
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

function MessagesTab() {
  const [items, setItems] = useState<SentMessage[] | null>(null)
  const [err, setErr] = useState<unknown>(null)
  useEffect(() => { api<{ items: SentMessage[] }>('/api/admin/notifications?limit=200').then((r) => setItems(r.items)).catch(setErr) }, [])
  if (err) return <ErrorBox error={err} />
  if (!items) return <Loading lines={4} />
  return (
    <div className="table-wrap"><table className="table">
      <thead><tr><th>When</th><th>Purpose</th><th>Channel</th><th>To</th><th>Result</th><th>Detail</th></tr></thead>
      <tbody>{items.map((n) => <tr key={n.id}><td>{fmtDateTime(n.created)}</td><td>{n.purpose}</td><td>{n.channel}</td><td>{n.to}</td><td className={`nl-${n.status}`}>{n.status.replace('_', ' ')}</td><td>{n.detail}</td></tr>)}</tbody>
    </table></div>
  )
}

function UsersTab() {
  const [q, setQ] = useState('')
  const [items, setItems] = useState<UserRow[] | null>(null)
  const [err, setErr] = useState<unknown>(null)
  const load = useCallback(() => { api<{ items: UserRow[] }>(`/api/admin/users?q=${encodeURIComponent(q)}`).then((r) => setItems(r.items)).catch(setErr) }, [q])
  useEffect(() => { const id = window.setTimeout(load, 250); return () => window.clearTimeout(id) }, [load])
  async function setRole(id: number, role: string) {
    setErr(null)
    try { await api(`/api/admin/users/${id}/role`, { method: 'POST', json: { role: role || null } }); load() } catch (e) { setErr(e) }
  }
  return (
    <div>
      <input type="search" placeholder="Search by email or phone" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search users" style={{ maxWidth: '22rem' }} />
      {err ? <ErrorBox error={err} /> : null}
      {!items ? <Loading lines={3} /> : (
        <div className="table-wrap" style={{ marginTop: '.8rem' }}><table className="table">
          <thead><tr><th>Account</th><th>Since</th><th>Trips</th><th>Role</th></tr></thead>
          <tbody>{items.map((u) => (
            <tr key={u.id}><td>{u.who}</td><td>{u.created ? fmtDateTime(u.created) : ''}</td><td>{u.trips}</td>
              <td>{u.role_from_settings ? 'admin (set on the server)' : (
                <select value={u.role ?? ''} onChange={(e) => setRole(u.id, e.target.value)} aria-label={`Role for ${u.who}`}>
                  <option value="">none</option><option value="moderator">moderator</option><option value="admin">admin</option>
                </select>)}</td></tr>
          ))}</tbody>
        </table></div>
      )}
    </div>
  )
}

function AuditTab() {
  const [items, setItems] = useState<AuditRow[] | null>(null)
  const [err, setErr] = useState<unknown>(null)
  useEffect(() => { api<{ items: AuditRow[] }>('/api/admin/audit?limit=200').then((r) => setItems(r.items)).catch(setErr) }, [])
  if (err) return <ErrorBox error={err} />
  if (!items) return <Loading lines={4} />
  if (!items.length) return <p className="muted">No changes recorded yet.</p>
  return (
    <div className="table-wrap"><table className="table">
      <thead><tr><th>When</th><th>Who</th><th>What</th><th>On</th><th>Details</th></tr></thead>
      <tbody>{items.map((a) => <tr key={a.id}><td>{fmtDateTime(a.created)}</td><td>{a.actor}</td><td>{a.action.replace('_', ' ')}</td><td>{a.target}</td>
        <td className="small">{Object.entries(a.detail).filter(([, v]) => v !== '' && v != null).map(([k, v]) => `${k}: ${String(v)}`).join(' · ')}</td></tr>)}</tbody>
    </table></div>
  )
}
