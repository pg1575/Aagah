import { useEffect, useId, useRef, useState } from 'react'
import { api, type SearchHit } from '../lib/api'
import { IconSearch } from './icons'
import { useApp } from '../lib/app'
import type { Key } from '../lib/strings'

const KIND: Record<string, Key> = { pin: 'search_pin', district: 'search_district', town: 'kind_destination', place: 'place', state: 'search_state' }

export function SearchBox({ onSelect, placeholder, label, autoFocus = false, initial = '', className = '', places = false }: {
  onSelect: (hit: SearchHit) => void; placeholder: string; label?: string; autoFocus?: boolean; initial?: string; className?: string
  /** only places a trip can go to (no states) */ places?: boolean
}) {
  const { t } = useApp()
  const [q, setQ] = useState(initial)
  const [hits, setHits] = useState<SearchHit[]>([])
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(0)
  const id = useId()
  const timer = useRef<number>(0)
  const seq = useRef(0)
  const focused = useRef(false)

  useEffect(() => { setQ(initial) }, [initial])

  useEffect(() => {
    window.clearTimeout(timer.current)
    if (!focused.current) return            // a prefilled value does not open the list
    const s = q.trim()
    if (s.length < 2 && !/^\d+$/.test(s)) { setHits([]); return }
    timer.current = window.setTimeout(async () => {
      const n = ++seq.current
      try {
        const r = await api<{ results: SearchHit[] }>(`/api/search?q=${encodeURIComponent(s)}&limit=8`)
        if (n === seq.current) { setHits(places ? r.results.filter((h) => h.kind !== 'state') : r.results); setActive(0); setOpen(true) }
      } catch { /* offline: keep old results */ }
    }, 160)
    return () => window.clearTimeout(timer.current)
  }, [q])

  function choose(h: SearchHit) {
    setQ(h.kind === 'pin' ? `${h.label}, ${h.sub.split(',')[0]}` : h.label)
    setOpen(false)
    onSelect(h)
  }

  return (
    <div className={`hero-search ${className}`} style={{ position: 'relative' }}>
      {label && <label htmlFor={id}>{label}</label>}
      <div style={{ position: 'relative' }}>
        <span className="icon"><IconSearch size={20} /></span>
        <input id={id} type="search" value={q} placeholder={placeholder} autoFocus={autoFocus} autoComplete="off"
          role="combobox" aria-expanded={open && hits.length > 0} aria-controls={`${id}-list`} aria-autocomplete="list"
          onChange={(e) => setQ(e.target.value)} onFocus={() => { focused.current = true; if (hits.length) setOpen(true) }}
          onBlur={() => { focused.current = false; window.setTimeout(() => setOpen(false), 150) }}
          onKeyDown={(e) => {
            if (e.key === 'ArrowDown') { e.preventDefault(); setActive((a) => Math.min(a + 1, hits.length - 1)) }
            else if (e.key === 'ArrowUp') { e.preventDefault(); setActive((a) => Math.max(a - 1, 0)) }
            else if (e.key === 'Enter' && hits[active]) { e.preventDefault(); choose(hits[active]) }
            else if (e.key === 'Escape') setOpen(false)
          }} />
        {open && hits.length > 0 && (
          <ul className="suggest" role="listbox" id={`${id}-list`}>
            {hits.map((h, i) => (
              <li key={`${h.kind}-${h.ref}-${i}`} role="option" aria-selected={i === active}
                onMouseDown={(e) => { e.preventDefault(); choose(h) }} onMouseEnter={() => setActive(i)}>
                <span className="kind">{KIND[h.kind] ? t(KIND[h.kind]) : ''}</span>
                <span><b>{h.label}</b> <span className="sub">{h.sub}</span>{h.fuzzy && <span className="sub"> · {t('did_you_mean')}</span>}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  )
}

export function hitTarget(h: SearchHit): string {
  if (h.kind === 'place') return `/p/${h.ref}`
  if (h.kind === 'state') return `/explore?state=${encodeURIComponent(h.label)}`
  const [pin, name] = h.ref.split('|')
  return name ? `/d/${pin}?name=${encodeURIComponent(name)}` : `/d/${pin}`
}
