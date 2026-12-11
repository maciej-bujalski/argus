import { execFileSync } from 'node:child_process'
import { mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { expect, test, type Page } from '@playwright/test'
import { STRONA } from './pomocnicze'

// Uruchamiany na żądanie: npm run zrzut (domyślnie `npx playwright test` go pomija).
// Backend startuje w trybie demo z atrapą, więc w obrazach są tylko wymyślone dane „Ady Nowak”.
// Powstają: docs/rdzen.png, docs/siec.png, docs/live.png, docs/miasto.png, docs/dane.png
// i docs/demo.gif (GIF wymaga `ffmpeg` w PATH).
const PYTANIE = 'Jakie mam wyniki modeli dla rowerów?'
const POLE = 'Wydaj polecenie albo powiedz „Argus”…'

async function czekajNaRdzen(page: Page) {
  await page.goto(STRONA)
  await expect(page.locator('.etykieta')).toHaveCount(6, { timeout: 30_000 })
}

async function zapytaj(page: Page, tekst: string) {
  const pole = page.getByPlaceholder(POLE)
  await pole.fill(tekst)
  await pole.press('Enter')
  // atrapa losuje jedną z gotowych odpowiedzi, więc czekamy na koniec strumienia, nie na konkretne zdanie
  await expect(page.locator('.odp')).not.toHaveText('', { timeout: 40_000 })
  await expect(page.locator('.podpis-rdzenia b')).toHaveText('Czuwanie', { timeout: 90_000 })
  // HUD dopisuje tekst po literze jeszcze po końcu strumienia (przy programowym WebGL bardzo wolno);
  // każda odpowiedź atrapy kończy się kropką albo pytajnikiem, a w trybie demo potem odnośnikami do źródeł
  const odp = page.locator('.odp')
  await expect(odp).toHaveText(/[.?]\s*(\d+\s*)*▍?$/, { timeout: 120_000 })
  let poprzedni = ''
  await expect
    .poll(async () => {
      const teraz = (await odp.textContent()) ?? ''
      const stoi = teraz === poprzedni && /[.?\d]\s*▍?$/.test(teraz)
      poprzedni = teraz
      return stoi
    }, { timeout: 120_000, intervals: [4000] })
    .toBe(true)
}

async function przejdzDoSieci(page: Page) {
  await page.getByRole('button', { name: /Sieć/ }).click()
  await expect(page.locator('.siec canvas').first()).toBeVisible()
  await expect.poll(async () => Number(await page.locator('.siec').getAttribute('data-podswietlone'))).toBeGreaterThan(0)
}

async function wybierzByt(page: Page, fraza: string, nazwa: string) {
  await page.getByLabel('Szukaj w sieci').fill(fraza)
  await page.locator('.wyniki-sieci button').first().click()
  await expect(page.locator('.wybrany-byt .fokus-glowa b')).toHaveText(nazwa)
}

test('zrzut ekranu Rdzenia do README', async ({ browser }) => {
  test.setTimeout(180_000)
  const kontekst = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 })
  const page = await kontekst.newPage()
  await czekajNaRdzen(page)
  await zapytaj(page, 'Co nowego w rowerach miejskich?')
  await page.waitForTimeout(1500) // ułożenie się fokusu i kamery
  await page.screenshot({ path: '../docs/rdzen.png', timeout: 170_000 })
  await kontekst.close()
})

test('zrzut ekranu Sieci do README', async ({ browser }) => {
  test.setTimeout(180_000)
  const kontekst = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 })
  const page = await kontekst.newPage()
  await czekajNaRdzen(page)
  await zapytaj(page, PYTANIE)
  await przejdzDoSieci(page)
  await wybierzByt(page, 'wyniki-modeli', 'wyniki-modeli.md')
  await page.waitForTimeout(1500) // układ i podświetlenie
  await page.screenshot({ path: '../docs/siec.png', timeout: 170_000 })
  await kontekst.close()
})

async function otworzWidok(page: Page, zakladka: string) {
  const przycisk = page.getByRole('button', { name: new RegExp(zakladka) })
  await przycisk.click()
  await expect(przycisk).toHaveAttribute('aria-pressed', 'true')
}

test('zrzut ekranu Live do README', async ({ browser }) => {
  test.setTimeout(180_000)
  const kontekst = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 })
  const page = await kontekst.newPage()
  await czekajNaRdzen(page)
  await otworzWidok(page, 'Live')
  await expect(page.getByRole('heading', { name: 'Do czego służy Live' })).toBeVisible()
  await expect(page.locator('.narzedzia-agenta li')).toHaveCount(5)
  await page.locator('.siec-przyklady button').first().click()
  await page.waitForTimeout(800)
  await page.screenshot({ path: '../docs/live.png', timeout: 170_000 })
  await kontekst.close()
})

test('zrzut ekranu Miasta do README', async ({ browser }) => {
  test.setTimeout(180_000)
  const kontekst = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 })
  const page = await kontekst.newPage()
  await czekajNaRdzen(page)
  await otworzWidok(page, 'Miasto')
  await expect(page.locator('.miasto canvas')).toBeVisible({ timeout: 30_000 })
  await expect(page.locator('.opis-miasta .miasto-legenda li')).toHaveCount(3)
  await page.waitForTimeout(3000) // pierwsze klatki sceny i ustawienie kamery
  await page.screenshot({ path: '../docs/miasto.png', timeout: 170_000 })
  await kontekst.close()
})

test('zrzut ekranu Danych do README', async ({ browser }) => {
  test.setTimeout(180_000)
  const kontekst = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 })
  const page = await kontekst.newPage()
  await czekajNaRdzen(page)
  // kilka pytań, żeby liczniki i wykres nie były puste
  await zapytaj(page, PYTANIE)
  await zapytaj(page, 'Co nowego w rowerach miejskich?')
  await otworzWidok(page, 'Dane')
  await expect(page.locator('.kafel')).toHaveCount(4)
  await expect(page.locator('.wykres .slupek')).toHaveCount(30)
  await page.waitForTimeout(1000)
  await page.screenshot({ path: '../docs/dane.png', timeout: 170_000 })
  await kontekst.close()
})

test('GIF demo do README', async ({ browser }) => {
  test.setTimeout(240_000)
  const katalog = mkdtempSync(join(tmpdir(), 'argus-gif-'))
  const kontekst = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    recordVideo: { dir: katalog, size: { width: 1440, height: 900 } },
  })
  const start = Date.now()
  const page = await kontekst.newPage()
  await czekajNaRdzen(page)
  const przyciecie = (Date.now() - start) / 1000 // początek nagrania to ładowanie sceny: wycinamy je z GIF-a
  await page.waitForTimeout(600)
  const pole = page.getByPlaceholder(POLE)
  await pole.click()
  await pole.pressSequentially(PYTANIE, { delay: 25 })
  await pole.press('Enter')
  await expect(page.locator('.odp')).toContainText('Wszystkie systemy działają w normie.', { timeout: 40_000 })
  await expect(page.locator('.zrodla li').first()).toBeVisible()
  await page.waitForTimeout(1800)
  await page.getByRole('button', { name: /Sieć/ }).click()
  await expect(page.locator('.siec canvas').first()).toBeVisible()
  await expect.poll(async () => Number(await page.locator('.siec').getAttribute('data-podswietlone'))).toBeGreaterThan(0)
  await page.waitForTimeout(1800)
  await wybierzByt(page, 'wyniki-modeli', 'wyniki-modeli.md')
  await page.waitForTimeout(2200)
  const wideo = page.video()
  await kontekst.close()

  const plik = await wideo!.path()
  try {
    const paleta = join(katalog, 'paleta.png')
    const wejscie = ['-ss', String(przyciecie + 0.7), '-i', plik]
    // Przyspieszenie 1,5x (programowy WebGL jest wolny), 12 klatek/s, szerokość 960, mała paleta: GIF ma mieścić się w 8 MB
    const filtr = 'setpts=PTS/1.5,fps=12,scale=960:-1:flags=lanczos'
    execFileSync('ffmpeg', ['-y', '-loglevel', 'error', ...wejscie, '-vf', `${filtr},palettegen=max_colors=24:stats_mode=diff`, paleta])
    execFileSync('ffmpeg', [
      '-y', '-loglevel', 'error', ...wejscie, '-i', paleta,
      '-lavfi', `${filtr}[x];[x][1:v]paletteuse=dither=none:diff_mode=rectangle`,
      '../docs/demo.gif',
    ])
  } finally {
    rmSync(katalog, { recursive: true, force: true })
  }
})
