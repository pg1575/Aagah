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
