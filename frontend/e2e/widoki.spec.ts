import { expect, test, type Page } from '@playwright/test'
import { STRONA, zbierajBledy } from './pomocnicze'

async function otworz(page: Page, zakladka: string) {
  await page.goto(STRONA)
  await expect(page.getByText('Rdzeń · online')).toBeVisible()
  const przycisk = page.getByRole('button', { name: new RegExp(zakladka) })
  await przycisk.click()
  await expect(przycisk).toHaveAttribute('aria-pressed', 'true')
}

test('Live: stan pusty, przykład, narzędzia agenta i błąd atrapy', async ({ page }) => {
  const bledy = zbierajBledy(page)
  await otworz(page, 'Live')
  await expect(page.getByRole('button', { name: /Live/ })).toBeEnabled()
  await expect(page.getByRole('heading', { name: 'Do czego służy Live' })).toBeVisible()

  // klik w przykład wypełnia pole zadania
  const pole = page.getByPlaceholder('Zleć zadanie na kilka kroków…')
  const przyklad = page.locator('.siec-przyklady button').first()
  const tekst = (await przyklad.textContent()) ?? ''
  expect(tekst.length).toBeGreaterThan(10)
  await przyklad.click()
  await expect(pole).toHaveValue(tekst)

  // prawy panel: pięć narzędzi, dokładnie jedno wymaga zgody
  const narzedzia = page.locator('.narzedzia-agenta')
  await expect(narzedzia.getByText('Narzędzia agenta')).toBeVisible()
  await expect(narzedzia.locator('li')).toHaveCount(5)
  await expect(narzedzia.getByText('wymaga zgody')).toHaveCount(1)

  // atrapa nie jest modelem językowym, więc backend odmawia i wpis ląduje w dzienniku
  await pole.press('Enter')
  await expect(page.locator('.dziennik')).toContainText('Agent potrzebuje modelu językowego')
  await expect(pole).toHaveValue('')
  await expect(pole).not.toHaveAttribute('readonly', /.*/)
  await expect(page.getByRole('button', { name: 'Zleć' })).toBeEnabled()
  await pole.fill('Kolejne zadanie')
  await expect(pole).toHaveValue('Kolejne zadanie')
  // błąd zadania z modelem to nie błąd strony: konsola zbiera tylko ewentualne wyjątki
  expect(bledy.filter((b) => b.startsWith('pageerror'))).toEqual([])
})

test('Dane: kafle, 30 słupków i licznik pytań po rozmowie', async ({ page }) => {
  const bledy = zbierajBledy(page)
  await otworz(page, 'Dane')
  await expect(page.locator('.kafel')).toHaveCount(4)
  await expect(page.locator('.wykres .slupek')).toHaveCount(30)

  // pytanie w Rdzeniu, potem powrót do Danych (nowe wejście w widok pobiera metryki od nowa)
  await page.getByRole('button', { name: /Rdzeń/ }).click()
  const pole = page.getByPlaceholder('Wydaj polecenie albo powiedz „Argus”…')
  await pole.fill('Jak się masz?')
  await pole.press('Enter')
  await expect(page.locator('.odp')).toContainText('Do usług', { timeout: 30_000 })
  await expect(page.locator('.podpis-rdzenia b')).toHaveText('Czuwanie')

  await page.getByRole('button', { name: /Dane/ }).click()
  const kafel = page.locator('.kafel', { hasText: 'Pytania · 7 dni' })
  await expect
    .poll(async () => Number((await kafel.locator('b').textContent())?.replace(/\s/g, '')), { timeout: 20_000 })
    .toBeGreaterThanOrEqual(1)
  await expect(page.getByText('Eksport do Power BI')).toBeVisible()
  expect(bledy.filter((b) => b.startsWith('pageerror'))).toEqual([])
})

test('Miasto: płótno 3D i dzielnice w panelu', async ({ page }) => {
  const bledy = zbierajBledy(page)
  await otworz(page, 'Miasto')
  await expect(page.locator('.miasto canvas')).toBeVisible({ timeout: 30_000 })
  const panel = page.locator('.opis-miasta')
  await expect(panel.getByText('Miasto wiedzy')).toBeVisible()
  const legenda = panel.locator('.miasto-legenda li')
  await expect(legenda).toHaveCount(3)
  for (const obszar of ['projekty', 'wiedza', 'kariera']) {
    const wiersz = legenda.filter({ hasText: obszar })
    await expect(wiersz).toHaveCount(1)
    await expect(wiersz.locator('em')).toHaveText(/^[1-9]\d*$/)
    // każda dzielnica ma też podpis na scenie (wcześniej pierwszy z nich się nie montował)
    await expect(page.locator('.miasto .miasto-etykieta', { hasText: obszar })).toHaveCount(1)
  }
  expect(bledy.filter((b) => b.startsWith('pageerror'))).toEqual([])
})

test('Dane na telefonie: bez przewijania w poziomie', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 })
  await page.goto(STRONA)
  // na wąskim ekranie chip „online” jest schowany, więc o połączeniu świadczą dane w widoku
  await page.getByRole('button', { name: /Dane/ }).click()
  await expect(page.locator('.kafel')).toHaveCount(4)
  await expect(page.locator('.wykres .slupek')).toHaveCount(30)
  const szerokosci = await page.evaluate(() => ({ dokument: document.documentElement.scrollWidth, okno: window.innerWidth }))
  expect(szerokosci.dokument).toBeLessThanOrEqual(szerokosci.okno)
})
