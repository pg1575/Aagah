// Scene data loader, kept apart from three.js so pages can fetch it before the 3D engine loads.
export type Metric = 'rainy' | 'heavy' | 'hot' | 'cold'

export interface SceneData {
  n: number
  i: Uint16Array
  j: Uint16Array
  rainy: Uint8Array
  heavy: Uint8Array
  hot: Uint8Array
  cold: Uint8Array
  elev: Uint16Array
  /** what the 3D columns and the flat map show: the same figures smoothed a little across neighbouring
   *  squares and weeks, so the surface reads as weather rather than noise. Readouts use the raw figures. */
  shown: Record<Metric, Uint8Array>
}

// Rain is on a 0.25° grid; heat and cold come from IMD's 1° grid, four squares wide, so they get a wider blur.
const BLUR: Record<Metric, { radius: number; sigma: number }> = {
  rainy: { radius: 1, sigma: 0.9 }, heavy: { radius: 1, sigma: 1.0 }, hot: { radius: 3, sigma: 1.7 }, cold: { radius: 3, sigma: 1.7 },
}

function smooth(n: number, i: Uint16Array, j: Uint16Array, raw: Uint8Array, radius: number, sigma: number): Uint8Array {
  const W = 140
  const at = new Int32Array(W * W).fill(-1)
  for (let c = 0; c < n; c++) at[i[c] * W + j[c]] = c
  const offs: [number, number, number][] = []
  for (let di = -radius; di <= radius; di++) for (let dj = -radius; dj <= radius; dj++) {
    if (di * di + dj * dj <= radius * radius + 1) offs.push([di, dj, Math.exp(-(di * di + dj * dj) / (2 * sigma * sigma))])
  }
  const space = new Float32Array(n * 52)
  for (let c = 0; c < n; c++) {
    const nb: number[] = [], wt: number[] = []
    for (const [di, dj, w] of offs) {
      const ii = i[c] + di, jj = j[c] + dj
      if (ii < 0 || jj < 0 || ii >= W || jj >= W) continue
      const k = at[ii * W + jj]
      if (k >= 0) { nb.push(k); wt.push(w) }
    }
    const tot = wt.reduce((a, b) => a + b, 0)
    for (let w = 0; w < 52; w++) {
      let acc = 0
      for (let m = 0; m < nb.length; m++) acc += raw[nb[m] * 52 + w] * wt[m]
      space[c * 52 + w] = acc / tot
    }
  }
  // and a light blur across weeks, wrapping at the year's end, so playing the year flows
  const out = new Uint8Array(n * 52)
  for (let c = 0; c < n; c++) for (let w = 0; w < 52; w++) {
    const a = space[c * 52 + ((w + 51) % 52)], b = space[c * 52 + w], d = space[c * 52 + ((w + 1) % 52)]
    out[c * 52 + w] = Math.round(0.22 * a + 0.56 * b + 0.22 * d)
  }
  return out
}

let cached: Promise<SceneData> | null = null

export function loadSceneData(url = '/data/india-rain.bin'): Promise<SceneData> {
  if (cached) return cached
  cached = fetch(url).then(async (r) => {
    if (!r.ok) throw new Error('scene data')
    const buf = await r.arrayBuffer()
    const n = new DataView(buf).getUint32(0, true)
    let off = 4
    const take16 = () => { const a = new Uint16Array(buf.slice(off, off + 2 * n)); off += 2 * n; return a }
    const take8 = () => { const a = new Uint8Array(buf, off, 52 * n); off += 52 * n; return a }
    const i = take16(), j = take16()
    const rainy = take8(), heavy = take8(), hot = take8(), cold = take8()
    const elev = take16()
    const raw = { rainy, heavy, hot, cold }
    const shown = Object.fromEntries((Object.keys(BLUR) as Metric[]).map((m) =>
      [m, smooth(n, i, j, raw[m], BLUR[m].radius, BLUR[m].sigma)])) as Record<Metric, Uint8Array>
    return { n, i, j, rainy, heavy, hot, cold, elev, shown }
  })
  cached.catch(() => { cached = null })
  return cached
}

