import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { type ChildProcess, spawn } from 'node:child_process'
import { expect, test } from '@playwright/test'
import { STRONA, zbierajBledy } from './pomocnicze'

// Ten sam port co w playwright.config.ts (BACKEND_OFFLINE): Vite na 5182 kieruje tu ruch
const PORT = 8767

function uruchomBackend(): ChildProcess {
  // detached: własna grupa procesów, żeby zabić też dziecko uv (czyli właściwy python)
  return spawn('uv', ['run', 'argus', '--mozg', 'atrapa', '--embedder', 'hash', '--katalog', join(process.env.ARGUS_KATALOG_E2E ?? tmpdir(), 'offline'), '--port', String(PORT)], {
    cwd: '../backend',
    stdio: 'ignore',
    detached: true,
  })
}

function zabij(proces: ChildProcess | undefined) {
  if (proces?.pid) {
    try {
      // SIGKILL: uvicorn po SIGTERM czeka na zamknięcie otwartych gniazd, a my chcemy symulować awarię
      process.kill(-proces.pid, 'SIGKILL')
    } catch {
      // już zakończony
    }
  }
}

async function czekajNaBackend() {
  await expect
    .poll(
      async () => {
        try {
          return (await fetch(`http://127.0.0.1:${PORT}/api/zdrowie`)).ok
        } catch {
          return false
        }
      },
      { timeout: 30_000 },
    )
    .toBe(true)
}

test('offline: zatrzymanie backendu pokazuje offline, restart przywraca online', async ({ page }) => {
  let backend = uruchomBackend()
  try {
    await czekajNaBackend()
    await page.goto(STRONA)
    await expect(page.getByText('Rdzeń · online')).toBeVisible()

    zabij(backend)
    await expect(page.getByText('Rdzeń · offline')).toBeVisible({ timeout: 10_000 })

    // Frontend łączy się ponownie co 2 s, więc po restarcie wraca sam
    backend = uruchomBackend()
    await czekajNaBackend()
    await expect(page.getByText('Rdzeń · online')).toBeVisible({ timeout: 10_000 })
    await expect(page.locator('.podpis-rdzenia b')).toHaveText('Czuwanie')
  } finally {
    zabij(backend)
  }
})

test('offline: widok Sieć mówi, że rdzeń jest offline, i nie pyta o graf', async ({ page }) => {
  // Backend nie działa od początku (Vite na 5182 kieruje ruch w próżnię)
  const bledy = zbierajBledy(page)
  const zapytania: string[] = []
  page.on('request', (r) => {
    if (r.url().includes('/api/graf')) zapytania.push(r.url())
  })
  await page.goto(STRONA)
  await expect(page.getByText('Rdzeń · offline')).toBeVisible({ timeout: 10_000 })
  await page.getByRole('button', { name: /Sieć/ }).click()
  await expect(page.getByText('Rdzeń offline: sieć pojawi się po połączeniu')).toBeVisible()
  await expect(page.getByText('Wczytuję sieć wiedzy…')).toHaveCount(0)
  expect(zapytania).toEqual([])
  expect(bledy.filter((b) => b.includes('/api/graf') || b.startsWith('pageerror'))).toEqual([])
})
