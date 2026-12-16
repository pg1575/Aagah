// Ask the service worker to store a set of pages and API answers for offline use.
export function cacheUrls(urls: string[]): Promise<{ ok: number; total: number } | null> {
  const sw = navigator.serviceWorker?.controller
  if (!sw) return Promise.resolve(null)
  const id = Math.random().toString(36).slice(2)
  return new Promise((resolve) => {
    const timer = window.setTimeout(() => { navigator.serviceWorker.removeEventListener('message', onMsg); resolve(null) }, 20000)
    function onMsg(e: MessageEvent) {
      if (e.data?.type === 'cache-done' && e.data.id === id) {
        window.clearTimeout(timer)
        navigator.serviceWorker.removeEventListener('message', onMsg)
        resolve({ ok: e.data.ok, total: e.data.total })
      }
    }
    navigator.serviceWorker.addEventListener('message', onMsg)
    sw.postMessage({ type: 'cache-urls', urls, id })
  })
}

export async function subscribePush(): Promise<'ok' | 'denied' | 'unsupported'> {
  if (!('serviceWorker' in navigator) || !('PushManager' in window) || !('Notification' in window)) return 'unsupported'
  const perm = await Notification.requestPermission()
  if (perm !== 'granted') return 'denied'
  const reg = await navigator.serviceWorker.ready
  const { key } = await fetch('/api/push/key').then((r) => r.json())
  const raw = atob(key.replace(/-/g, '+').replace(/_/g, '/') + '='.repeat((4 - (key.length % 4)) % 4))
  const appKey = Uint8Array.from(raw, (c) => c.charCodeAt(0))
  const sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: appKey })
  const json = sub.toJSON()
  const res = await fetch('/api/push/subscribe', { method: 'POST', credentials: 'include', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ endpoint: json.endpoint, keys: json.keys }) })
  return res.ok ? 'ok' : 'unsupported'
}

// "I'm OK" check-ins pressed without a connection are kept here with the time they were pressed, and sent as soon
// as the phone is back online (on the 'online' event, on app start, or when the app comes back to the screen).
// The server keeps the real time. If contacts were already told before the send gets through, they then get the
// "has checked in" email, so the queue can only reduce worry, never hide a missed check-in.
const QUEUE = 'aagah.checkin-queue'
type Queued = { id: number; at: string }

function readQueue(): Queued[] {
  try { return JSON.parse(localStorage.getItem(QUEUE) || '[]') } catch { return [] }
}
function writeQueue(q: Queued[]) {
  try { localStorage.setItem(QUEUE, JSON.stringify(q)) } catch { /* storage full or blocked: nothing more we can do */ }
}
export function queuedCheckins(): Queued[] { return readQueue() }

/** Send "I'm OK" now; if there is no connection, keep it to send later. Returns 'sent' or 'queued'. */
export async function checkInDone(id: number): Promise<'sent' | 'queued'> {
  const at = new Date().toISOString()
  try {
    const r = await fetch(`/api/checkins/${id}/done`, { method: 'POST', credentials: 'include',
      headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ at }) })
    if (r.ok || r.status === 404) return 'sent'          // 404: already gone, nothing to retry
    throw new Error(String(r.status))
  } catch {
    writeQueue([...readQueue().filter((q) => q.id !== id), { id, at }])
    return 'queued'
  }
}

let flushing = false
export async function flushCheckins(): Promise<number> {
  if (flushing || !navigator.onLine) return 0
  flushing = true
  let sent = 0
  try {
    for (const q of readQueue()) {
      try {
        const r = await fetch(`/api/checkins/${q.id}/done`, { method: 'POST', credentials: 'include',
          headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ at: q.at }) })
        if (r.ok || r.status === 404 || r.status === 401) {   // 401: signed out; the check-in cannot be closed from here
          writeQueue(readQueue().filter((x) => x.id !== q.id))
          if (r.ok) sent++
        }
      } catch { break }                                      // still offline
    }
  } finally { flushing = false }
  return sent
}

export function startCheckinSync() {
  window.addEventListener('online', () => { void flushCheckins() })
  document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') void flushCheckins() })
  void flushCheckins()
}
