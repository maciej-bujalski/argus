import { describe, expect, it } from 'vitest'
import { kolorObszaru, pozycjaWezla } from '../src/uklad'

describe('pozycjaWezla', () => {
  it('7 węzłów ma różne pozycje', () => {
    const poz = Array.from({ length: 7 }, (_, i) => pozycjaWezla(i, 7).join(','))
    expect(new Set(poz).size).toBe(7)
  })

  it('przód sceny jest niżej, tył wyżej', () => {
    for (let i = 0; i < 7; i++) {
      const [, y] = pozycjaWezla(i, 7)
      if (i < 3.5) expect(y).toBeLessThan(0.5)
      else expect(y).toBeGreaterThan(0)
    }
  })

  it('promień mieści się w 4.0-4.2 (po skalowaniu osi)', () => {
    for (let i = 0; i < 7; i++) {
      const [x, , z] = pozycjaWezla(i, 7)
      expect(Math.abs(x)).toBeLessThanOrEqual(4.2 * 0.72 + 1e-9)
      expect(Math.abs(z)).toBeLessThanOrEqual(4.2 * 0.62 + 1e-9)
    }
  })
})

describe('kolorObszaru', () => {
  it('zna cztery obszary', () => {
    expect(kolorObszaru('projekty')).toBe('#5fd8ff')
    expect(kolorObszaru('wiedza')).toBe('#9fe8ff')
    expect(kolorObszaru('kariera')).toBe('#b99bff')
    expect(kolorObszaru('internet')).toBe('#ffb347')
  })

  it('nieznany obszar dostaje kolor projektów', () => {
    expect(kolorObszaru('cos-innego')).toBe('#5fd8ff')
  })
})
