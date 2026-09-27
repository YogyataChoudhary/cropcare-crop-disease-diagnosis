import { fileURLToPath } from 'node:url'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

const sharedDir = fileURLToPath(new URL('../shared', import.meta.url))

// API prefixes proxied to FastAPI in development (TDD 11), so no CORS is needed.
const apiPrefixes = [
  '/auth', '/me', '/taxonomy', '/regions', '/plots', '/diagnoses', '/review-queue',
  '/reviews', '/stats', '/model', '/kb', '/files', '/health',
]

export default defineConfig({
  base: '/portal/',
  plugins: [react()],
  resolve: {
    alias: { '@shared': sharedDir },
  },
  server: {
    fs: { allow: ['.', sharedDir] },
    proxy: Object.fromEntries(apiPrefixes.map((p) => [p, 'http://localhost:8000'])),
  },
})
