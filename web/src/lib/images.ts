// Place photos from Wikimedia Commons (via /api/images), with licence and credit. Batched and cached per page load.
import { useEffect, useState } from 'react'
import { api, type ImageMeta } from './api'

const cache = new Map<string, ImageMeta | null>()

export function useImages(ids: (string | null | undefined)[]): Record<string, ImageMeta | null> {
  const want = [...new Set(ids.filter((x): x is string => !!x && /^Q\d+$/.test(x)))]
  const key = want.join(',')
  const [, bump] = useState(0)
  useEffect(() => {
    const todo = want.filter((q) => !cache.has(q))
    if (!todo.length) return
    let gone = false
    ;(async () => {
      for (let i = 0; i < todo.length; i += 30) {
        try {
          const r = await api<{ images: Record<string, ImageMeta | null> }>(`/api/images?ids=${todo.slice(i, i + 30).join(',')}`)
          Object.entries(r.images).forEach(([q, m]) => cache.set(q, m))
        } catch { /* offline or source down: no photos, pages still work */ }
      }
      if (!gone) bump((n) => n + 1)
    })()
    return () => { gone = true }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key])
  return Object.fromEntries(want.map((q) => [q, cache.get(q) ?? null]))
}
