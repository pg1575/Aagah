// What family sees through a trip's view-only link.
import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { api, type Alert, type Plan } from '../lib/api'
import { fmtDateTime, fmtRange } from '../lib/format'
import { ErrorBox, Loading, Page } from '../components/Layout'
import { DaysView, Overview } from '../components/PlanView'
import { WarningsList } from '../components/blocks'

interface SharedTrip {
  title: string; start: string; end: string; plan: Plan; traveller: string; alerts_now: Alert[]; alerts_fresh?: { stale: boolean; updated: number }
  checkin: { status: string; due: string; note: string; closed: string | null } | null
}

export default function Shared() {
  const { token } = useParams()
  const [trip, setTrip] = useState<SharedTrip | null>(null)
  const [error, setError] = useState<unknown>(null)
  useEffect(() => { api<SharedTrip>(`/api/shared/${token}`).then(setTrip).catch(setError) }, [token])
  if (error) return <Page narrow><ErrorBox error={error} /></Page>
  if (!trip) return <Page><Loading lines={5} /></Page>
  const c = trip.checkin
  return (
    <Page title={trip.title}>
      <p className="where muted">{trip.traveller}’s trip, shared with you</p>
      <h1>{trip.title}</h1>
      <p style={{ fontWeight: 600, fontSize: '1.1rem' }}>{fmtRange(trip.start, trip.end)}</p>
      {c && (
        <p className={`alert-box ${c.status === 'alerted' ? '' : c.status === 'done' ? 'ok' : 'soft'}`} style={{ marginTop: '1rem' }}>
          {c.status === 'open' && <>Check-in expected by <b>{fmtDateTime(c.due)}</b>. {c.note}</>}
          {c.status === 'done' && <>Checked in safely {c.closed ? fmtDateTime(c.closed) : ''}.</>}
          {c.status === 'alerted' && <><b>Overdue:</b> {trip.traveller} has not checked in (was due {fmtDateTime(c.due)}). Try calling them. If you cannot reach them and are worried, call 112.</>}
          {c.status === 'cancelled' && <>No check-in running.</>}
        </p>
      )}
      <section className="section"><h2>Official warnings at the destination now</h2>
        <div style={{ marginTop: '.6rem' }}><WarningsList alerts={trip.alerts_now} stale={trip.alerts_fresh?.stale ? trip.alerts_fresh : null} empty="No official warning covers the destination right now." /></div></section>
      <section className="section"><h2>The plan</h2><div style={{ marginTop: '.6rem' }}><DaysView plan={trip.plan} /></div></section>
      <section className="section"><Overview plan={trip.plan} /></section>
    </Page>
  )
}
