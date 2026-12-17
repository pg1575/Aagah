// India's weather year in 3D: one column per 0.25-degree IMD grid cell (about 25 km), standing on a plinth
// whose height follows the ground's elevation. Column height and colour show the chosen measure for a week.
import * as THREE from 'three'

import type { Metric, SceneData } from './data'
export type { Metric, SceneData } from './data'

export type Theme = 'light' | 'dark'

/** What the 3D map has been through on this page; shown with ?debug3d and kept on window.__aagah3d. */
export const DIAG = { gpu: '', scenes: 0, frames: 0, lost: 0, restored: 0, resizes: 0, slow: 0, buffer: '', log: [] as string[] }
;(window as unknown as { __aagah3d: typeof DIAG }).__aagah3d = DIAG

// Two looks for the same world. Night: dark ground, columns glow brighter the more often it happens.
// Day: a white architect's model under a pale monsoon sky, columns get deeper the more often it happens.
interface Look {
  bg: THREE.Color; groundLow: THREE.Color; groundHigh: THREE.Color
  sky: THREE.Color; earth: THREE.Color; hemi: number
  keyColor: THREE.Color; key: number; rimColor: THREE.Color; rim: number; exposure: number
  ramps: Record<Metric, THREE.Color[]>
}
const C = (h: string) => new THREE.Color(h)
const mul = (a: string, b: string) => C(a).multiply(C(b))
const ramps = (r: Record<Metric, string[]>) =>
  Object.fromEntries(Object.entries(r).map(([k, v]) => [k, v.map(C)])) as Record<Metric, THREE.Color[]>
const LOOKS: Record<Theme, Look> = {
  dark: {
    bg: C('#06131a'), groundLow: mul('#0f222b', '#132a33'), groundHigh: mul('#0f222b', '#5b7682'),
    sky: C('#d6ebff'), earth: C('#10262f'), hemi: 1.7, keyColor: C('#ffffff'), key: 2.1, rimColor: C('#7fb8ff'), rim: 0.55, exposure: 1.3,
    ramps: ramps({
      rainy: ['#22404c', '#1c5683', '#2273bb', '#3796ea', '#7cc2ff', '#dcefff'],
      heavy: ['#22404c', '#22507a', '#2a6cad', '#3f8fe0', '#85c4ff', '#e3f2ff'],
      hot: ['#3a3a33', '#6b3d1b', '#a5591f', '#da7a24', '#f7a649', '#ffdcab'],
      cold: ['#2a3d48', '#2e5976', '#4683a8', '#75b2d4', '#b3ddf0', '#f4fcff'],
    }),
  },
  light: {
    bg: C('#dde8ea'), groundLow: C('#e8ede7'), groundHigh: C('#fbfbf7'),
    sky: C('#ffffff'), earth: C('#9fb1b6'), hemi: 1.55, keyColor: C('#fff8ec'), key: 1.55, rimColor: C('#c4dbff'), rim: 0.3, exposure: 1.0,
    ramps: ramps({
      rainy: ['#d3dde0', '#a8cbeb', '#5d9fe0', '#2a72c4', '#164f97', '#0b2e5e'],
      heavy: ['#d3dde0', '#b0cfee', '#6aa3df', '#3270bd', '#1c4c8c', '#0e2c57'],
      hot: ['#e0dbd0', '#f3c597', '#ea9550', '#cf6520', '#9c430d', '#632705'],
      cold: ['#d6e0e3', '#bcdcec', '#82bfdc', '#4791bd', '#25628a', '#123c59'],
    }),
  },
}
const AMBER = new THREE.Color('#e8a317')
const CENTER_I = 60, CENTER_J = 70
const UP = new THREE.Vector3(0, 1, 0)
const smooth = (x: number) => x * x * (3 - 2 * x)

function sample(cols: THREE.Color[], v: number, out: THREE.Color): THREE.Color {
  const x = Math.min(1, Math.max(0, v / 100)) * (cols.length - 1)
  const k = Math.min(cols.length - 2, Math.floor(x))
  return out.copy(cols[k]).lerp(cols[k + 1], x - k)
}

export function cellPosition(d: SceneData, c: number, out = new THREE.Vector3()): THREE.Vector3 {
  return out.set(d.j[c] - CENTER_J, 0, -(d.i[c] - CENTER_I))
}

export interface SceneOptions {
  reducedMotion: boolean
  onHover?: (cell: number | null, x: number, y: number) => void
  onWeek?: (week: number) => void
  onPick?: (cell: number) => void
  compact?: boolean
  theme?: Theme
  /** the browser dropped the WebGL context (GPU reset, sleep, too many contexts); the owner makes a new scene */
  onLost?: () => void
  /** after a dropped context: draw at 1x to ask less of the GPU */
  lowPower?: boolean
  /** space (px) on each side of the canvas that is covered by text or controls; India is fitted into the rest */
  insets?: () => { left: number; top: number; right: number; bottom: number }
}

export class MonsoonScene {
  private renderer: THREE.WebGLRenderer
  private scene = new THREE.Scene()
  private camera: THREE.PerspectiveCamera
  private ground: THREE.InstancedMesh
  private columns: THREE.InstancedMesh
  private beacon = new THREE.Group()
  private ring: THREE.Mesh
  private tripRing: THREE.Mesh
  private beam: THREE.Mesh
  private hemi: THREE.HemisphereLight
  private keyLight: THREE.DirectionalLight
  private rimLight: THREE.DirectionalLight
  private fog: THREE.Fog
  private bgNow = new THREE.Color()
  private elevT: Float32Array
  // 0 = night, 1 = day; eases towards mixTarget when the theme changes
  private mix = 0
  private mixTarget = 0
  private raycaster = new THREE.Raycaster()
  private pointer = new THREE.Vector2(9, 9)
  private pointerPx = { x: 0, y: 0 }
  private hoverDirty = false
  private hovered: number | null = null
  private raf = 0
  private clock = new THREE.Clock()
  private data: SceneData
  private opts: SceneOptions
  private groundTop: Float32Array
  private heights: Float32Array
  private metric: Metric = 'rainy'
  private week = 0
  private playing = false
  private speed = 1.25
  private dirty = true
  private focusCell: number | null = null
  private tripWeeks: number[] | null = null
  private visible = true
  private lastWeekEmit = -1
  // camera rig (spherical around a target)
  private cur = { tx: 0, ty: 0, tz: 4, r: 190, phi: 0.92, theta: 0.12 }
  private want = { tx: 0, ty: 0, tz: 4, r: 190, phi: 0.92, theta: 0.12 }
  private homeTx = 0
  private homeTz = 4
  private homeR = 190
  private ext = { minX: -70, maxX: 70, minZ: -64, maxZ: 64 }
  private drag: { x: number; y: number; theta: number; phi: number; moved: boolean } | null = null
  private observer: IntersectionObserver
  private tmpM = new THREE.Matrix4()
  private tmpQ = new THREE.Quaternion()
  private tmpV = new THREE.Vector3()
  private tmpS = new THREE.Vector3()
  private tmpC = new THREE.Color()
  private tmpC2 = new THREE.Color()
  private lost = false
  private onRestored = () => { DIAG.restored += 1; DIAG.log.push(`${new Date().toLocaleTimeString()} context restored`) }
  private lastFrame = 0
  private maxDpr = 1
  private checked = 0
  private onLost = (e: Event) => {
    e.preventDefault()
    DIAG.lost += 1
    DIAG.log.push(`${new Date().toLocaleTimeString()} context lost`)
    console.warn('Aagah: the browser dropped the 3D map\'s graphics context; rebuilding it')
    this.lost = true
    cancelAnimationFrame(this.raf)
    this.raf = 0
    this.opts.onLost?.()
  }
  private onVis = () => { this.visibleDoc = document.visibilityState === 'visible'; this.loop() }
  private visibleDoc = true
  private started = false

  constructor(private canvas: HTMLCanvasElement, data: SceneData, opts: SceneOptions) {
    this.data = data
    this.opts = opts
    // the map's real extent, for framing
    for (let c = 0, v = new THREE.Vector3(); c < data.n; c++) {
      cellPosition(data, c, v)
      if (c === 0) this.ext = { minX: v.x, maxX: v.x, minZ: v.z, maxZ: v.z }
      this.ext.minX = Math.min(this.ext.minX, v.x); this.ext.maxX = Math.max(this.ext.maxX, v.x)
      this.ext.minZ = Math.min(this.ext.minZ, v.z); this.ext.maxZ = Math.max(this.ext.maxZ, v.z)
    }
    const mobile = Math.min(window.innerWidth, window.innerHeight) < 700
    // Retina screens are sharp enough without multisampling, which multiplies GPU memory; a big 2x canvas with
    // 4x multisampling is what gets a context dropped on Macs under memory pressure.
    const dpr = window.devicePixelRatio || 1
    // preserveDrawingBuffer: if a frame is ever skipped or late, the last picture stays on screen instead of an
    // empty (white or see-through) canvas.
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: dpr < 1.5, powerPreference: 'default', preserveDrawingBuffer: true })
    try {
      const gl = this.renderer.getContext()
      const ext = gl.getExtension('WEBGL_debug_renderer_info')
      DIAG.gpu = ext ? String(gl.getParameter(ext.UNMASKED_RENDERER_WEBGL)) : String(gl.getParameter(gl.RENDERER))
    } catch { /* not allowed */ }
    DIAG.scenes += 1
    this.maxDpr = opts.lowPower ? 1 : Math.min(dpr, mobile ? 1.75 : 2)
    this.renderer.setPixelRatio(this.maxDpr)
    this.renderer.outputColorSpace = THREE.SRGBColorSpace
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping
    this.mix = this.mixTarget = opts.theme === 'light' ? 1 : 0
    this.scene.background = this.bgNow
    this.fog = new THREE.Fog(this.bgNow.clone(), 160, 420)
    this.scene.fog = this.fog
    this.camera = new THREE.PerspectiveCamera(opts.compact ? 38 : 32, 1, 1, 1200)

    this.hemi = new THREE.HemisphereLight('#d6ebff', '#10262f', 1.7)
    this.keyLight = new THREE.DirectionalLight('#ffffff', 2.1)
    this.keyLight.position.set(-80, 160, 60)
    this.rimLight = new THREE.DirectionalLight('#7fb8ff', 0.55)
    this.rimLight.position.set(120, 60, -140)
    this.scene.add(this.hemi, this.keyLight, this.rimLight)

    const n = data.n
    this.groundTop = new Float32Array(n)
    this.heights = new Float32Array(n)
    this.elevT = new Float32Array(n)
    const groundGeo = new THREE.BoxGeometry(1, 1, 1)
    groundGeo.translate(0, 0.5, 0)
    this.ground = new THREE.InstancedMesh(groundGeo, new THREE.MeshStandardMaterial({ color: '#ffffff', roughness: 0.9, metalness: 0 }), n)
    const colGeo = new THREE.BoxGeometry(1, 1, 1)
    colGeo.translate(0, 0.5, 0)
    this.columns = new THREE.InstancedMesh(colGeo, new THREE.MeshStandardMaterial({ roughness: 0.45, metalness: 0.08 }), n)
    for (let c = 0; c < n; c++) {
      const h = 0.25 + (data.elev[c] / 1000) * 0.75
      this.groundTop[c] = h
      cellPosition(data, c, this.tmpV)
      this.tmpM.compose(this.tmpV, this.tmpQ.identity(), this.tmpS.set(1, h, 1))
      this.ground.setMatrixAt(c, this.tmpM)
      this.elevT[c] = Math.min(1, data.elev[c] / 5000)
      this.ground.setColorAt(c, this.tmpC.set('#132a33'))
      this.columns.setColorAt(c, this.tmpC.set('#1a2a33'))
    }
    this.ground.instanceMatrix.needsUpdate = true
    this.columns.instanceMatrix.setUsage(THREE.DynamicDrawUsage)
    this.scene.add(this.ground, this.columns)

    // beacon for a chosen place: a pulsing ring and a beam of light
    this.ring = new THREE.Mesh(new THREE.RingGeometry(1.2, 1.7, 48),
      new THREE.MeshBasicMaterial({ color: AMBER, transparent: true, opacity: 0.95, side: THREE.DoubleSide, depthWrite: false }))
    this.ring.rotation.x = -Math.PI / 2
    this.tripRing = new THREE.Mesh(new THREE.RingGeometry(2.2, 2.45, 64),
      new THREE.MeshBasicMaterial({ color: AMBER, transparent: true, opacity: 0.45, side: THREE.DoubleSide, depthWrite: false }))
    this.tripRing.rotation.x = -Math.PI / 2
    this.beam = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.14, 1, 12, 1, true),
      new THREE.MeshBasicMaterial({ color: AMBER, transparent: true, opacity: 0.5, blending: THREE.AdditiveBlending, depthWrite: false }))
    this.beam.geometry.translate(0, 0.5, 0)
    this.beam.scale.set(1, 16, 1)
    this.beacon.add(this.ring, this.tripRing, this.beam)
    this.beacon.visible = false
    this.scene.add(this.beacon)
    this.applyLook()

    canvas.addEventListener('pointermove', this.onMove)
    canvas.addEventListener('pointerdown', this.onDown)
    window.addEventListener('pointerup', this.onUp)
    canvas.addEventListener('pointerleave', this.onLeave)
    canvas.addEventListener('dblclick', this.onDouble)
    document.addEventListener('visibilitychange', this.onVis)
    canvas.addEventListener('webglcontextlost', this.onLost)
    canvas.addEventListener('webglcontextrestored', this.onRestored)
    this.observer = new IntersectionObserver((e) => { this.visible = e[0]?.isIntersecting ?? true; this.loop() })
    this.observer.observe(canvas)
    this.resize()
    if (opts.compact) { this.cur.r = this.want.r = 150 }
    this.started = true
    if (location.search.includes('debug3d')) (window as unknown as { __scene?: MonsoonScene }).__scene = this
    this.loop()
  }

  setMetric(m: Metric) { this.metric = m; this.dirty = true; this.loop() }

  /** Switch between the night and day looks; eases over 0.6 s unless motion is reduced. */
  setTheme(theme: Theme, animate = true) {
    this.mixTarget = theme === 'light' ? 1 : 0
    if (!animate || this.opts.reducedMotion) { this.mix = this.mixTarget; this.applyLook(); this.dirty = true }
    this.loop()
  }
  setWeek(w: number) { this.week = ((w % 52) + 52) % 52; this.dirty = true; this.loop() }
  getWeek() { return this.week }
  setPlaying(p: boolean) { this.playing = p; this.loop() }
  setTripWeeks(w: number[] | null) { this.tripWeeks = w; this.dirty = true; this.loop() }

  focus(cell: number | null, distance = 60) {
    this.focusCell = cell
    if (cell == null) {
      Object.assign(this.want, { tx: this.homeTx, ty: 0, tz: this.homeTz, r: this.opts.compact ? 150 : this.homeR, phi: 0.92 })
      this.beacon.visible = false
    } else {
      const p = cellPosition(this.data, cell, this.tmpV)
      Object.assign(this.want, { tx: p.x, ty: 2, tz: p.z, r: distance, phi: 0.95 })
      this.beacon.position.set(p.x, this.groundTop[cell] + 0.05, p.z)
      this.beacon.visible = true
    }
    if (this.opts.reducedMotion) Object.assign(this.cur, this.want)
    this.dirty = true
    this.loop()
  }

  resize() {
    const w = this.canvas.clientWidth || 1, h = this.canvas.clientHeight || 1
    // keep the drawing buffer under about 5 million pixels, whatever the screen
    this.renderer.setPixelRatio(Math.min(this.maxDpr, Math.sqrt(5_000_000 / (w * h))))
    this.renderer.setSize(w, h, false)
    DIAG.resizes += 1
    DIAG.buffer = `${this.renderer.domElement.width}×${this.renderer.domElement.height} @${this.renderer.getPixelRatio().toFixed(2)}`
    this.camera.aspect = w / h
    const aspect = w / h
    if (this.opts.compact) {
      this.camera.fov = 38 * (aspect < 1 ? 1.4 : aspect < 1.3 ? 1.15 : 1)
      this.camera.clearViewOffset()
      this.camera.updateProjectionMatrix()
    } else {
      this.fitHome(w, h)
    }
    if (this.focusCell == null) {
      this.want.tx = this.homeTx
      this.want.tz = this.homeTz
      if (!this.opts.compact) this.want.r = this.homeR
      if (!this.started) { this.cur.tx = this.homeTx; this.cur.tz = this.homeTz; this.cur.r = this.want.r }
    }
    this.loop()
    // setSize empties the drawing buffer: draw again now rather than waiting for the next frame
    if (this.started && !this.lost) this.renderer.render(this.scene, this.camera)
  }

  /** Frame all of India inside the part of the canvas not covered by the page's text and controls. */
  private fitHome(w: number, h: number) {
    const ins = this.opts.insets?.() ?? { left: 0, top: 0, right: 0, bottom: 0 }
    let L = Math.max(0, ins.left), T = Math.max(0, ins.top), R = w - Math.max(0, ins.right), B = h - Math.max(0, ins.bottom)
    if (R - L < 260) { L = 0; R = w }            // too narrow beside the text: use the full width behind it
    if (B - T < 200) { T = 0; B = h }
    const fov = 32
    this.camera.fov = fov
    const e = this.ext
    const spanX = e.maxX - e.minX + 6, spanZ = e.maxZ - e.minZ + 6
    // On screen the map is tilted (phi 0.92): its depth shrinks to about 0.6 of its width-scale, columns included.
    const px = Math.min(((R - L) * 0.94) / spanX, ((B - T) * 0.94) / (spanZ * 0.6))   // pixels per map unit
    const tanHalf = Math.tan(THREE.MathUtils.degToRad(fov / 2))
    this.homeR = Math.min(900, Math.max(90, h / (px * 2 * tanHalf)))
    this.homeTx = (e.minX + e.maxX) / 2
    this.homeTz = (e.minZ + e.maxZ) / 2 + 4
    // shift the picture so the map's centre lands in the middle of the free area
    const cx = (L + R) / 2, cy = (T + B) / 2
    this.camera.setViewOffset(w, h, w / 2 - cx, h / 2 - cy, w, h)
    this.camera.updateProjectionMatrix()
  }

  dispose() {
    cancelAnimationFrame(this.raf)
    this.observer.disconnect()
    this.canvas.removeEventListener('pointermove', this.onMove)
    this.canvas.removeEventListener('pointerdown', this.onDown)
    window.removeEventListener('pointerup', this.onUp)
    this.canvas.removeEventListener('pointerleave', this.onLeave)
    this.canvas.removeEventListener('dblclick', this.onDouble)
    document.removeEventListener('visibilitychange', this.onVis)
    this.canvas.removeEventListener('webglcontextlost', this.onLost)
    this.canvas.removeEventListener('webglcontextrestored', this.onRestored)
    this.scene.traverse((o) => {
      const m = o as THREE.Mesh
      if (m.geometry) m.geometry.dispose()
      const mat = m.material as THREE.Material | THREE.Material[] | undefined
      if (Array.isArray(mat)) mat.forEach((x) => x.dispose()); else mat?.dispose()
    })
    this.renderer.dispose()
    // free the GPU context now rather than at garbage collection: browsers keep only about 16, then drop the oldest
    if (!this.lost) this.renderer.forceContextLoss()
  }

  private onMove = (e: PointerEvent) => {
    const r = this.canvas.getBoundingClientRect()
    this.pointer.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1)
    this.pointerPx = { x: e.clientX - r.left, y: e.clientY - r.top }
    if (this.drag) {
      const dx = e.clientX - this.drag.x, dy = e.clientY - this.drag.y
      if (Math.abs(dx) + Math.abs(dy) > 4) this.drag.moved = true
      this.want.theta = this.drag.theta - dx * 0.006
      if (e.pointerType === 'mouse') this.want.phi = Math.min(1.25, Math.max(0.42, this.drag.phi - dy * 0.004))
    }
    this.hoverDirty = true
    this.loop()
  }

  private onDown = (e: PointerEvent) => {
    this.drag = { x: e.clientX, y: e.clientY, theta: this.want.theta, phi: this.want.phi, moved: false }
  }

  private onUp = (e: PointerEvent) => {
    const tap = this.drag && !this.drag.moved && e.target === this.canvas
    this.drag = null
    if (tap && this.opts.onPick) {
      const r = this.canvas.getBoundingClientRect()
      this.pointer.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1)
      this.raycaster.setFromCamera(this.pointer, this.camera)
      const hit = this.raycaster.intersectObjects([this.columns, this.ground], false)[0]
      if (hit?.instanceId != null) this.opts.onPick(hit.instanceId)
    }
  }

  private onLeave = () => {
    this.pointer.set(9, 9)
    this.hovered = null
    this.opts.onHover?.(null, 0, 0)
  }

  private onDouble = () => { this.want.theta = 0.12; this.want.phi = 0.92; this.loop() }

  private loop = () => {
    if (this.raf) return
    this.raf = requestAnimationFrame(this.frame)
  }

  private frame = () => {
    this.raf = 0
    const raw = this.clock.getDelta()
    const nowMs = performance.now()
    if (this.lastFrame && nowMs - this.lastFrame > 250 && this.visible && this.visibleDoc) {
      DIAG.slow += 1
      DIAG.log.push(`${new Date().toLocaleTimeString()} frame gap ${Math.round(nowMs - this.lastFrame)} ms`)
    }
    this.lastFrame = nowMs
    DIAG.frames += 1
    const dt = Number.isFinite(raw) ? Math.min(0.05, raw) : 0.016
    if (this.lost || !this.visible || !this.visibleDoc) return
    let animating = false
    if (this.playing) {
      this.week = (this.week + dt * this.speed) % 52
      this.dirty = true
      animating = true
      const w = Math.floor(this.week)
      if (w !== this.lastWeekEmit) { this.lastWeekEmit = w; this.opts.onWeek?.(this.week) }
    }
    if (this.mix !== this.mixTarget) {
      const step = dt / 0.6                 // matches the 0.6 s colour transition in styles.css
      this.mix = this.mix < this.mixTarget ? Math.min(this.mixTarget, this.mix + step) : Math.max(this.mixTarget, this.mix - step)
      this.applyLook()
      this.dirty = true
      animating = true
    }
    if (this.dirty) { this.updateColumns(); this.dirty = false }
    // camera easing, with a slow sway when idle
    const k = this.opts.reducedMotion ? 1 : 1 - Math.exp(-dt * 3.2)
    const t = performance.now() / 1000
    const sway = this.opts.reducedMotion || this.drag || this.focusCell != null ? 0 : Math.sin(t * 0.09) * 0.11
    for (const key of ['tx', 'ty', 'tz', 'r', 'phi', 'theta'] as const) {
      const target = key === 'theta' ? this.want.theta + sway : this.want[key]
      const d = target - this.cur[key]
      this.cur[key] += d * k
      if (Math.abs(d) > 0.0005) animating = true
    }
    const { tx, ty, tz, r, phi, theta } = this.cur
    this.camera.position.set(tx + r * Math.sin(phi) * Math.sin(theta), ty + r * Math.cos(phi), tz + r * Math.sin(phi) * Math.cos(theta))
    // fog follows the camera distance, so a far camera (small or narrow screens) never fogs India away
    this.fog.near = r * 0.85
    this.fog.far = r * 2.2 + 60
    if (this.camera.far < r * 3) { this.camera.far = r * 3; this.camera.updateProjectionMatrix() }
    this.camera.up.copy(UP)
    this.camera.lookAt(tx, ty, tz)
    if (this.beacon.visible) {
      const s = 1 + 0.25 * Math.sin(t * 3)
      this.ring.scale.set(s, s, 1)
      ;(this.ring.material as THREE.MeshBasicMaterial).opacity = 0.55 + 0.4 * Math.sin(t * 3 + 1)
      animating = animating || !this.opts.reducedMotion
    }
    if (this.hoverDirty) { this.hoverDirty = false; this.pick() }
    // a context can be lost without the event reaching us (seen after sleep); check now and then
    if (t - this.checked > 2) {
      this.checked = t
      if (this.renderer.getContext().isContextLost()) { this.onLost(new Event('webglcontextlost')); return }
    }
    this.renderer.render(this.scene, this.camera)
    if (animating || sway !== 0) this.loop()
  }

  private valueAt(c: number): number {
    const arr = this.data.shown[this.metric]
    const w0 = Math.floor(this.week) % 52, w1 = (w0 + 1) % 52, f = this.week - Math.floor(this.week)
    return arr[c * 52 + w0] * (1 - f) + arr[c * 52 + w1] * f
  }

  /** Background, fog, lights, exposure, ground and beacon for the current mix of night and day. */
  private applyLook() {
    const m = smooth(this.mix), a = LOOKS.dark, b = LOOKS.light
    const lerp = (x: number, y: number) => x + (y - x) * m
    this.bgNow.lerpColors(a.bg, b.bg, m)
    this.fog.color.copy(this.bgNow)
    this.hemi.color.lerpColors(a.sky, b.sky, m)
    this.hemi.groundColor.lerpColors(a.earth, b.earth, m)
    this.hemi.intensity = lerp(a.hemi, b.hemi)
    this.keyLight.color.lerpColors(a.keyColor, b.keyColor, m)
    this.keyLight.intensity = lerp(a.key, b.key)
    this.rimLight.color.lerpColors(a.rimColor, b.rimColor, m)
    this.rimLight.intensity = lerp(a.rim, b.rim)
    this.renderer.toneMappingExposure = lerp(a.exposure, b.exposure)
    for (let c = 0; c < this.data.n; c++) {
      this.tmpC.lerpColors(a.groundLow, a.groundHigh, this.elevT[c])
      this.tmpC2.lerpColors(b.groundLow, b.groundHigh, this.elevT[c])
      this.ground.setColorAt(c, this.tmpC.lerp(this.tmpC2, m))
    }
    if (this.ground.instanceColor) this.ground.instanceColor.needsUpdate = true
    // a light beam adds light at night; by day it has to be painted on
    const mat = this.beam.material as THREE.MeshBasicMaterial
    const blending = m > 0.5 ? THREE.NormalBlending : THREE.AdditiveBlending
    if (mat.blending !== blending) { mat.blending = blending; mat.needsUpdate = true }
    mat.opacity = m > 0.5 ? 0.6 : 0.5
  }

  private updateColumns() {
    const d = this.data
    const m = smooth(this.mix)
    const focus = this.focusCell
    const fp = focus != null ? cellPosition(d, focus, new THREE.Vector3()) : null
    for (let c = 0; c < d.n; c++) {
      const v = this.valueAt(c)
      const h = 0.15 + Math.pow(v / 100, 0.85) * 13
      this.heights[c] = h
      cellPosition(d, c, this.tmpV)
      const dist = fp ? Math.hypot(this.tmpV.x - fp.x, this.tmpV.z - fp.z) : 0
      this.tmpV.y = this.groundTop[c]
      this.tmpM.compose(this.tmpV, this.tmpQ.identity(), this.tmpS.set(1, h, 1))
      this.columns.setMatrixAt(c, this.tmpM)
      sample(LOOKS.dark.ramps[this.metric], v, this.tmpC)
      if (m > 0) this.tmpC.lerp(sample(LOOKS.light.ramps[this.metric], v, this.tmpC2), m)
      // around a chosen place, columns further away fade into the sky
      if (fp && dist >= 12) this.tmpC.lerp(this.bgNow, 1 - Math.max(0.62, 1 - (dist - 12) / 40))
      if (c === focus) this.tmpC.lerp(AMBER, 0.55)
      this.columns.setColorAt(c, this.tmpC)
    }
    this.columns.instanceMatrix.needsUpdate = true
    if (this.columns.instanceColor) this.columns.instanceColor.needsUpdate = true
    this.columns.computeBoundingSphere()
    if (focus != null) {
      const inTrip = this.tripWeeks?.includes(Math.floor(this.week)) ?? false
      this.tripRing.visible = inTrip
    }
  }

  private pick() {
    if (!this.opts.onHover || this.drag?.moved) return
    if (Math.abs(this.pointer.x) > 1 || Math.abs(this.pointer.y) > 1) return
    this.raycaster.setFromCamera(this.pointer, this.camera)
    const hit = this.raycaster.intersectObjects([this.columns, this.ground], false)[0]
    const id = hit?.instanceId ?? null
    if (id !== this.hovered) this.hovered = id
    this.opts.onHover(id, this.pointerPx.x, this.pointerPx.y)
  }
}
