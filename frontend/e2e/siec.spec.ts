import { expect, test, type Page } from '@playwright/test'
import { STRONA, zbierajBledy } from './pomocnicze'
import type { GrafDane } from '../src/typy'

const liczba = (n: number) => new Intl.NumberFormat('pl-PL', { useGrouping: 'always' }).format(n)
const PYTANIE_O_ROWERY = 'Jakie mam wyniki modeli dla rowerów?'

async function otworzSiec(page: Page) {
  await page.goto(STRONA)
  await expect(page.getByText('Rdzeń · online')).toBeVisible()
  const zakladka = page.getByRole('button', { name: /Sieć/ })
  await zakladka.click()
  await expect(zakladka).toHaveAttribute('aria-pressed', 'true')
}

test('widok Sieć: filtry, szukanie, wybrany byt i źródła odpowiedzi', async ({ page }) => {
  const bledy = zbierajBledy(page)
  const graf = (await (await page.request.get('/api/graf')).json()) as GrafDane
  await otworzSiec(page)

  // scena 3D odmontowana, środek zajmuje płótno Sigmy
  const siec = page.locator('.siec')
  await expect(siec.locator('canvas').first()).toBeVisible()
  await expect(page.locator('.scena')).toHaveCount(0)
  await expect(siec).toHaveAttribute('data-widoczne', String(graf.byty.length))

  // filtry: liczby bytów każdego rodzaju z /api/graf
  const filtry = page.locator('.filtry-sieci')
  await expect(filtry).toBeVisible()
  for (const rodzaj of ['grupa', 'dokument', 'narzedzie', 'pojecie', 'nazwa']) {
    const ile = graf.byty.filter((b) => b.rodzaj === rodzaj).length
    await expect(filtry.locator(`[data-rodzaj="${rodzaj}"] .ile`)).toHaveText(liczba(ile))
  }

  // szukanie -> klik wyniku -> „Wybrany byt” pokazuje nazwę
  await page.getByLabel('Szukaj w sieci').fill('rower')
  const wynik = filtry.locator('.wyniki-sieci button').first()
  await expect(wynik).toBeVisible()
  const nazwa = (await wynik.locator('b').textContent()) ?? ''
  expect(nazwa.toLowerCase()).toContain('rower')
  await wynik.click()
  const wybrany = page.locator('.wybrany-byt')
  await expect(wybrany.locator('.fokus-glowa b')).toHaveText(nazwa)
  await expect(wybrany.locator('.sasiedzi li').first()).toBeVisible()

  // dokument: przycisk „Podgląd” otwiera istniejący podgląd pliku
  await page.getByLabel('Szukaj w sieci').fill('wyniki-modeli')
  await filtry.locator('.wyniki-sieci button').first().click()
  await expect(wybrany.locator('.fokus-glowa b')).toHaveText('wyniki-modeli.md')
  await wybrany.getByRole('button', { name: 'Podgląd' }).click()
  const okno = page.getByRole('dialog')
  await expect(okno.locator('pre')).not.toBeEmpty()
  await page.keyboard.press('Escape')
  await expect(okno).toBeHidden()

  // odznaczenie pojęć zmniejsza liczbę widocznych węzłów
  await filtry.getByRole('checkbox', { name: /Pojęcia/ }).uncheck()
  const pojecia = graf.byty.filter((b) => b.rodzaj === 'pojecie').length
  await expect(siec).toHaveAttribute('data-widoczne', String(graf.byty.length - pojecia))

  // pytanie z demo -> źródła odpowiedzi podświetlone w sieci
  const pole = page.getByPlaceholder('Wydaj polecenie albo powiedz „Argus”…')
  await pole.fill(PYTANIE_O_ROWERY)
  await pole.press('Enter')
  await expect(page.locator('.zrodla li').first()).toBeVisible()
  await expect.poll(async () => Number(await siec.getAttribute('data-podswietlone'))).toBeGreaterThan(0)

  // płótno mieści się między kolumnami i pod paskiem (etykiety nie wchodzą pod panele)
  const kolizje = await page.evaluate(() => {
    const s = document.querySelector('.siec')!.getBoundingClientRect()
    return [...document.querySelectorAll('.kolumna, .pasek')]
      .filter((e) => {
        const o = e.getBoundingClientRect()
        return s.right > o.left && s.left < o.right && s.bottom > o.top && s.top < o.bottom
      })
      .map((e) => e.className)
  })
  expect(kolizje).toEqual([])

  // powrót do Rdzenia: scena wraca z etykietami węzłów
  await page.getByRole('button', { name: /Rdzeń/ }).click()
  await expect(page.locator('.siec')).toHaveCount(0)
  await expect(page.locator('.etykieta')).toHaveCount(6, { timeout: 30_000 })
  expect(bledy).toEqual([])
})

test('pusty graf: komunikat zamiast płótna', async ({ page }) => {
  const bledy = zbierajBledy(page)
  await page.route('**/api/graf', (r) =>
    r.fulfill({ json: { byty: [], relacje: [], statystyki: { byty: 0, relacje: 0, pominiete_byty: 0 } } }),
  )
  await otworzSiec(page)
  await expect(page.getByText('Sieć jest pusta: dodaj foldery w ustawieniach')).toBeVisible()
  await expect(page.locator('.siec canvas')).toHaveCount(0)
  await expect(page.locator('.siec')).toHaveAttribute('data-widoczne', '0')
  expect(bledy).toEqual([])
})

test('błąd pobrania grafu: komunikat i „Spróbuj ponownie” po naprawie', async ({ page }) => {
  await page.route('**/api/graf', (r) => r.fulfill({ status: 500, body: 'błąd' }))
  await otworzSiec(page)
  await expect(page.getByText('Nie udało się wczytać sieci wiedzy')).toBeVisible()
  await expect(page.getByText('Wczytuję sieć wiedzy…')).toHaveCount(0)

  await page.unroute('**/api/graf')
  await page.getByRole('button', { name: 'Spróbuj ponownie' }).click()
  await expect(page.locator('.siec canvas').first()).toBeVisible()
  await expect(page.getByText('Nie udało się wczytać sieci wiedzy')).toHaveCount(0)
})
