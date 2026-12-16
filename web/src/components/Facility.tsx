// One hospital, police station or other help point: what OpenStreetMap has, plus phone and hours from Google Maps
// on request (when the server has a key). Labels say where each fact comes from; nothing here is verified by Aagah.
import { useState } from 'react'
import { api, type FacilityLive, type HelpPoint } from '../lib/api'
import { HELP_LABEL } from '../lib/format'

const OPERATOR: Record<string, string> = { public: 'Government', government: 'Government', private: 'Private', ngo: 'Charity or NGO', religious: 'Trust or religious' }

export function Facility({ h, dark = false }: { h: HelpPoint; dark?: boolean }) {
  const [live, setLive] = useState<FacilityLive | null>(null)
  const [busy, setBusy] = useState(false)
  async function lookup() {
    setBusy(true)
    try { setLive(await api<FacilityLive>(`/api/facility/live?name=${encodeURIComponent(h.name)}&lat=${h.lat}&lon=${h.lon}`)) }
    catch { setLive({ available: false, maps_url: `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(h.name)}%20${h.lat},${h.lon}`, note: 'Could not check just now.' }) }
    finally { setBusy(false) }
  }
  const muted = dark ? undefined : 'muted'
  return (
    <li className="facility">
      <div className="grow">
        <span className="k">{h.name}</span><br />
        <span className={`small ${muted ?? ''}`}>{HELP_LABEL[h.kind] ?? h.kind}{h.operator && OPERATOR[h.operator] ? ` · ${OPERATOR[h.operator]}` : ''}
          {h.speciality ? ` · ${h.speciality.replace(/;/g, ', ')}` : ''}{` · ${h.distance_km} km`}</span>
        {h.address && <><br /><span className={`small ${muted ?? ''}`}>{h.address}</span></>}
        {h.hours && <><br /><span className="small">Hours on the map: {h.hours}</span></>}
        {live && (live.found ? (
          <div className="live small" role="status">
            {live.phone && <a className="btn small" href={`tel:${(live.phone_intl || live.phone).replace(/\s/g, '')}`}>Call {live.phone}</a>}
            {live.open_now != null && <span> {live.open_now ? 'Open now' : 'Closed now'}</span>}
            {live.status && live.status !== 'OPERATIONAL' && <b> Google lists it as {live.status.toLowerCase().replace(/_/g, ' ')}.</b>}
            {live.hours && <details><summary>Opening hours</summary><ul>{live.hours.map((x) => <li key={x}>{x}</li>)}</ul></details>}
            <span className={muted}> From Google Maps just now. Call to confirm emergency care before you go.</span>
          </div>
        ) : <p className={`small ${muted ?? ''}`} role="status">{live.note} <a href={live.maps_url} target="_blank" rel="noreferrer">Open in Google Maps</a></p>)}
      </div>
      <div className="facility-actions">
        <a className="small" href={`https://www.google.com/maps/dir/?api=1&destination=${h.lat},${h.lon}`} target="_blank" rel="noreferrer">Directions</a>
        {!live && <button className="linkbtn small" onClick={lookup} disabled={busy}>{busy ? 'Checking…' : 'Phone and hours'}</button>}
      </div>
    </li>
  )
}
