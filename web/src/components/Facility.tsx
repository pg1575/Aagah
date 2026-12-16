// One hospital, police station or other help point: what OpenStreetMap has, plus phone and hours from Google Maps
// on request (when the server has a key). Labels say where each fact comes from; nothing here is verified by Aagah.
import { useState } from 'react'
import { api, type FacilityLive, type HelpPoint } from '../lib/api'
import { helpLabel } from '../lib/format'
import { useApp } from '../lib/app'
import type { Key } from '../lib/strings'

const OPERATOR: Record<string, Key> = { public: 'op_gov', government: 'op_gov', private: 'op_private', ngo: 'op_ngo', religious: 'op_religious' }

export function Facility({ h, dark = false }: { h: HelpPoint; dark?: boolean }) {
  const { t } = useApp()
  const [live, setLive] = useState<FacilityLive | null>(null)
  const [busy, setBusy] = useState(false)
  async function lookup() {
    setBusy(true)
    try { setLive(await api<FacilityLive>(`/api/facility/live?name=${encodeURIComponent(h.name)}&lat=${h.lat}&lon=${h.lon}`)) }
    catch { setLive({ available: false, maps_url: `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(h.name)}%20${h.lat},${h.lon}`, note: t('fac_could_not') }) }
    finally { setBusy(false) }
  }
  const muted = dark ? undefined : 'muted'
  return (
    <li className="facility">
      <div className="grow">
        <span className="k">{h.name}</span><br />
        <span className={`small ${muted ?? ''}`}>{helpLabel(t, h.kind)}{h.operator && OPERATOR[h.operator] ? ` · ${t(OPERATOR[h.operator])}` : ''}
          {h.speciality ? ` · ${h.speciality.replace(/;/g, ', ')}` : ''}{` · ${t('km_n', { n: h.distance_km })}`}</span>
        {h.address && <><br /><span className={`small ${muted ?? ''}`}>{h.address}</span></>}
        {h.hours && <><br /><span className="small">{t('fac_hours_map', { h: h.hours })}</span></>}
        {live && (live.found ? (
          <div className="live small" role="status">
            {live.phone && <a className="btn small" href={`tel:${(live.phone_intl || live.phone).replace(/\s/g, '')}`}>{t('fac_call', { phone: live.phone })}</a>}
            {live.open_now != null && <span> {live.open_now ? t('fac_open') : t('fac_closed')}</span>}
            {live.status && live.status !== 'OPERATIONAL' && <b> {t('fac_google_status', { s: live.status.toLowerCase().replace(/_/g, ' ') })}</b>}
            {live.hours && <details><summary>{t('fac_opening')}</summary><ul>{live.hours.map((x) => <li key={x}>{x}</li>)}</ul></details>}
            <span className={muted}> {t('fac_from_google')}</span>
          </div>
        ) : <p className={`small ${muted ?? ''}`} role="status">{live.note} <a href={live.maps_url} target="_blank" rel="noreferrer">{t('fac_open_gmaps')}</a></p>)}
      </div>
      <div className="facility-actions">
        <a className="small" href={`https://www.google.com/maps/dir/?api=1&destination=${h.lat},${h.lon}`} target="_blank" rel="noreferrer">{t('directions')}</a>
        {!live && <button className="linkbtn small" onClick={lookup} disabled={busy}>{busy ? t('fac_checking') : t('fac_phone_hours')}</button>}
      </div>
    </li>
  )
}
