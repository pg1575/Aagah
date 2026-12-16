// The 3D weather year of India, with the year rail, measure switch, hover details and a destination card.
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { api, type Spot } from '../lib/api'
import { useApp, type Theme } from '../lib/app'
import { MONTHS, weekIndex, weekLabel, metres } from '../lib/format'
import { loadSceneData, type Metric, type SceneData } from '../three/data'
import type { MonsoonScene } from '../three/MonsoonScene'
import { IconPause, IconPlay } from './icons'

const METRICS: Metric[] = ['rainy', 'heavy', 'hot', 'cold']
const THRESH: Record<Metric, number> = { rainy: 50, heavy: 25, hot: 25, cold: 25 }
// three steps of each column ramp, for the legend and the flat map; night glows brighter, day goes deeper
const LEGEND: Record<Theme, Record<Metric, string[]>> = {
  dark: {
    rainy: ['#17466b', '#2f8be0', '#d4ebff'], heavy: ['#1d3f5e', '#3a86d8', '#e0f0ff'],
    hot: ['#583318', '#cf6f1f', '#ffd8a3'], cold: ['#264a64', '#68a6c9', '#f0faff'],
  },
  light: {
    rainy: ['#a8cbeb', '#2a72c4', '#0b2e5e'], heavy: ['#b0cfee', '#3270bd', '#0e2c57'],
    hot: ['#f3c597', '#cf6520', '#632705'], cold: ['#bcdcec', '#4791bd', '#123c59'],
  },
}
const FLAT_BG: Record<Theme, { bg: string; zero: string }> = { dark: { bg: '#06131a', zero: '#16262e' }, light: { bg: '#dde8ea', zero: '#c9d5d8' } }

let namesCache: Promise<{ names: string[]; cell: number[] }> | null = null
function loadNames() {
  namesCache ??= fetch('/data/india-cells.json').then((r) => r.json())
  return namesCache
}

function webglOK(): boolean {
  try {
    const c = document.createElement('canvas')
    return Boolean(c.getContext('webgl2') || c.getContext('webgl'))
  } catch { return false }
}

function drawFlat(canvas: HTMLCanvasElement, d: SceneData, metric: Metric, week: number, focus: number | null, theme: Theme) {
  const ctx = canvas.getContext('2d')
  if (!ctx) return
  canvas.width = 135; canvas.height = 129
  ctx.fillStyle = FLAT_BG[theme].bg; ctx.fillRect(0, 0, 135, 129)
  const ramp = LEGEND[theme][metric]
  const w = Math.floor(week) % 52
  for (let c = 0; c < d.n; c++) {
    const v = d.shown[metric][c * 52 + w]
    ctx.fillStyle = v < 5 ? FLAT_BG[theme].zero : v < 35 ? ramp[0] : v < 65 ? ramp[1] : ramp[2]
    ctx.fillRect(d.j[c], 128 - d.i[c], 1, 1)
  }
  if (focus != null) { ctx.fillStyle = '#e8a317'; ctx.fillRect(d.j[focus] - 1, 127 - d.i[focus], 3, 3) }
}

export interface HeroProps {
  children?: ReactNode
  focus?: Spot | null
  onCloseFocus?: () => void
  tripWeeks?: number[]
}

export function MonsoonHero({ children, focus = null, onCloseFocus, tripWeeks }: HeroProps) {
  const { t, lite, theme } = useApp()
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const flatRef = useRef<HTMLCanvasElement>(null)
  const sceneRef = useRef<MonsoonScene | null>(null)
  const [data, setData] = useState<SceneData | null>(null)
  const [names, setNames] = useState<{ names: string[]; cell: number[] } | null>(null)
  const [metric, setMetric] = useState<Metric>('rainy')
  const [week, setWeek] = useState(() => weekIndex(new Date()))
  const [playing, setPlaying] = useState(false)
  const [tip, setTip] = useState<{ cell: number; x: number; y: number } | null>(null)
  const [picked, setPicked] = useState<Spot | null>(null)
  const [failed, setFailed] = useState(false)
  const reduced = useMemo(() => window.matchMedia('(prefers-reduced-motion: reduce)').matches, [])
  // A person can pick the flat map themselves (remembered on this device), e.g. if the 3D map misbehaves on their computer.
  const [flatPref, setFlatPref] = useState(() => { try { return localStorage.getItem('aagah.map2d') === '1' } catch { return false } })
  const chooseFlat = (v: boolean) => { setFlatPref(v); try { localStorage.setItem('aagah.map2d', v ? '1' : '0') } catch { /* private mode */ } }
  const use3d = !lite && !failed && !flatPref && webglOK()

  useEffect(() => {
    loadSceneData().then(setData).catch(() => setFailed(true))
    loadNames().then(setNames).catch(() => undefined)
  }, [])

  // create the 3D scene (three.js loads in its own chunk, after the page has painted)
  const [sceneReady, setSceneReady] = useState(0)
  // bumped when the browser drops the 3D context: a new canvas element and a new scene, up to a few times
  const [rebuild, setRebuild] = useState(0)
  useEffect(() => {
    if (!data || !use3d || !canvasRef.current) return
    let scene: MonsoonScene | null = null
    let gone = false
    let auto = 0
    const onResize = () => scene?.resize()
    import('../three/MonsoonScene').then(({ MonsoonScene }) => {
      if (gone || !canvasRef.current) return
      try {
        scene = new MonsoonScene(canvasRef.current, data, {
          reducedMotion: reduced,
          theme,
          onHover: (cell, x, y) => setTip(cell == null ? null : { cell, x, y }),
          onWeek: (w) => setWeek(Math.floor(w)),
          onPick: (cell) => pickCell(cell),
          onLost: () => setRebuild((n) => n + 1),
          lowPower: rebuild > 0,
        })
      } catch {
        setFailed(true)
        return
      }
      sceneRef.current = scene
      scene.setWeek(week)
      scene.setMetric(metric)
      window.addEventListener('resize', onResize)
      if (!reduced) auto = window.setTimeout(() => { setPlaying(true) }, 1800)
      setSceneReady((n) => n + 1)
    }).catch(() => setFailed(true))
    return () => { gone = true; window.clearTimeout(auto); window.removeEventListener('resize', onResize); scene?.dispose(); sceneRef.current = null }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data, use3d, rebuild])
  useEffect(() => { if (rebuild > 3) setFailed(true) }, [rebuild])   // keeps failing: show the flat map

  useEffect(() => { sceneRef.current?.setMetric(metric) }, [metric])
  useEffect(() => { sceneRef.current?.setTheme(theme) }, [theme])
  useEffect(() => { sceneRef.current?.setPlaying(playing) }, [playing])
  useEffect(() => { if (!playing) sceneRef.current?.setWeek(week) }, [week, playing])
  useEffect(() => { sceneRef.current?.setTripWeeks(tripWeeks ?? null) }, [tripWeeks])

  // fly to a chosen destination
  const target = focus ?? picked
  useEffect(() => {
    const s = sceneRef.current
    if (!s) return
    s.focus(target ? target.cell : null, 58)
    if (target && data) {
      setPlaying(false)
      const w = tripWeeks?.[0] ?? weekIndex(new Date())
      setWeek(w)
      s.setWeek(w)
      const score = (m: Metric) => data[m][target.cell * 52 + w] * (m === 'heavy' ? 2 : 1)
      const best = METRICS.reduce((a, b) => (score(b) > score(a) ? b : a), 'rainy' as Metric)
      if (score(best) >= 25) setMetric(best)
    }
  }, [target, tripWeeks, data, sceneReady])

  // flat fallback (battery-light mode or no WebGL)
  useEffect(() => {
    if (!use3d && data && flatRef.current) drawFlat(flatRef.current, data, metric, week, target?.cell ?? null, theme)
  }, [use3d, data, metric, week, target, theme])
  useEffect(() => {
    if (use3d || !playing) return
    const id = window.setInterval(() => setWeek((w) => (w + 1) % 52), 450)
    return () => window.clearInterval(id)
  }, [use3d, playing])

  const pickCell = useCallback(async (cell: number) => {
    const d = await loadSceneData()
    const lat = 6.5 + d.i[cell] * 0.25, lon = 66.5 + d.j[cell] * 0.25
    try {
      const r = await api<{ spot: Spot }>(`/api/help-near?lat=${lat}&lon=${lon}&limit=1`)
      setPicked({ ...r.spot, cell })
    } catch { /* offline */ }
  }, [])

  const caption = useMemo(() => {
    if (!data) return ''
    let n = 0
    for (let c = 0; c < data.n; c++) if (data[metric][c * 52 + week] >= THRESH[metric]) n++
    const pct = Math.round((100 * n) / data.n)
    return t(pct < 1 ? `caption_${metric}_none` as const : `caption_${metric}` as const, { pct, week: weekLabel(week) })
  }, [data, metric, week, t])

  const tipInfo = tip && data ? {
    name: names ? names.names[names.cell[tip.cell]] : '',
    rainy: data.rainy[tip.cell * 52 + week], heavy: data.heavy[tip.cell * 52 + week],
    hot: data.hot[tip.cell * 52 + week], cold: data.cold[tip.cell * 52 + week], elev: data.elev[tip.cell],
  } : null

  const card = target && data ? {
    rainy: data.rainy[target.cell * 52 + week], heavy: data.heavy[target.cell * 52 + week],
    hot: data.hot[target.cell * 52 + week], cold: data.cold[target.cell * 52 + week],
  } : null
  const href = target ? (target.place_id ? `/p/${target.place_id}` : `/d/${target.pin}`) : '#'

  return (
    <section className="hero" aria-label="India's weather through the year">
      {children && <div className="hero-copy">{children}</div>}
      <div className="hero-stage">
      {use3d ? <canvas key={rebuild} ref={canvasRef} className="scene" aria-label="3D map of India: one column per 25 km square, height shows the chosen weather measure for the selected week" />
        : <canvas ref={flatRef} className="flat" aria-label="Map of India coloured by the chosen weather measure" />}
      {use3d && <p className="scene-note">{t('scene_hint')}</p>}
      {!lite && !failed && webglOK() && (
        <button type="button" className="map-mode" onClick={() => chooseFlat(!flatPref)} aria-pressed={flatPref}>
          {flatPref ? 'Show 3D map' : 'Show flat map'}
        </button>
      )}
      {use3d && location.search.includes('debug3d') && <Diag3D />}

      {/* The tooltip stays mounted and only hides: adding and removing an element over a WebGL canvas makes
          Chrome on macOS switch how it composites the canvas, which can flash it white. */}
      <div className={`tip${tip && tipInfo ? '' : ' tip-off'}`} style={{ left: tip?.x ?? 0, top: tip?.y ?? 0 }} aria-hidden={!(tip && tipInfo)}>
      {tip && tipInfo && (
        <>
          <b>{tipInfo.name}</b>
          <span className="muted">Week of {weekLabel(week)}{tipInfo.elev ? `, about ${metres(tipInfo.elev)}` : ''}</span>
          <dl>
            <dt>Days with rain</dt><dd>{tipInfo.rainy}%</dd>
            <dt>Years with heavy rain</dt><dd>{tipInfo.heavy}%</dd>
            <dt>Years with a 40 °C day</dt><dd>{tipInfo.hot}%</dd>
            <dt>Years with a 5 °C night</dt><dd>{tipInfo.cold}%</dd>
          </dl>
        </>
      )}
      </div>

      {target && card && (
        <div className="dest-card" role="dialog" aria-label={target.name}>
          <button className="close" aria-label="Close" onClick={() => { setPicked(null); onCloseFocus?.() }}>×</button>
          <p className="muted small">{target.district}, {target.state}{target.elevation ? `, about ${metres(target.elevation)}` : ''}</p>
          <h3>{target.name}</h3>
          <p className="small" style={{ marginTop: '.4rem' }}>
            Week of {weekLabel(week)}: rain on {card.rainy}% of days; heavy rain in {card.heavy}% of years;
            a 40 °C day in {card.hot}%; a night at 5 °C or colder in {card.cold}%.
          </p>
          <div className="actions" style={{ marginTop: '.8rem' }}>
            <Link className="btn primary small" to={href}>{t('open_destination', { name: target.name })}</Link>
            <Link className="btn small" to={`/plan?to=${encodeURIComponent(target.place_id || target.pin)}`}>{t('plan_here')}</Link>
          </div>
        </div>
      )}
      </div>

      <div className="rail">
        <div className="rail-inner">
          <div className="rail-top">
            <div>
              <div className="readout" aria-live="polite"><small>{t('week_of')}</small>{weekLabel(week)}</div>
            </div>
            <div className="metric-seg" role="group" aria-label="Measure">
              {METRICS.map((m) => (
                <button key={m} aria-pressed={metric === m} onClick={() => setMetric(m)}>{t(`metric_${m}` as const)}</button>
              ))}
            </div>
          </div>
          <p className="caption">{caption}</p>
          <div className="rail-row">
            <button className="play" onClick={() => setPlaying((p) => !p)} aria-label={playing ? t('rail_pause') : t('rail_play')}>
              {playing ? <IconPause size={18} /> : <IconPlay size={18} />}
            </button>
            <div className="weekrange">
              {tripWeeks && tripWeeks.length > 0 && (
                <span className="trip" style={{ left: `${(tripWeeks[0] / 51) * 100}%`, width: `${Math.max(1.5, ((tripWeeks.length) / 52) * 100)}%` }} />
              )}
              <input type="range" min={0} max={51} step={1} value={week} aria-label="Week of the year"
                aria-valuetext={`Week of ${weekLabel(week)}`}
                onChange={(e) => { setPlaying(false); setWeek(Number(e.target.value)) }} />
            </div>
          </div>
          <div className="months-axis" aria-hidden="true">{MONTHS.map((m) => <span key={m}>{m}</span>)}</div>
          <div className="legend" style={{ marginTop: '.4rem', marginLeft: 56 }}>
            <span>{t('less_often')}</span>{LEGEND[theme][metric].map((c) => <i key={c} style={{ background: c }} />)}<span>{t('more_often')}</span>
            <span style={{ marginLeft: 'auto' }}>IMD gridded data, 2000–2025</span>
          </div>
        </div>
      </div>
    </section>
  )
}

/** ?debug3d: what the 3D map has been through, to report a problem precisely. */
function Diag3D() {
  const [, tick] = useState(0)
  useEffect(() => { const id = window.setInterval(() => tick((n) => n + 1), 1000); return () => window.clearInterval(id) }, [])
  const d = (window as unknown as { __aagah3d?: { gpu: string; scenes: number; frames: number; lost: number; restored: number; resizes: number; slow: number; buffer: string; log: string[] } }).__aagah3d
  if (!d) return null
  return (
    <div className="diag3d" aria-hidden="true">
      {`GPU: ${d.gpu || 'unknown'}\nbuffer: ${d.buffer}  dpr: ${window.devicePixelRatio}\nscenes: ${d.scenes}  frames: ${d.frames}\ncontext lost: ${d.lost}  restored: ${d.restored}\nresizes: ${d.resizes}  frame gaps >250ms: ${d.slow}\n${d.log.slice(-6).join('\n')}`}
    </div>
  )
}
