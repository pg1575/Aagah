import { useEffect, useState, type ReactNode } from 'react'
import { Link, NavLink, useLocation } from 'react-router-dom'
import { useApp } from '../lib/app'
import { IconBag, IconCompass, IconHome, IconMoon, IconRoute, IconSos, IconSun } from './icons'

function useOnline() {
  const [on, setOn] = useState(navigator.onLine)
  useEffect(() => {
    const a = () => setOn(true), b = () => setOn(false)
    window.addEventListener('online', a)
    window.addEventListener('offline', b)
    return () => { window.removeEventListener('online', a); window.removeEventListener('offline', b) }
  }, [])
  return on
}

/** Light/dark switch: checked means dark. The knob carries the current sky, the track shows the other one. */
export function ThemeSwitch() {
  const { t, theme, toggleTheme } = useApp()
  const dark = theme === 'dark'
  return (
    <button type="button" role="switch" aria-checked={dark} className="theme-switch" onClick={toggleTheme}
      aria-label={t('theme_dark_on')} title={dark ? t('theme_to_light') : t('theme_to_dark')}>
      <span className="ghost sun" aria-hidden="true"><IconSun size={14} /></span>
      <span className="ghost moon" aria-hidden="true"><IconMoon size={14} /></span>
      <span className="knob" aria-hidden="true">{dark ? <IconMoon size={15} /> : <IconSun size={15} />}</span>
    </button>
  )
}

export function TopBar({ overHero = false }: { overHero?: boolean }) {
  const { t, user, lang, setLang } = useApp()
  return (
    <header className={`topbar${overHero ? ' over-hero' : ''}`}>
      <Link to="/" className="wordmark" aria-label={t('nav_home_aria')}><b>Aagah</b><span lang="hi">आगाह</span></Link>
      <nav className="topnav" aria-label={t('nav_main')}>
        <NavLink to="/explore">{t('nav_explore')}</NavLink>
        <NavLink to="/plan">{t('nav_plan')}</NavLink>
        <NavLink to="/trips">{t('nav_trips')}</NavLink>
        <NavLink to="/alerts">{t('nav_alerts')}</NavLink>
        <NavLink to={user ? '/account' : '/signin'}>{user ? t('nav_account') : t('nav_signin')}</NavLink>
      </nav>
      <div className="spacer" />
      <ThemeSwitch />
      <button className="lang-toggle" onClick={() => setLang(lang === 'en' ? 'hi' : 'en')} aria-label={t('change_language')}>
        {lang === 'en' ? 'हिंदी' : 'English'}
      </button>
      <Link to="/sos" className="sos-pill" aria-label={t('sos_aria')}>SOS</Link>
    </header>
  )
}

export function BottomNav() {
  const { t } = useApp()
  return (
    <nav className="bottomnav" aria-label={t('nav_main')}>
      <NavLink to="/" end><IconHome />{t('nav_home')}</NavLink>
      <NavLink to="/explore"><IconCompass />{t('nav_explore')}</NavLink>
      <NavLink to="/plan"><IconRoute />{t('nav_plan')}</NavLink>
      <NavLink to="/trips"><IconBag />{t('nav_trips')}</NavLink>
      <NavLink to="/sos" className="sos"><IconSos />{t('nav_sos')}</NavLink>
    </nav>
  )
}

export function Footer() {
  const { t } = useApp()
  return (
    <footer className="foot">
      <p>{t('sources')}</p>
      <p style={{ marginTop: '.5rem' }}>{t('climate_note')} <Link to="/about">{t('how_works')}</Link></p>
    </footer>
  )
}

export function Page({ children, narrow = false, title }: { children: ReactNode; narrow?: boolean; title?: string }) {
  const online = useOnline()
  const { t } = useApp()
  const loc = useLocation()
  useEffect(() => { if (title) document.title = `${title} · Aagah` }, [title])
  useEffect(() => { window.scrollTo(0, 0) }, [loc.pathname])
  return (
    <>
      <TopBar />
      {!online && <div className="offline-bar" role="status">{t('offline')}</div>}
      <main className={`page${narrow ? ' narrow' : ''}`}>{children}</main>
      <Footer />
      <BottomNav />
    </>
  )
}

export function Loading({ lines = 3 }: { lines?: number }) {
  const { t } = useApp()
  return (
    <div aria-busy="true" aria-label={t('loading')}>
      {Array.from({ length: lines }, (_, i) => (
        <div key={i} className="skeleton" style={{ height: i === 0 ? 40 : 18, width: i === 0 ? '60%' : `${90 - i * 10}%`, marginTop: 12 }} />
      ))}
    </div>
  )
}

export function ErrorBox({ error, retry }: { error: unknown; retry?: () => void }) {
  const { t } = useApp()
  const msg = error instanceof Error ? error.message : String(error)
  return (
    <div className="alert-box" role="alert">
      <p>{msg}</p>
      {retry && <button className="linkbtn" onClick={retry}>{t('retry')}</button>}
    </div>
  )
}

// Put a React element where {name} sits in a translated sentence.
export function fill(s: string, name: string, node: ReactNode) {
  const [a, b = ''] = s.split(`{${name}}`)
  return <>{a}{node}{b}</>
}
