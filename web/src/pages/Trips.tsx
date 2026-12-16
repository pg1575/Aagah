import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type TripSummary } from '../lib/api'
import { useApp } from '../lib/app'
import { fmtRange } from '../lib/format'
import { ErrorBox, Loading, Page } from '../components/Layout'
import { LevelPill } from '../components/blocks'

export default function Trips() {
  const { t, user, loading } = useApp()
  const [trips, setTrips] = useState<TripSummary[] | null>(null)
  const [error, setError] = useState<unknown>(null)

  useEffect(() => {
    if (!user) return
    api<{ trips: TripSummary[] }>('/api/trips').then((r) => setTrips(r.trips)).catch(setError)
  }, [user])

  if (loading) return <Page><Loading /></Page>
  if (!user) {
    return (
      <Page title={t('nav_trips')} narrow>
        <h1>{t('nav_trips')}</h1>
        <p className="muted" style={{ margin: '.5rem 0 1rem' }}>Sign in to keep your trips, get warnings for them, check in with family and save them for offline use.</p>
        <div className="actions"><Link className="btn primary" to="/signin?next=/trips">{t('nav_signin')}</Link><Link className="btn" to="/plan">{t('nav_plan')}</Link></div>
      </Page>
    )
  }
  const today = new Date().toISOString().slice(0, 10)
  const upcoming = (trips ?? []).filter((x) => x.end >= today)
  const past = (trips ?? []).filter((x) => x.end < today).reverse()
  return (
    <Page title={t('nav_trips')}>
      <div className="section-head"><h1>{t('nav_trips')}</h1><Link className="btn primary" to="/plan">{t('nav_plan')}</Link></div>
      {error ? <ErrorBox error={error} /> : trips === null ? <Loading /> : trips.length === 0 ? (
        <p className="empty">No trips yet. Plan one and save it here.</p>
      ) : (
        <>
          {upcoming.length > 0 && <TripList title="Coming up" trips={upcoming} />}
          {past.length > 0 && <TripList title="Past trips" trips={past} />}
        </>
      )}
    </Page>
  )
}

function TripList({ title, trips }: { title: string; trips: TripSummary[] }) {
  return (
    <section className="section">
      <h2>{title}</h2>
      <ul className="list" style={{ marginTop: '.6rem' }}>
        {trips.map((x) => (
          <li key={x.id}>
            <div className="grow">
              <Link to={`/trips/${x.id}`} className="k" style={{ fontSize: '1.1rem' }}>{x.title}</Link>
              <p className="small muted">{fmtRange(x.start, x.end)} · {x.destination.state}{x.shared ? ' · shared with family' : ''}</p>
            </div>
            <LevelPill level={x.level} />
          </li>
        ))}
      </ul>
    </section>
  )
}
