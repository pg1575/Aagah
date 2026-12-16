import type { Key } from './strings'

export const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

export function weekLabel(i: number): string {
  const d = new Date(Date.UTC(2001, 0, 1 + 7 * i))
  return `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]}`
}

export function weekIndex(date: Date): number {
  const start = Date.UTC(date.getFullYear(), 0, 1)
  let doy = Math.floor((Date.UTC(date.getFullYear(), date.getMonth(), date.getDate()) - start) / 86400000) + 1
  const y = date.getFullYear()
  const leap = (y % 4 === 0 && y % 100 !== 0) || y % 400 === 0
  if (leap && date.getMonth() > 1) doy -= 1
  return Math.min(Math.floor((doy - 1) / 7), 51)
}

export function fmtDate(iso: string, opts: Intl.DateTimeFormatOptions = { day: 'numeric', month: 'short' }): string {
  const d = new Date(iso.length === 10 ? iso + 'T00:00:00' : iso)
  return d.toLocaleDateString('en-IN', opts)
}

// Trip, warning and forecast times are India times: always show them in IST, wherever the viewer is
// (family abroad open shared links too).
export const IST = 'Asia/Kolkata'

export function fmtDateTime(iso: string): string {
  return new Date(iso).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit', timeZone: IST })
}

export function fmtTime(iso: string): string {
  return new Date(iso).toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit', timeZone: IST })
}

export function fmtRange(a: string, b: string): string {
  const sameYear = a.slice(0, 4) === b.slice(0, 4)
  return `${fmtDate(a)} to ${fmtDate(b, { day: 'numeric', month: 'short', year: sameYear ? undefined : 'numeric' })}`
}

export function metres(m: number | null | undefined): string {
  if (m == null) return ''
  return `${Math.round(m / 10) * 10 >= 1000 ? (Math.round(m / 10) * 10).toLocaleString('en-IN') : Math.round(m)} m`
}

export function todayISO(offsetDays = 0): string {
  const d = new Date()
  d.setDate(d.getDate() + offsetDays)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

export const KIND_LABEL: Record<string, string> = {
  nature: 'Nature', heritage: 'Heritage', spiritual: 'Temples and shrines', museum: 'Museum',
  garden: 'Garden or park', destination: 'Town',
}

export const HELP_LABEL: Record<string, string> = {
  hospital: 'Hospital', clinic: 'Clinic', pharmacy: 'Pharmacy', police: 'Police', fire: 'Fire station', rail: 'Railway station', airport: 'Airport', bus: 'Bus station',
  fuel: 'Fuel', toilets: 'Toilets', charging: 'EV charging',
}

// Translated labels: KIND_LABEL and HELP_LABEL say which kinds exist; the words come from strings.ts.
export type TFn = (k: Key, vars?: Record<string, string | number>) => string
export const kindLabel = (t: TFn, k: string): string => (k in KIND_LABEL ? t(`kind_${k}` as Key) : k)
export const helpLabel = (t: TFn, k: string): string => (k in HELP_LABEL ? t(`help_${k}` as Key) : k)
