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
export interface HelpPoint { id: number; kind: string; name: string; lat: number; lon: number; district: string; state: string; distance_km: number }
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
  /** CAP message type and Aagah's colour group; the official severity above is never changed */
  msg_type?: string; level?: 'high' | 'medium' | 'low' | 'unknown'; cap_id?: string; references?: string[]
  /** lifecycle, present on warnings from the alert log */
  status?: AlertStatus; replaced_by?: string | null; replaced_how?: string | null; first_seen?: string | null
  last_seen?: string | null; bbox?: number[] | null
}
export type AlertStatus = 'active' | 'updated' | 'cancelled' | 'expired' | 'exercise'
export interface AlertHistory {
  total: number; items: Alert[]; days: number; updated: number
  facets: { status: Record<string, number>; severity: Record<string, number>; event: Record<string, number>; sender: Record<string, number> }
}
export interface AlertDetail extends Alert {
  chain: { id: string; msg_type: string; severity: string; headline: string; sent: string | null; status: AlertStatus; relation: 'earlier' | 'later' }[]
  source: string; source_url: string | null
}
export interface DataSource {
  key: string; name: string; used_for: string; licence: string; url: string; official: boolean
  status: 'ok' | 'degraded' | 'down' | 'not_checked'; requests_ok: number; requests_failed: number
  last_ok: number | null; last_error: string | null; last_error_at: number | null
}
export interface SearchHit { kind: 'pin' | 'district' | 'town' | 'place'; label: string; sub: string; ref: string }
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
  signals: Signals; months: MonthRow[]; best_months: string[]; climate: Weeks; forecast: ForecastDay[]; forecast_source: string | null; forecast_fetched?: string | null
  alerts: Alert[]; route: RouteInfo | null; days: Day[]; packing: { group: string; text: string }[]
  kit: { items: KitItemOut[]; advice: string[] }; places_considered: number
}
export interface PlanRequest {
  destination: string; origin?: string | null; start: string; days: number; adults: number; children: number
  seniors: number; mode: 'road' | 'train' | 'flight'; interests: string[]; pace: 'relaxed' | 'balanced' | 'packed'
  max_altitude_m?: number | null
}
export interface TripSummary {
  id: number; title: string; start: string; end: string; shared: boolean; share_token: string | null
  share_expires?: string | null; share_views?: number; share_last_viewed?: string | null
  level: string; flags: string[]; destination: Spot; updated: string | null
}
export interface Trip extends TripSummary { plan: Plan; alerts: { id: string; headline: string; severity: string; created: string }[] }
export interface User { id: number; email: string | null; phone: string | null; name: string | null; language: string; role?: 'admin' | 'moderator' | null }
export interface TravellerReport {
  id: number; kind: string; kind_label: string; text: string; lat: number; lon: number; place: string; created: string; expires: string
  status: 'pending' | 'approved' | 'rejected' | 'resolved'; official: false; label: string; distance_km?: number; reason?: string; expired?: boolean
}
export interface Contact { id: number; name: string; phone: string | null; email: string | null }
export interface CheckIn {
  id: number; trip_id: number | null; note: string; due: string; status: 'open' | 'reminded' | 'done' | 'alerted' | 'cancelled'
  lat: number | null; lon: number | null; closed: string | null; contacts_told_after?: string; reminded_at?: string | null; alerted_at?: string | null
  contacts_emailed?: number | null; contacts_attempted?: number | null
}
export interface SentMessage { id: number; created: string; channel: string; purpose: string; to: string; status: 'sent' | 'accepted' | 'failed' | 'not_sent' | 'no_device'; detail: string }
