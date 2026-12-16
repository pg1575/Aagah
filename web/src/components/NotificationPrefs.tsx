// Notification settings: trip warnings, check-in reminders, quiet hours (IST). Urgent things always come through.
import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { useApp } from '../lib/app'

type Prefs = { trip_warnings: boolean; checkin_reminders: boolean; quiet: boolean; quiet_start: number; quiet_end: number }
const hourLabel = (h: number) => new Date(2000, 0, 1, h).toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit' })

export function NotificationPrefs() {
  const { t } = useApp()
  const [p, setP] = useState<Prefs | null>(null)
  const [saved, setSaved] = useState(false)
  useEffect(() => { api<Prefs>('/api/me/prefs').then(setP).catch(() => setP(null)) }, [])
  const [failed, setFailed] = useState(false)
  async function change(patch: Partial<Prefs>) {
    const before = p
    setSaved(false); setFailed(false)
    setP((x) => (x ? { ...x, ...patch } : x))                // show the change at once, even on a slow connection
    try { setP(await api<Prefs>('/api/me/prefs', { method: 'PATCH', json: patch })); setSaved(true) }
    catch { setP(before); setFailed(true) }                  // put it back and say so
  }
  if (!p) return null
  return (
    <div className="panel" style={{ display: 'grid', gap: '.7rem' }}>
      <label className="check"><input type="checkbox" checked={p.trip_warnings} onChange={(e) => change({ trip_warnings: e.target.checked })} /> {t('prefs_warnings')}</label>
      <label className="check"><input type="checkbox" checked={p.checkin_reminders} onChange={(e) => change({ checkin_reminders: e.target.checked })} /> {t('prefs_reminders')}</label>
      <label className="check"><input type="checkbox" checked={p.quiet} onChange={(e) => change({ quiet: e.target.checked })} /> {t('prefs_quiet')}</label>
      {p.quiet && (
        <div style={{ display: 'flex', gap: '.6rem', flexWrap: 'wrap', alignItems: 'end' }}>
          <label className="field"><span>{t('prefs_from')}</span>
            <select value={p.quiet_start} onChange={(e) => change({ quiet_start: Number(e.target.value) })}>{Array.from({ length: 24 }, (_, h) => <option key={h} value={h}>{hourLabel(h)}</option>)}</select></label>
          <label className="field"><span>{t('prefs_to')}</span>
            <select value={p.quiet_end} onChange={(e) => change({ quiet_end: Number(e.target.value) })}>{Array.from({ length: 24 }, (_, h) => <option key={h} value={h}>{hourLabel(h)}</option>)}</select></label>
        </div>
      )}
      <p className="small muted">{t('prefs_always')}</p>
      {saved && <p className="small" role="status">{t('prefs_saved')}</p>}
      {failed && <p className="small" role="status" style={{ color: 'var(--red-ink)' }}>{t('prefs_failed')}</p>}
    </div>
  )
}
