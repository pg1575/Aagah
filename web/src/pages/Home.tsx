import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, type Place, type SearchHit, type Spot } from '../lib/api'
import { useApp } from '../lib/app'
import { MONTHS } from '../lib/format'
import { BottomNav, Footer, TopBar } from '../components/Layout'
import { MonsoonHero } from '../components/MonsoonHero'
import { SearchBox, hitTarget } from '../components/SearchBox'
import { PlaceGrid } from '../components/blocks'
import { IconBag, IconBell, IconCalendar, IconRain, IconRoute, IconShield } from '../components/icons'

export default function Home() {
  const { t } = useApp()
  const nav = useNavigate()
  const [focus, setFocus] = useState<Spot | null>(null)
  const [best, setBest] = useState<Place[] | null>(null)
  const month = new Date().getMonth()

  useEffect(() => { document.title = 'Aagah: travel India forewarned' }, [])
  useEffect(() => {
    api<{ places: Place[] }>(`/api/places?month=${month + 1}&limit=8`).then((r) => setBest(r.places)).catch(() => setBest([]))
  }, [month])

  async function onSelect(h: SearchHit) {
    try {
      const r = await api<{ spot: Spot }>(`/api/resolve?ref=${encodeURIComponent(h.ref)}`)
      setFocus(r.spot)
    } catch {
      nav(hitTarget(h))
    }
  }

  return (
    <>
      <TopBar overHero />
      <MonsoonHero focus={focus} onCloseFocus={() => setFocus(null)}>
        <h1>{t('hero_title')}</h1>
        <p className="lede">{t('hero_lede')}</p>
        <SearchBox label={t('search_label')} placeholder={t('search_placeholder')} onSelect={onSelect} />
        <div className="hero-cta">
          <Link to="/plan" className="btn amber">{t('hero_plan')}</Link>
          <Link to="/explore" className="btn on-hero">{t('nav_explore')}</Link>
        </div>
      </MonsoonHero>

      <main className="page">
        <section className="section" style={{ marginTop: '.5rem' }}>
          <div className="section-head">
            <h2>{t('best_this_month', { month: MONTHS[month] })}</h2>
            <Link to={`/explore?month=${month + 1}`}>{t('see_all')}</Link>
          </div>
          {best === null ? <div className="skeleton" style={{ height: 160 }} /> : <PlaceGrid places={best} showDistance={false} />}
          <p className="hint" style={{ marginTop: '.6rem' }}>Ranked by how well known a place is and how comfortable its weather usually is this month.</p>
        </section>

        <section className="section">
          <h2>{t('what_title')}</h2>
          <ul className="feature-list" style={{ marginTop: '.6rem' }}>
            <li><IconRain /><span>{t('feat_risk')}</span></li>
            <li><IconBell /><span>{t('feat_live')}</span></li>
            <li><IconCalendar /><span>{t('feat_plan')}</span></li>
            <li><IconRoute /><span>{t('feat_route')}</span></li>
            <li><IconShield /><span>{t('feat_safety')}</span></li>
            <li><IconBag /><span>{t('feat_kit')}</span></li>
          </ul>
          <div className="actions"><Link to="/plan" className="btn primary">{t('hero_plan')}</Link><Link to="/sos" className="btn">Emergency help</Link></div>
        </section>
      </main>
      <Footer />
      <BottomNav />
    </>
  )
}
