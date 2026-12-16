// Place photos from Wikimedia Commons: shown only when the server has checked the licence is free, always with credit.
import { useEffect, useState } from 'react'
import { api } from '../lib/api'

export interface Photo { file: string; thumb_url: string; width: number | null; height: number | null; artist: string; licence: string; licence_url: string; page_url: string; credit_line: string }

const cache = new Map<string, Photo | null>()

export function usePhotos(ids: string[]): Record<string, Photo | null> {
  const key = ids.filter(Boolean).join(',')
  const [map, setMap] = useState<Record<string, Photo | null>>(() => Object.fromEntries(ids.filter((i) => cache.has(i)).map((i) => [i, cache.get(i)!])))
  useEffect(() => {
    const need = key ? key.split(',').filter((i) => !cache.has(i)) : []
    if (!need.length) { setMap(Object.fromEntries(key.split(',').filter(Boolean).map((i) => [i, cache.get(i) ?? null]))); return }
    let gone = false
    api<{ images: Record<string, Photo | null> }>(`/api/images?ids=${need.slice(0, 60).join(',')}`).then((r) => {
      for (const i of need) cache.set(i, r.images[i] ?? null)
      if (!gone) setMap(Object.fromEntries(key.split(',').map((i) => [i, cache.get(i) ?? null])))
    }).catch(() => undefined)
    return () => { gone = true }
  }, [key])
  return map
}

export function Credit({ p }: { p: Photo }) {
  return (
    <span className="photo-credit">
      Photo: <a href={p.page_url} target="_blank" rel="noopener noreferrer">{p.artist}</a>,{' '}
      {p.licence_url ? <a href={p.licence_url} target="_blank" rel="noopener noreferrer license">{p.licence}</a> : p.licence}, via Wikimedia Commons
    </span>
  )
}

export function PlacePhoto({ id, alt }: { id: string; alt: string }) {
  const p = usePhotos([id])[id]
  const [broken, setBroken] = useState(false)
  if (!p || broken) return null
  return (
    <figure className="place-photo">
      <img src={p.thumb_url} alt={alt} width={p.width ?? undefined} height={p.height ?? undefined} loading="lazy" decoding="async"
        referrerPolicy="no-referrer" onError={() => setBroken(true)} />
      <figcaption><Credit p={p} /></figcaption>
    </figure>
  )
}
