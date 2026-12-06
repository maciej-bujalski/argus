import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// Porty z env: testy e2e startują własne serwery i nie ruszają tych z `make dev`
const portBackendu = process.env.ARGUS_PORT ?? '8765'
const portVite = Number(process.env.ARGUS_VITE_PORT ?? 5180)

export default defineConfig({
  plugins: [react()],
  // Testy Playwrighta (e2e) uruchamia osobno `npx playwright test`
  test: { exclude: ['e2e/**', 'node_modules/**'] },
  server: {
    port: portVite,
    strictPort: true,
    proxy: {
      '/api': `http://127.0.0.1:${portBackendu}`,
      '/ws': { target: `ws://127.0.0.1:${portBackendu}`, ws: true },
    },
  },
})
