import { expect, test, type Page } from '@playwright/test'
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

// Kamera po starcie dojeżdża do swojej pozycji (lerp w Scena.tsx: Kamera) i przez pierwsze sekundy etykiety
// rozjeżdżają się na boki. Pomiar zaraz po pojawieniu się etykiet sprawdzał więc stan przejściowy i wynik
// zależał od tego, ile klatek zdążył narysować programowy WebGL. Czekamy, aż etykiety przestaną się przesuwać.
async function czekajNaUstawienieKamery(page: Page) {
  const pozycje = () =>
    page.evaluate(() => [...document.querySelectorAll('.etykieta div')].map((e) => {
      const r = e.getBoundingClientRect()
      return [r.left, r.top]
    }))
  await expect
    .poll(async () => {
      const a = await pozycje()
      await page.waitForTimeout(500)
      const b = await pozycje()
      return Math.max(...a.map(([x, y], i) => Math.hypot(x - b[i][0], y - b[i][1])))
    }, { timeout: 40_000, intervals: [0] })
    .toBeLessThan(1.5) // reszta to powolne kołysanie sceny, ułamek piksela na pół sekundy
}

test('etykiety węzłów są widoczne', async ({ page }) => {
  for (const [szer, wys] of [[1280, 800], [1440, 900]]) {
    await page.setViewportSize({ width: szer, height: wys })
    await page.goto(STRONA)
    await expect(page.locator('.etykieta')).toHaveCount(7, { timeout: 30_000 })
    for (const et of await page.locator('.etykieta').all()) await expect(et).toBeVisible()
    await czekajNaUstawienieKamery(page)

    const kolizje = await page.evaluate(() => {
      const prostokat = (e: Element) => e.getBoundingClientRect()
      const przeszkody = [
        ['pasek', '.pasek'],
        ['panel boczny', '.kolumna'],
        ['panel źródeł', '.zrodla'],
        ['podpis rdzenia', '.podpis-rdzenia'],
        ['pole rozmowy', '.rozmowa'],
      ].flatMap(([nazwa, sel]) => [...document.querySelectorAll(sel)].map((e) => [nazwa, prostokat(e)] as const))
      const etykiety = [...document.querySelectorAll('.etykieta div')].map((e) => [e.querySelector('b')?.textContent ?? '', prostokat(e)] as const)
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

const PYTANIE_O_ROWERY = 'Jakie mam wyniki modeli dla rowerów?'

async function zapytaj(page: Page, tekst: string) {
  const pole = page.getByPlaceholder('Wydaj polecenie albo powiedz „Argus”…')
  await pole.fill(tekst)
  await pole.press('Enter')
}

test('panel źródeł: pozycje po pytaniu, odnośnik i podgląd pliku', async ({ page }) => {
  const bledy = zbierajBledy(page)
  await page.goto(STRONA)
  await expect(page.getByText('Rdzeń · online')).toBeVisible()
  const panel = page.locator('.zrodla')
  await expect(panel).toContainText('Zadaj pytanie')

  await zapytaj(page, PYTANIE_O_ROWERY)
  const pozycje = panel.locator('li')
  await expect(pozycje.first()).toBeVisible()
  expect(await pozycje.count()).toBeGreaterThanOrEqual(1)
  await expect(pozycje.first()).toContainText('[1]')

  // Atrapa dopisuje odnośnik [1]: najechanie podświetla pierwszą pozycję
  const odnosnik = page.locator('.odp .odnosnik').first()
  await expect(odnosnik).toBeVisible({ timeout: 30_000 })
  await odnosnik.hover()
  await expect(pozycje.first()).toHaveClass(/swieci/)

  // Klik w pozycję: podgląd pliku z serwera, Esc zamyka i oddaje fokus
  const przycisk = pozycje.first().locator('button')
  await przycisk.click()
  const okno = page.getByRole('dialog')
  await expect(okno).toBeVisible()
  await expect(okno.locator('pre')).not.toBeEmpty()
  await expect(okno.locator('mark')).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(okno).toBeHidden()
  await expect(przycisk).toBeFocused()
  expect(bledy).toEqual([])
})

test('panel źródeł nie zasłania węzłów, etykiet ani paneli (1280x720)', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 720 })
  await page.goto(STRONA)
  await expect(page.locator('.etykieta')).toHaveCount(7, { timeout: 30_000 })
  await czekajNaUstawienieKamery(page)
  await zapytaj(page, PYTANIE_O_ROWERY)
  await expect(page.locator('.zrodla li').first()).toBeVisible()
  const kolizje = await page.evaluate(() => {
    const zr = document.querySelector('.zrodla')!.getBoundingClientRect()
    const wynik: string[] = []
    if (zr.height < 120) wynik.push(`panel za niski: ${Math.round(zr.height)} px`)
    if (zr.bottom > innerHeight) wynik.push('panel poza ekranem')
    // .etykieta obejmuje też kreskę od węzła, więc to sprawdza również sam węzeł
    const inne = [
      ...[...document.querySelectorAll('.etykieta')].map((e) => [`etykieta ${e.querySelector('b')?.textContent}`, e] as const),
      ...[...document.querySelectorAll('.panel:not(.zrodla), .pasek, .rozmowa')].map((e) => [e.className, e] as const),
    ]
    for (const [nazwa, e] of inne) {
      const o = e.getBoundingClientRect()
      if (zr.right > o.left && zr.left < o.right && zr.bottom > o.top && zr.top < o.bottom) wynik.push(nazwa)
    }
    return wynik
  })
  expect(kolizje).toEqual([])
})
