import { describe, expect, it } from 'vitest'
import { DLUGA_ODPOWIEDZ, dlugaOdpowiedz, liczba, liczbaDz, odmiana } from '../src/format'

// Intl wstawia twardą spację (U+00A0) lub wąską (U+202F), więc normalizujemy
const norm = (s: string) => s.replace(/[  ]/g, ' ')

describe('format liczb', () => {
  it('grupuje także liczby czterocyfrowe', () => {
    expect(norm(liczba(1131))).toBe('1 131')
    expect(norm(liczba(1284000))).toBe('1 284 000')
  })
  it('liczby małe bez zmian', () => {
    expect(liczba(60)).toBe('60')
  })
  it('ułamek z przecinkiem', () => {
    expect(liczbaDz(2.34)).toBe('2,3')
    expect(norm(liczbaDz(1234.5))).toBe('1 234,5')
  })
})

describe('odmiana', () => {
  const FORMY = ['fragment', 'fragmenty', 'fragmentów'] as const
  it('liczba pojedyncza dla 1', () => {
    expect(odmiana(1, FORMY)).toBe('fragment')
  })
  it('2-4 (poza 12-14) w mianowniku mnogim', () => {
    expect(odmiana(3, FORMY)).toBe('fragmenty')
    expect(odmiana(22, FORMY)).toBe('fragmenty')
    expect(odmiana(13, FORMY)).toBe('fragmentów')
  })
  it('0, 5-21 i reszta w dopełniaczu', () => {
    expect(odmiana(0, FORMY)).toBe('fragmentów')
    expect(odmiana(5, FORMY)).toBe('fragmentów')
    expect(odmiana(208, FORMY)).toBe('fragmentów')
    expect(odmiana(111, FORMY)).toBe('fragmentów')
  })
})

describe('dlugaOdpowiedz', () => {
  it('krótka odpowiedź zostaje dużym napisem pod rdzeniem', () => {
    expect(dlugaOdpowiedz('Dzień dobry, sir. Rdzeń gotowy.')).toBe(false)
    expect(dlugaOdpowiedz('')).toBe(false)
  })
  it('długa odpowiedź przechodzi w tryb czytania (mniejsza czcionka, przewijanie)', () => {
    expect(dlugaOdpowiedz('a'.repeat(DLUGA_ODPOWIEDZ))).toBe(false)
    expect(dlugaOdpowiedz('a'.repeat(DLUGA_ODPOWIEDZ + 1))).toBe(true)
  })
})
