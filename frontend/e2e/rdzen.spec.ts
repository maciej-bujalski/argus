import { expect, test } from '@playwright/test'
import { STRONA, zbierajBledy } from './pomocnicze'

// Pierwsza odpowiedź atrapy (backend/argus/mozg.py: ODPOWIEDZI_ATRAPY)
const ODPOWIEDZ_ATRAPY = 'Do usług, sir. Wszystkie systemy działają w normie.'

test('strona się renderuje', async ({ page }) => {
  const bledy = zbierajBledy(page)
  await page.goto(STRONA)
  await expect(page).toHaveTitle(/^A\.R\.G\.U\.S/)
  await expect(page.locator('.scena canvas')).toBeVisible()
  await expect(page.getByText('Rdzeń · online')).toBeVisible()
  // Etykiety węzłów pojawiają się po pierwszej klatce sceny
  await expect(page.locator('.etykieta')).toHaveCount(7, { timeout: 30_000 })
  await expect(page.getByText('4 obsz.')).toBeVisible()
  expect(bledy).toEqual([])
})

test('rozmowa z atrapą', async ({ page }) => {
  await page.goto(STRONA)
  await expect(page.getByText('Rdzeń · online')).toBeVisible()
  const pole = page.getByPlaceholder('Wydaj polecenie albo powiedz „Argus”…')
  await pole.fill('Jak się masz?')
  await pole.press('Enter')
  // Tekst zaczyna się pojawiać w ciągu 5 s od Enter...
  await expect(page.locator('.odp')).toContainText('Do usług', { timeout: 5_000 })
  // ...a efekt maszyny do pisania dopisuje resztę. Bez GPU (WebGL programowo) główny wątek jest
  // zajęty sceną i pisanie zwalnia, stąd dłuższy limit na całość.
  await expect(page.locator('.odp')).toContainText(ODPOWIEDZ_ATRAPY, { timeout: 30_000 })
  await expect(page.locator('.podpis-rdzenia b')).toHaveText('Czuwanie')
})

test('etykiety węzłów są widoczne', async ({ page }) => {
  for (const [szer, wys] of [[1280, 800], [1440, 900]]) {
    await page.setViewportSize({ width: szer, height: wys })
    await page.goto(STRONA)
    await expect(page.locator('.etykieta')).toHaveCount(7, { timeout: 30_000 })
    for (const et of await page.locator('.etykieta').all()) await expect(et).toBeVisible()

    const kolizje = await page.evaluate(() => {
      const prostokat = (e: Element) => e.getBoundingClientRect()
      const przeszkody = [
        ['pasek', '.pasek'],
        ['panel boczny', '.kolumna'],
        ['podpis rdzenia', '.podpis-rdzenia'],
        ['pole rozmowy', '.rozmowa'],
      ].flatMap(([nazwa, sel]) => [...document.querySelectorAll(sel)].map((e) => [nazwa, prostokat(e)] as const))
      const etykiety = [...document.querySelectorAll('.etykieta div')].map((e) => [e.textContent ?? '', prostokat(e)] as const)
      const wynik: string[] = []
      for (const [tekst, a] of etykiety) {
        if (a.left < 0 || a.right > innerWidth || a.top < 0 || a.bottom > innerHeight) wynik.push(`${tekst}: poza ekranem`)
        for (const [nazwa, o] of przeszkody) {
          if (a.right > o.left && a.left < o.right && a.bottom > o.top && a.top < o.bottom) wynik.push(`${tekst}: koliduje z ${nazwa}`)
        }
      }
      // Etykiety nie mogą też zasłaniać się nawzajem
      for (let i = 0; i < etykiety.length; i++) {
        for (let j = i + 1; j < etykiety.length; j++) {
          const a = etykiety[i][1]
          const c = etykiety[j][1]
          if (a.right > c.left && a.left < c.right && a.bottom > c.top && a.top < c.bottom) wynik.push(`${etykiety[i][0]} x ${etykiety[j][0]}`)
        }
      }
      return wynik
    })
    expect(kolizje, `${szer}x${wys}`).toEqual([])
  }
})
