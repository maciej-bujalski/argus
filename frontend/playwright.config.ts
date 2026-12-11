import { mkdtempSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { defineConfig, devices } from '@playwright/test'

// Testy nie dotykają ~/.argus i nie potrzebują bibliotek ML: indeks demo ląduje w katalogu tymczasowym
// (config ładuje się też w procesach roboczych, więc zmienna środowiskowa trzyma jeden katalog)
process.env.ARGUS_KATALOG_E2E ??= mkdtempSync(join(tmpdir(), 'argus-e2e-'))
export const KATALOG_E2E = process.env.ARGUS_KATALOG_E2E

// Porty e2e są inne niż w `make dev` (8765 / 5180), żeby testy nie dotykały
// serwerów, które mam włączone podczas pracy.
const BACKEND = 8766 // backend dla testów głównych
const VITE = 5181 // Vite -> backend 8766
const BACKEND_OFFLINE = 8767 // backend uruchamia sam test offline (żeby móc go zatrzymać)
const VITE_OFFLINE = 5182 // Vite -> backend 8767

const zrzut = process.env.ZRZUT === '1'

// Bez GPU Chromium renderuje WebGL programowo (SwiftShader), pierwsza klatka trwa kilka sekund
const przegladarka = {
  ...devices['Desktop Chrome'],
  launchOptions: {
    args: ['--use-gl=angle', '--use-angle=swiftshader-webgl', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'],
  },
}

export default defineConfig({
  testDir: './e2e',
  timeout: 90_000,
  expect: { timeout: 15_000 },
  fullyParallel: false,
  workers: 1,
  reporter: 'list',
  projects: zrzut
    ? [{ name: 'zrzut', testMatch: 'zrzut.spec.ts', use: { ...przegladarka, baseURL: `http://localhost:${VITE}` } }]
    : [
        { name: 'rdzen', testMatch: 'rdzen.spec.ts', use: { ...przegladarka, baseURL: `http://localhost:${VITE}` } },
        { name: 'siec', testMatch: 'siec.spec.ts', use: { ...przegladarka, baseURL: `http://localhost:${VITE}` } },
        { name: 'widoki', testMatch: 'widoki.spec.ts', use: { ...przegladarka, baseURL: `http://localhost:${VITE}` } },
        { name: 'offline', testMatch: 'offline.spec.ts', use: { ...przegladarka, baseURL: `http://localhost:${VITE_OFFLINE}` } },
      ],
  webServer: [
    {
      command: `uv run argus --mozg atrapa --embedder hash --rozpoznawanie przegladarka --katalog ${KATALOG_E2E} --port ${BACKEND}`,
      cwd: '../backend',
      url: `http://127.0.0.1:${BACKEND}/api/zdrowie`,
      reuseExistingServer: false,
      timeout: 60_000,
    },
    {
      command: 'npx vite --bypass-lock',
      env: { ARGUS_PORT: String(BACKEND), ARGUS_VITE_PORT: String(VITE) },
      url: `http://localhost:${VITE}`,
      reuseExistingServer: false,
      timeout: 60_000,
    },
    // --bypass-lock: Vite 8 domyślnie nie pozwala na dwa serwery w jednym projekcie
    // Druga para dla testu offline: tu backend startuje test, Vite tylko przekazuje ruch
    ...(zrzut
      ? []
      : [
          {
            command: 'npx vite --bypass-lock',
            env: { ARGUS_PORT: String(BACKEND_OFFLINE), ARGUS_VITE_PORT: String(VITE_OFFLINE) },
            url: `http://localhost:${VITE_OFFLINE}`,
            reuseExistingServer: false,
            timeout: 60_000,
          },
        ]),
  ],
})
