// MapLibre map. India's outline comes from Census district boundaries; OpenStreetMap's own national boundary
// lines are hidden so the map does not show a boundary that differs from India's official one.
import { useEffect, useRef, useState } from 'react'
import 'maplibre-gl/dist/maplibre-gl.css'
import type { Map as MLMap, GeoJSONSource } from 'maplibre-gl'
import { useApp } from '../lib/app'

export interface MapPoint { lat: number; lon: number; label: string; kind?: 'dest' | 'place' | 'help' | 'stop' }

// OpenFreeMap styles and our own layer colours for each theme
const LOOK = {
  light: { style: 'https://tiles.openfreemap.org/styles/liberty', outline: '#5c6f68', accent: '#0f5b3a', casing: '#ffffff', text: '#1b2420', halo: '#ffffff', place: '#1b64be', help: '#b3261e' },
  dark: { style: 'https://tiles.openfreemap.org/styles/dark', outline: '#8aa39b', accent: '#3fbf7f', casing: '#06131a', text: '#e8f1ee', halo: '#06131a', place: '#64aef0', help: '#ff8f86' },
}

export interface MapSegment { line: number[][]; level: string }

export function MapView({ center, points = [], route, boundary, zoom = 9, height = 360, segments }: {
  center: { lat: number; lon: number }; points?: MapPoint[]; route?: number[][] | null; boundary?: GeoJSON.Feature | null
  /** stretches of the route coloured by risk level */
  segments?: MapSegment[]
  zoom?: number; height?: number
}) {
  const ref = useRef<HTMLDivElement>(null)
  const mapRef = useRef<MLMap | null>(null)
  const { lite, theme } = useApp()
  const look = LOOK[theme]
  const [show, setShow] = useState(!lite)
  const [error, setError] = useState(false)

  useEffect(() => {
    if (!show || !ref.current) return
    let map: MLMap | null = null
    let cancelled = false
    import('maplibre-gl').then(({ default: maplibregl }) => {
      if (cancelled || !ref.current) return
      try {
        map = new maplibregl.Map({
          container: ref.current, style: look.style,
          center: [center.lon, center.lat], zoom, attributionControl: { compact: true }, cooperativeGestures: true,
        })
      } catch { setError(true); return }
      mapRef.current = map
      map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right')
      map.on('error', () => undefined)
      map.on('load', async () => {
        if (!map) return
        for (const layer of map.getStyle().layers ?? []) {
          if (/boundary/.test(layer.id) && /(2|country|admin_level_2|disputed)/.test(layer.id)) map.setLayoutProperty(layer.id, 'visibility', 'none')
        }
        try {
          const outline = await fetch('/data/india-outline.geojson').then((r) => r.json())
          map.addSource('india', { type: 'geojson', data: outline })
          map.addLayer({ id: 'india-line', type: 'line', source: 'india', paint: { 'line-color': look.outline, 'line-width': 1.2 } })
        } catch { /* offline */ }
        if (boundary) {
          map.addSource('district', { type: 'geojson', data: boundary })
          map.addLayer({ id: 'district-fill', type: 'fill', source: 'district', paint: { 'fill-color': look.accent, 'fill-opacity': theme === 'dark' ? 0.1 : 0.06 } })
          map.addLayer({ id: 'district-line', type: 'line', source: 'district', paint: { 'line-color': look.accent, 'line-width': 2, 'line-dasharray': [2, 1] } })
        }
        if (route && route.length > 1) {
          map.addSource('route', { type: 'geojson', data: { type: 'Feature', properties: {}, geometry: { type: 'LineString', coordinates: route } } })
          map.addLayer({ id: 'route-case', type: 'line', source: 'route', paint: { 'line-color': look.casing, 'line-width': 7 } })
          map.addLayer({ id: 'route-line', type: 'line', source: 'route', paint: { 'line-color': look.accent, 'line-width': 4 } })
          const b = new maplibregl.LngLatBounds()
          route.forEach((c) => b.extend(c as [number, number]))
          map.fitBounds(b, { padding: 40, duration: 0 })
        }
        if (segments && segments.length) {
          map.addSource('segs', { type: 'geojson', data: { type: 'FeatureCollection', features: segments.map((g) => ({
            type: 'Feature', properties: { level: g.level }, geometry: { type: 'LineString', coordinates: g.line } })) } })
          map.addLayer({ id: 'segs-case', type: 'line', source: 'segs', paint: { 'line-color': look.casing, 'line-width': 8 } })
          map.addLayer({ id: 'segs-line', type: 'line', source: 'segs', paint: { 'line-width': 5,
            'line-color': ['match', ['get', 'level'], 'high', look.help, 'medium', '#e8a317', look.accent] } })
          if (!route) {
            const b = new maplibregl.LngLatBounds()
            segments.forEach((g) => g.line.forEach((c) => b.extend(c as [number, number])))
            map.fitBounds(b, { padding: 40, duration: 0 })
          }
        }
        map.addSource('pts', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } })
        map.addLayer({ id: 'pts', type: 'circle', source: 'pts', paint: {
          'circle-radius': ['match', ['get', 'kind'], 'dest', 9, 'stop', 7, 5],
          'circle-color': ['match', ['get', 'kind'], 'dest', '#e8a317', 'help', look.help, 'stop', look.accent, look.place],
          'circle-stroke-color': look.casing, 'circle-stroke-width': 2 } })
        map.addLayer({ id: 'pts-label', type: 'symbol', source: 'pts', layout: { 'text-field': ['get', 'label'], 'text-font': ['Noto Sans Regular'], 'text-size': 12, 'text-offset': [0, 1.2], 'text-anchor': 'top', 'text-optional': true },
          paint: { 'text-color': look.text, 'text-halo-color': look.halo, 'text-halo-width': 1.5 } })
        setPoints(map, points)
      })
    }).catch(() => setError(true))
    return () => { cancelled = true; map?.remove(); mapRef.current = null }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [show, center.lat, center.lon, route, boundary, theme, segments])

  useEffect(() => { if (mapRef.current?.isStyleLoaded()) setPoints(mapRef.current, points) }, [points])

  return (
    <div className="mapbox" style={{ height }}>
      {!show && <div className="loadmap"><button className="btn" onClick={() => setShow(true)}>Show map</button></div>}
      {error && <div className="loadmap"><p className="muted">The map could not load.</p></div>}
      <div ref={ref} style={{ position: 'absolute', inset: 0 }} />
    </div>
  )
}

function setPoints(map: MLMap, points: MapPoint[]) {
  const src = map.getSource('pts') as GeoJSONSource | undefined
  src?.setData({ type: 'FeatureCollection', features: points.map((p) => ({ type: 'Feature', properties: { label: p.label, kind: p.kind ?? 'place' }, geometry: { type: 'Point', coordinates: [p.lon, p.lat] } })) })
}
