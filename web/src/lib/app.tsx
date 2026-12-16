// App-wide state: signed-in user, language (English or Hindi), light or dark theme, and battery-light mode.
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { api, type User } from './api'
import { STRINGS, type Lang, type Key } from './strings'

interface AppState {
  user: User | null
  loading: boolean
  google: boolean
  dev: boolean
  refreshUser: () => Promise<void>
  signOut: () => Promise<void>
  lang: Lang
  setLang: (l: Lang) => void
  lite: boolean
  setLite: (v: boolean) => void
  /** what the person chose: follow the phone, or always light or dark */
  themePref: ThemePref
  setThemePref: (p: ThemePref) => void
  /** the theme in use right now */
  theme: Theme
  toggleTheme: () => void
  t: (k: Key, vars?: Record<string, string | number>) => string
}

export type Theme = 'light' | 'dark'
export type ThemePref = 'system' | Theme

/** Browser bar colour for each theme; index.html sets the same values before the app loads. */
const BAR_COLOUR: Record<Theme, string> = { light: '#f4f8f6', dark: '#06131a' }

const Ctx = createContext<AppState | null>(null)

function readPref<T>(key: string, fallback: T): T {
  try {
    const v = localStorage.getItem(key)
    return v === null ? fallback : (JSON.parse(v) as T)
  } catch {
    return fallback
  }
}

function writePref(key: string, value: unknown) {
  try { localStorage.setItem(key, JSON.stringify(value)) } catch { /* private mode: keep in memory */ }
}

function systemTheme(): Theme {
  try { return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light' } catch { return 'light' }
}

function prefersLite(): boolean {
  const nav = navigator as Navigator & { connection?: { saveData?: boolean } }
  return Boolean(nav.connection?.saveData)
}

export function AppProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)
  const [google, setGoogle] = useState(false)
  const [dev, setDev] = useState(false)
  const [lang, setLangState] = useState<Lang>(() => readPref<Lang>('aagah.lang', 'en'))
  const [lite, setLiteState] = useState<boolean>(() => readPref<boolean>('aagah.lite', prefersLite()))
  const [themePref, setThemePrefState] = useState<ThemePref>(() => {
    const v = readPref<string>('aagah.theme', 'system')
    return v === 'light' || v === 'dark' ? v : 'system'
  })
  const [system, setSystem] = useState<Theme>(systemTheme)
  const theme: Theme = themePref === 'system' ? system : themePref

  const refreshUser = useCallback(async () => {
    try {
      const r = await api<{ user: User | null; google: boolean; dev: boolean }>('/api/me')
      setUser(r.user)
      setGoogle(r.google)
      setDev(r.dev)
      if (r.user?.language === 'hi' || r.user?.language === 'en') setLangState(r.user.language as Lang)
    } catch {
      setUser(null)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { refreshUser() }, [refreshUser])
  useEffect(() => {
    document.documentElement.lang = lang === 'hi' ? 'hi-IN' : 'en-IN'
    document.documentElement.dataset.lite = lite ? '1' : '0'
  }, [lang, lite])

  // follow the phone's light or dark setting while the person has not picked one
  useEffect(() => {
    let mq: MediaQueryList
    try { mq = window.matchMedia('(prefers-color-scheme: dark)') } catch { return }
    const on = () => setSystem(mq.matches ? 'dark' : 'light')
    mq.addEventListener?.('change', on)
    return () => mq.removeEventListener?.('change', on)
  }, [])
  useEffect(() => {
    document.documentElement.dataset.theme = theme
    document.querySelectorAll('meta[name="theme-color"]').forEach((m) => m.setAttribute('content', BAR_COLOUR[theme]))
  }, [theme])

  const setLang = useCallback((l: Lang) => {
    setLangState(l)
    writePref('aagah.lang', l)
    if (user) api('/api/me', { method: 'PATCH', json: { language: l } }).catch(() => undefined)
  }, [user])

  const setLite = useCallback((v: boolean) => { setLiteState(v); writePref('aagah.lite', v) }, [])
  const setThemePref = useCallback((p: ThemePref) => { setThemePrefState(p); writePref('aagah.theme', p) }, [])
  const toggleTheme = useCallback(() => setThemePref(theme === 'dark' ? 'light' : 'dark'), [theme, setThemePref])

  const signOut = useCallback(async () => {
    await api('/api/auth/logout', { method: 'POST' }).catch(() => undefined)
    setUser(null)
  }, [])

  const t = useCallback((k: Key, vars?: Record<string, string | number>) => {
    let s: string = STRINGS[lang][k] ?? STRINGS.en[k] ?? k
    if (vars) for (const [a, b] of Object.entries(vars)) s = s.replaceAll(`{${a}}`, String(b))
    return s
  }, [lang])

  const value = useMemo(() => ({ user, loading, google, dev, refreshUser, signOut, lang, setLang, lite, setLite,
    themePref, setThemePref, theme, toggleTheme, t }),
  [user, loading, google, dev, refreshUser, signOut, lang, setLang, lite, setLite, themePref, setThemePref, theme, toggleTheme, t])
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}

export function useApp(): AppState {
  const v = useContext(Ctx)
  if (!v) throw new Error('useApp outside AppProvider')
  return v
}

export function useT() {
  return useApp().t
}
