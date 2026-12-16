// A 3D close-up of one place's neighbourhood for destination and trip pages.
import { useEffect, useRef, useState } from 'react'
import { useApp } from '../lib/app'
import { weekLabel } from '../lib/format'
import { loadSceneData, type Metric } from '../three/data'
import type { MonsoonScene } from '../three/MonsoonScene'

export function CompactScene({ cell, week, label, metric = 'rainy' }: { cell: number; week: number; label?: string; metric?: Metric }) {
  const { lite, theme } = useApp()
  const sceneRef = useRef<MonsoonScene | null>(null)
  const ref = useRef<HTMLCanvasElement>(null)
  const [value, setValue] = useState<number | null>(null)
  const [failed, setFailed] = useState(false)
  const [rebuild, setRebuild] = useState(0)

  useEffect(() => {
    if (lite || !ref.current) return
    let scene: MonsoonScene | null = null
    let gone = false
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    Promise.all([loadSceneData(), import('../three/MonsoonScene')]).then(([d, { MonsoonScene }]) => {
      if (gone || !ref.current) return
      try {
        scene = new MonsoonScene(ref.current, d, { reducedMotion: reduced, compact: true, theme,
          onLost: () => setRebuild((n) => n + 1), lowPower: rebuild > 0 })
      } catch { setFailed(true); return }
      sceneRef.current = scene
      scene.setMetric(metric)
      scene.setWeek(week)
      scene.focus(cell, 46)
      setValue(d[metric][cell * 52 + week])
    }).catch(() => setFailed(true))
    const onResize = () => scene?.resize()
    window.addEventListener('resize', onResize)
    return () => { gone = true; window.removeEventListener('resize', onResize); scene?.dispose(); sceneRef.current = null }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cell, week, metric, lite, rebuild])
  useEffect(() => { if (rebuild > 3) setFailed(true) }, [rebuild])
  useEffect(() => { sceneRef.current?.setTheme(theme) }, [theme])

  if (lite || failed) return null
  return (
    <div className="compact-scene">
      <canvas key={rebuild} ref={ref} aria-label={`3D view of rain around ${label ?? 'this place'} in the week of ${weekLabel(week)}`} />
      <p className="scene-label">{label ? `${label}: ` : ''}rain on {value ?? '…'}% of days in the week of {weekLabel(week)}</p>
    </div>
  )
}
