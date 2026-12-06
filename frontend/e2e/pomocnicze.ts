import type { Page } from '@playwright/test'

// Zbiera błędy konsoli i nieobsłużone wyjątki strony
export function zbierajBledy(page: Page): string[] {
  const bledy: string[] = []
  page.on('console', (m) => {
    if (m.type() === 'error') bledy.push(m.text())
  })
  page.on('pageerror', (e) => bledy.push(`pageerror: ${e.message}`))
  return bledy
}

// ?bezglosu=1 wyłącza syntezę mowy (inaczej stan „Transmisja” trwałby tyle, co czytanie)
export const STRONA = '/?bezglosu=1'
