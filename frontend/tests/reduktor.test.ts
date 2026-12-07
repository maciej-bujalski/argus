import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { reduktor, stanPoczatkowy } from '../src/polaczenie'
import type { StanAplikacji } from '../src/polaczenie'
import type { Zrodlo } from '../src/typy'

const ZRODLO: Zrodlo = {
  nr: 1, sciezka: 'projekty/rowery/wyniki.md', obszar: 'projekty', naglowek: 'Wyniki', cytat: 'MAE 3,1', wynik: 0.82,
}

describe('reduktor', () => {
  it('fragment dokleja tekst do odpowiedzi', () => {
    let s = reduktor(stanPoczatkowy, { typ: 'fragment', tekst: 'Cze' })
    s = reduktor(s, { typ: 'fragment', tekst: 'ść.' })
    expect(s.odpowiedz).toBe('Cześć.')
  })

  it('pytanie czyści odpowiedź i ustawia pytanie', () => {
    const s0: StanAplikacji = { ...stanPoczatkowy, odpowiedz: 'stara' }
    const s = reduktor(s0, { typ: 'pytanie', tekst: 'Co słychać?' })
    expect(s.odpowiedz).toBe('')
    expect(s.pytanie).toBe('Co słychać?')
  })

  it('nowe pytanie czyści fokus (gdy nic nie pasuje, serwer nie wyśle fokusu)', () => {
    const s0: StanAplikacji = { ...stanPoczatkowy, fokus: 'rowery' }
    expect(reduktor(s0, { typ: 'pytanie', tekst: 'Jak się masz?' }).fokus).toBeNull()
  })

  it('odpowiedz nadpisuje tekst, ustawia czas i zwiększa wymiany', () => {
    const s0: StanAplikacji = { ...stanPoczatkowy, odpowiedz: 'frag' }
    const s = reduktor(s0, { typ: 'odpowiedz', tekst: 'Pełna.', czas_s: 1.5 })
    expect(s.odpowiedz).toBe('Pełna.')
    expect(s.czasOdpowiedzi).toBe(1.5)
    expect(s.wymiany).toBe(1)
  })

  it('stan i fokus są zapisywane', () => {
    let s = reduktor(stanPoczatkowy, { typ: 'stan', stan: 'mysle' })
    s = reduktor(s, { typ: 'fokus', wezel: 'energia' })
    expect(s.stan).toBe('mysle')
    expect(s.fokus).toBe('energia')
  })

  it('dziennik dodaje na początek, max 9 wpisów', () => {
    let s = stanPoczatkowy
    for (let i = 0; i < 12; i++) {
      s = reduktor(s, { typ: 'dziennik', czas: '10:00:00', tekst: `w${i}`, rodzaj: 'info' })
    }
    expect(s.dziennik).toHaveLength(9)
    expect(s.dziennik[0].tekst).toBe('w11')
  })

  it('rozlaczono: offline i powrót do czuwania, polaczono: online', () => {
    const s0: StanAplikacji = { ...stanPoczatkowy, polaczony: true, stan: 'mowie' }
    const s1 = reduktor(s0, { typ: 'rozlaczono' })
    expect(s1.polaczony).toBe(false)
    expect(s1.stan).toBe('czuwanie')
    expect(reduktor(s1, { typ: 'polaczono' }).polaczony).toBe(true)
  })

  it('zrodla zapisuje źródła ostatniego pytania', () => {
    const s = reduktor(stanPoczatkowy, { typ: 'zrodla', zrodla: [ZRODLO] })
    expect(s.zrodla).toEqual([ZRODLO])
  })

  it('nowe pytanie czyści źródła i zaznacza, że pytanie padło', () => {
    expect(stanPoczatkowy.zadanoPytanie).toBe(false)
    const s0: StanAplikacji = { ...stanPoczatkowy, zrodla: [ZRODLO] }
    const s = reduktor(s0, { typ: 'pytanie', tekst: 'Co dalej?' })
    expect(s.zrodla).toEqual([])
    expect(s.zadanoPytanie).toBe(true)
  })

  it('zrodla bez listy (uszkodzone zdarzenie) dają pustą listę', () => {
    const z = { typ: 'zrodla', zrodla: null } as unknown as Parameters<typeof reduktor>[1]
    expect(reduktor(stanPoczatkowy, z).zrodla).toEqual([])
  })

  describe('blad', () => {
    beforeEach(() => {
      vi.useFakeTimers()
      vi.setSystemTime(new Date(2026, 11, 6, 9, 5, 7))
    })
    afterEach(() => vi.useRealTimers())

    it('ustawia blad i wpis akcent z lokalnym czasem', () => {
      const s = reduktor(stanPoczatkowy, { typ: 'blad', tekst: 'Mózg niedostępny' })
      expect(s.blad).toBe('Mózg niedostępny')
      expect(s.dziennik[0]).toEqual({ czas: '09:05:07', tekst: 'Mózg niedostępny', rodzaj: 'akcent' })
    })
  })
})
