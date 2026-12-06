import { describe, expect, it } from 'vitest'
import { liczba, liczbaDz } from '../src/format'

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
