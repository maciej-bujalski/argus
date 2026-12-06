import { expect, test } from '@playwright/test'
import { STRONA } from './pomocnicze'

// Uruchamiany na żądanie: npm run zrzut (domyślnie `npx playwright test` go pomija)
test('zrzut ekranu do README', async ({ page }) => {
  test.setTimeout(180_000)
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.goto(STRONA)
  await expect(page.locator('.etykieta')).toHaveCount(7, { timeout: 30_000 })
  const pole = page.getByPlaceholder('Wydaj polecenie albo powiedz „Argus”…')
  await pole.fill('Co nowego w rowerach miejskich?')
  await pole.press('Enter')
  await expect(page.locator('.odp')).toContainText('Wszystkie systemy działają w normie.', { timeout: 40_000 })
  await page.waitForTimeout(1500) // ułożenie się fokusu i kamery
  await page.screenshot({ path: '../docs/rdzen.png', timeout: 170_000 })
})
