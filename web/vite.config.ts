import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { VitePWA } from 'vite-plugin-pwa'
import { execSync } from 'node:child_process'

// Which commit this build came from, shown in the footer so you can tell an old build from a new one.
let commit = process.env.AAGAH_COMMIT || 'dev'
if (!process.env.AAGAH_COMMIT) try { commit = execSync('git rev-parse --short HEAD', { stdio: ['ignore', 'pipe', 'ignore'] }).toString().trim() } catch { /* not a git checkout */ }
const built = new Date().toISOString().slice(0, 16).replace('T', ' ')

export default defineConfig({
  define: { __AAGAH_BUILD__: JSON.stringify(`${commit} · built ${built} UTC`) },
  plugins: [
    react(),
    VitePWA({
      registerType: 'autoUpdate',
      strategies: 'injectManifest',
      srcDir: 'src',
      filename: 'sw.ts',
      injectManifest: { globPatterns: ['**/*.{js,css,html,woff2,png,svg,webmanifest}'], maximumFileSizeToCacheInBytes: 4_000_000 },
      manifest: {
        name: 'Aagah: travel India forewarned',
        short_name: 'Aagah',
        description: 'Safety-first trip planning for every PIN code in India: weather risk, live warnings, itineraries, SOS and check-ins.',
        lang: 'en-IN',
        start_url: '/',
        display: 'standalone',
        background_color: '#06131a',
        theme_color: '#0f5b3a',
        icons: [
          { src: '/icons/icon-192.png', sizes: '192x192', type: 'image/png' },
          { src: '/icons/icon-512.png', sizes: '512x512', type: 'image/png' },
          { src: '/icons/icon-maskable-512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
        ],
        shortcuts: [
          { name: 'SOS', url: '/sos', icons: [{ src: '/icons/icon-192.png', sizes: '192x192' }] },
          { name: 'My trips', url: '/trips', icons: [{ src: '/icons/icon-192.png', sizes: '192x192' }] },
        ],
      },
      devOptions: { enabled: false },
    }),
  ],
  server: { port: 5173, proxy: { '/api': 'http://127.0.0.1:8000' } },
  build: { chunkSizeWarningLimit: 1400, sourcemap: false },
})
