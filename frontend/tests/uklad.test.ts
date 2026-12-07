import { describe, expect, it } from 'vitest'
import { kolorObszaru, pozycjaWezla } from '../src/uklad'

describe('pozycjaWezla', () => {
  it('7 węzłów ma różne pozycje', () => {
    const poz = Array.from({ length: 7 }, (_, i) => pozycjaWezla(i, 7).join(','))
    expect(new Set(poz).size).toBe(7)
  })

  it('przód sceny jest niżej, tył wyżej', () => {
    for (let i = 0; i < 7; i++) {
      const [, y, z] = pozycjaWezla(i, 7)
      if (z > 0) expect(y).toBeLessThan(0.2)
      else expect(y).toBeGreaterThan(0.2)
    }
  })

  it('węzły mieszczą się w ramach sceny (x do 3,2, y od -1,9 do 2,2)', () => {
    for (const ile of [3, 7, 12]) {
      for (let i = 0; i < ile; i++) {
        const [x, y] = pozycjaWezla(i, ile)
        expect(Math.abs(x)).toBeLessThanOrEqual(3.3)
        expect(y).toBeGreaterThanOrEqual(-1.9)
        expect(y).toBeLessThanOrEqual(2.2)
      }
    }
  })

  it('węzły z tyłu po skosie są odsunięte od środka (ich etykiety rosną ku sobie)', () => {
    // przy 7 węzłach to indeksy 2 i 4 (obok węzła na samej górze)
    for (const i of [2, 4]) expect(Math.abs(pozycjaWezla(i, 7)[0])).toBeGreaterThan(2.6)
  })

  it('środek przodu (pod rdzeniem) zostaje wolny', () => {
    for (let i = 0; i < 7; i++) {
      const [x, y] = pozycjaWezla(i, 7)
      expect(y < -0.5 && Math.abs(x) < 1).toBe(false)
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
