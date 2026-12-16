// Typed client for the Aagah API (same origin).

export class ApiError extends Error {
  status: number
  code?: string
  body: any
  constructor(status: number, message: string, body: any) {
    super(message)
    this.status = status
    this.body = body
    this.code = body?.code
  }
}

export async function api<T = any>(path: string, init: RequestInit & { json?: unknown } = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json', ...(init.headers as Record<string, string> || {}) }
  let body = init.body
  if (init.json !== undefined) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(init.json)
  }
  const res = await fetch(path, { ...init, headers, body, credentials: 'include' })
  const text = await res.text()
  let data: any = null
  try { data = text ? JSON.parse(text) : null } catch { data = { message: text } }
  if (!res.ok) {
    const msg = (data && (data.message || (typeof data.detail === 'string' ? data.detail : data.detail?.message))) ||
      `Request failed (${res.status})`
    throw new ApiError(res.status, msg, data?.detail && typeof data.detail === 'object' ? data.detail : data)
  }
  return data as T
}

export interface Spot {
  pin: string; name: string; district: string; state: string; lat: number; lon: number
  cell: number; elevation: number | null; place_id?: string | null
}
export interface Weeks { rainy: number[]; heavy: number[]; hot: number[]; cold: number[] }
export interface MonthRow { month: string; rain: number; heavy: number; hot: number; cold: number; score: number; label: string }
export interface Place {
  id: string; kind: string; name: string; name_hi?: string | null; description?: string | null; lat: number; lon: number
  sitelinks: number; heritage?: string; image?: string | null; state: string; district: string; cell: number
  elevation?: number | null; score: number; distance_km?: number; comfort?: number; best_months?: string[]
}
export interface HelpPoint {
  id: number; kind: string; name: string; lat: number; lon: number; district?: string; state?: string; distance_km: number
  name_hi?: string; address?: string; hours?: string; operator?: string; speciality?: string; osm_url?: string; source?: string; verified?: boolean
}
export interface FacilityLive {
  available: boolean; found?: boolean; name?: string; phone?: string | null; phone_intl?: string | null; address?: string
  open_now?: boolean | null; hours?: string[] | null; status?: string; maps_url: string; source?: string; checked?: string; note?: string
}
export interface DestinationData {
  spot: Spot; offices: string[]; climate: Weeks; week_labels: string[]; months: MonthRow[]; best_months: string[]
  places: Place[]; help: HelpPoint[]; place?: Place
}
export interface ForecastDay {
  date: string; code: number; label: string; tmax: number; tmin: number; rain_mm: number; rain_chance: number | null
  gust_kmh: number | null; uv: number | null; flags: string[]
}
export interface Forecast { source: string; fetched: string; days: ForecastDay[] }
export interface Alert {
  id: string; event: string; severity: string; urgency: string; certainty: string; headline: string; description: string
  instruction: string; sender: string; area: string; effective: string | null; expires: string | null; sent: string | null
  language: string; polygons?: number[][][]
  msg_type?: string; category?: string; retrieved?: string; cancelled?: string | null; has_geometry?: boolean
  official_severity?: string; source?: string
}
export interface AlertsResponse {
  alerts: Alert[]; total: number; updated: number; stale: boolean; source_status: string; last_error: string | null; source: string
}
export type Severity = 'info' | 'low' | 'moderate' | 'high' | 'severe'
export interface Finding {
  kind: string; severity: Severity; title: string; detail: string; source: string; source_kind: string
  confidence?: string; where?: string; when?: string; segment?: number; official_severity?: string; alert_id?: string; advice?: string
}
export interface RiskSummary { overall: Severity; trip_level: 'low' | 'medium' | 'high'; counts: Record<Severity, number>; findings: Finding[]; limitations: Finding[] }
export interface Waypoint {
  n: number; name: string; district: string; state: string; pin: string; lat: number; lon: number; km: number; eta: string
  elevation: number | null; hill: boolean
  weather: { kind: 'forecast' | 'typical'; label?: string | null; temp_c?: number | null; rain_mm_h?: number | null; visibility_m?: number | null
    gust_kmh?: number | null; rainy_pct?: number; heavy_pct?: number; source: string; fetched?: string } | null
  hospital: HelpPoint | null; fuel?: HelpPoint | null
}
export interface JourneyRoute {
  index: number; distance_km: number; drive_h: number; total_h: number; arrive: string; hill_km: number; coordinates: number[][]
  waypoints: Waypoint[]; risk: RiskSummary; alerts: Alert[]; labels: string[]; recommended: boolean; why: string
}
export interface Journey {
  origin: Spot; destination: Spot; depart: string; vehicle: string; routes: JourneyRoute[]; recommended: number; generated: string
  road_status: { checked: boolean; note: string }; warnings_freshness: { stale: boolean; updated: number }; sources: string[]
}
export interface SearchHit { kind: 'pin' | 'district' | 'town' | 'place' | 'state'; label: string; sub: string; ref: string; fuzzy?: boolean }
export interface Signals {
  weeks: number[]; values: Record<string, number>; week_labels: Record<string, string>; flags: string[]
  notes: { kind: string; text: string }[]; level: 'low' | 'medium' | 'high'; elevation: number | null
  top_altitude: number | null; people: number; days: number; start: string; adults: number; children: number; seniors: number
}
export interface Stop { id: string; name: string; kind: string; kind_label: string; description?: string | null; lat: number; lon: number; distance_km: number; heritage: string }
export interface Day { day: number; date: string; title: string; stops: Stop[]; notes: string[]; kind: 'explore' | 'travel' | 'rest' }
export interface RouteInfo {
  distance_km: number; duration_h: number; coordinates: number[][]; hill_km: number; wet_km: number; notes: string[]
  alerts: Alert[]; samples: { lat: number; lon: number; elevation: number | null; rainy: number; heavy: number; hill: boolean }[]
  source: string
}
export interface KitItemOut { key: string; name: string; why: string; group: string; quantity: number; caution?: string | null; default_on: boolean }
export interface Plan {
  version: number; request: PlanRequest; destination: Spot; origin: Spot | null; start: string; end: string
  signals: Signals; months: MonthRow[]; best_months: string[]; climate: Weeks; forecast: ForecastDay[]; forecast_source: string | null
  alerts: Alert[]; route: RouteInfo | null; journey?: Journey | null; risk?: RiskSummary; days: Day[]; packing: { group: string; text: string }[]
  kit: { items: KitItemOut[]; advice: string[] }; places_considered: number
}
export interface PlanRequest {
  destination: string; origin?: string | null; start: string; days: number; adults: number; children: number
  seniors: number; mode: 'road' | 'train' | 'flight'; interests: string[]; pace: 'relaxed' | 'balanced' | 'packed'
  max_altitude_m?: number | null; vehicle?: 'car' | 'motorcycle'; depart_hour?: number | null
}
export interface TripSummary {
  id: number; title: string; start: string; end: string; shared: boolean; share_token: string | null
  level: string; flags: string[]; destination: Spot; updated: string | null; share_expires?: string | null; versions?: number
}
export interface Trip extends TripSummary {
  proposal?: { plan: Plan; changes: string[]; made: string } | null; changes?: string[]
  plan: Plan; alerts: { id: string; headline: string; severity: string; created: string }[] }
export interface User { id: number; email: string | null; phone: string | null; name: string | null; language: string }
export interface Contact { id: number; name: string; phone: string | null; email: string | null }
export interface CheckIn {
  id: number; trip_id: number | null; note: string; due: string; status: 'open' | 'due' | 'alerted' | 'done' | 'cancelled'
  lat: number | null; lon: number | null; closed: string | null; grace_minutes: number; escalate_at: string; reminded: string | null; escalated: string | null
}
export interface ImageMeta {
  url: string; hero: string; width: number; height: number; page: string; licence: string; licence_url: string | null
  artist: string; credit: string; source: string
}
