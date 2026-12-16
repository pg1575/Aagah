/// <reference lib="webworker" />
// Service worker: offline app shell, offline trip packs, map tiles you have seen, and warning notifications.
import { clientsClaim } from 'workbox-core'
import { precacheAndRoute, createHandlerBoundToURL, cleanupOutdatedCaches } from 'workbox-precaching'
import { NavigationRoute, registerRoute } from 'workbox-routing'
import { CacheFirst, NetworkFirst, StaleWhileRevalidate } from 'workbox-strategies'
import { ExpirationPlugin } from 'workbox-expiration'
import { CacheableResponsePlugin } from 'workbox-cacheable-response'

declare const self: ServiceWorkerGlobalScope & { __WB_MANIFEST: Array<{ url: string; revision: string | null }> }

// A new build takes over at once instead of waiting for every Aagah tab to close; the page reloads into it.
self.skipWaiting()
clientsClaim()
cleanupOutdatedCaches()
precacheAndRoute(self.__WB_MANIFEST)
registerRoute(new NavigationRoute(createHandlerBoundToURL('/index.html'), { denylist: [/^\/api\//] }))

registerRoute(({ url }) => url.pathname.startsWith('/data/'),
  new CacheFirst({ cacheName: 'aagah-data', plugins: [new ExpirationPlugin({ maxEntries: 20 })] }))

// Trip data, destinations and emergency info: network first, cached copy when offline.
registerRoute(({ url, request }) => request.method === 'GET' &&
  /^\/api\/(trips|shared|destination|place|emergency|help-near|forecast|alerts|contacts|me)/.test(url.pathname),
  new NetworkFirst({ cacheName: 'aagah-api', networkTimeoutSeconds: 6,
    plugins: [new CacheableResponsePlugin({ statuses: [200] }), new ExpirationPlugin({ maxEntries: 300, maxAgeSeconds: 30 * 86400 })] }))

// Map tiles and styles you have looked at stay available offline.
registerRoute(({ url }) => url.hostname.endsWith('openfreemap.org'),
  new StaleWhileRevalidate({ cacheName: 'aagah-tiles',
    plugins: [new CacheableResponsePlugin({ statuses: [0, 200] }), new ExpirationPlugin({ maxEntries: 3000, maxAgeSeconds: 60 * 86400 })] }))

self.addEventListener('message', (event) => {
  const msg = event.data
  if (msg && msg.type === 'cache-urls' && Array.isArray(msg.urls)) {
    event.waitUntil((async () => {
      const cache = await caches.open(msg.cache || 'aagah-api')
      let ok = 0
      for (const u of msg.urls as string[]) {
        try {
          const res = await fetch(u, { credentials: 'include' })
          if (res.ok) { await cache.put(u, res.clone()); ok++ }
        } catch { /* offline: skip */ }
      }
      event.source?.postMessage({ type: 'cache-done', ok, total: msg.urls.length, id: msg.id })
    })())
  }
})

self.addEventListener('push', (event) => {
  let data: { title?: string; body?: string; url?: string } = {}
  try { data = event.data ? event.data.json() : {} } catch { data = { body: event.data?.text() } }
  event.waitUntil(self.registration.showNotification(data.title || 'Aagah', {
    body: data.body || '', icon: '/icons/icon-192.png', badge: '/icons/icon-192.png', data: { url: data.url || '/' },
  }))
})

self.addEventListener('notificationclick', (event) => {
  event.notification.close()
  const url = (event.notification.data && event.notification.data.url) || '/'
  event.waitUntil((async () => {
    const all = await self.clients.matchAll({ type: 'window', includeUncontrolled: true })
    for (const c of all) { if ('focus' in c) { await (c as WindowClient).navigate(url); return (c as WindowClient).focus() } }
    return self.clients.openWindow(url)
  })())
})
