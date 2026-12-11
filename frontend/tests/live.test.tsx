// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { reduktor, stanPoczatkowy } from '../src/polaczenie'
import Live, { NarzedziaAgenta } from '../src/live/Live'
import type { Zadanie } from '../src/typy'

afterEach(cleanup)

const start = { typ: 'zadanie_start', id: 'z1', tekst: 'Znajdź MAPE' } as const
const krok = (status: string, nr = 1, wynik = '') =>
  ({ typ: 'zadanie_krok', id: 'z1', nr, mysl: 'Szukam', narzedzie: 'szukaj_w_wikipedii', argumenty: { fraza: 'MAPE' }, status, wynik }) as never

describe('reduktor: zadania agenta', () => {
  it('start, kroki (aktualizowane po numerze) i koniec', () => {
    let s = reduktor(stanPoczatkowy, start)
    expect(s.zadanie).toMatchObject({ id: 'z1', tekst: 'Znajdź MAPE', status: 'trwa', kroki: [] })
    s = reduktor(s, krok('trwa'))
    s = reduktor(s, krok('ok', 1, 'Wynik'))
    expect(s.zadanie!.kroki).toHaveLength(1)
    expect(s.zadanie!.kroki[0]).toMatchObject({ status: 'ok', wynik: 'Wynik' })
    s = reduktor(s, { typ: 'zadanie_koniec', id: 'z1', odpowiedz: 'Gotowe', kroki: 1, czas_s: 3.2 })
    expect(s.zadanie).toMatchObject({ status: 'koniec', odpowiedz: 'Gotowe', czas_s: 3.2 })
    expect(s.dziennik[0].rodzaj).toBe('ok')
  })

  it('zdarzenia obcego zadania są pomijane', () => {
    const s = reduktor(reduktor(stanPoczatkowy, start), { ...krok('ok'), id: 'inne' } as never)
    expect(s.zadanie!.kroki).toHaveLength(0)
  })

  it('prośba o zgodę znika po kroku z decyzją, po błędzie i po rozłączeniu', () => {
    const prosba = { typ: 'zgoda_prosba', id: 'z1-2', zadanie: 'z1', krok: 2, narzedzie: 'zapisz_notatke', argumenty: { nazwa: 'a' }, opis: 'Zapisuje' } as const
    let s = reduktor(reduktor(stanPoczatkowy, start), prosba)
    expect(s.prosba?.id).toBe('z1-2')
    expect(reduktor(s, krok('czeka', 2)).prosba).not.toBeNull()
    expect(reduktor(s, krok('odmowa', 2)).prosba).toBeNull()
    expect(reduktor(s, { typ: 'zadanie_blad', id: 'z1', tekst: 'Przerwano' }).prosba).toBeNull()
    s = reduktor(s, { typ: 'rozlaczono' })
    expect(s.prosba).toBeNull()
    expect(s.zadanie).toMatchObject({ status: 'blad' })
  })
})

const zadanie = (z: Partial<Zadanie> = {}): Zadanie => ({
  id: 'z1', tekst: 'Znajdź MAPE', status: 'trwa', kroki: [], odpowiedz: null, blad: null, czas_s: null, ...z,
})

describe('Live', () => {
  it('bez zadania tłumaczy, do czego służy, a przykład trafia do pola', () => {
    const naPrzyklad = vi.fn()
    render(<Live zadanie={null} prosba={null} onZgoda={() => {}} onPrzyklad={naPrzyklad} />)
    expect(screen.getByText(/Do czego służy Live/)).toBeTruthy()
    fireEvent.click(screen.getAllByRole('button')[0])
    expect(naPrzyklad).toHaveBeenCalledWith(expect.any(String))
  })

  it('pokazuje kroki z czytelną nazwą narzędzia i statusem', () => {
    render(<Live zadanie={zadanie({ kroki: [{ nr: 1, mysl: 'Szukam', narzedzie: 'szukaj_w_wikipedii', argumenty: { fraza: 'MAPE' }, status: 'ok', wynik: 'Artykuł' }] })}
      prosba={null} onZgoda={() => {}} onPrzyklad={() => {}} />)
    expect(screen.getByText('Wikipedia')).toBeTruthy()
    expect(screen.getByText('Szukam')).toBeTruthy()
    expect(screen.getByText('gotowe')).toBeTruthy()
    expect(screen.getByText(/MAPE/, { selector: 'code' })).toBeTruthy()
  })

  it('prośba o zgodę ma przyciski Zezwól i Odmów', () => {
    const onZgoda = vi.fn()
    const prosba = { id: 'z1-2', zadanie: 'z1', krok: 2, narzedzie: 'zapisz_notatke', argumenty: { nazwa: 'mape', tresc: 'Treść notatki' }, opis: 'Zapisuje' }
    render(<Live zadanie={zadanie()} prosba={prosba} onZgoda={onZgoda} onPrzyklad={() => {}} />)
    expect(screen.getByRole('alertdialog')).toBeTruthy()
    expect(screen.getByText(/Treść notatki/)).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Zezwól' }))
    expect(onZgoda).toHaveBeenCalledWith('z1-2', true)
    fireEvent.click(screen.getByRole('button', { name: 'Odmów' }))
    expect(onZgoda).toHaveBeenCalledWith('z1-2', false)
  })

  it('koniec i błąd zadania są widoczne', () => {
    const { rerender } = render(<Live zadanie={zadanie({ status: 'koniec', odpowiedz: 'Gotowe, sir.', czas_s: 4.5 })} prosba={null} onZgoda={() => {}} onPrzyklad={() => {}} />)
    expect(screen.getByText('Gotowe, sir.')).toBeTruthy()
    expect(screen.getByText(/4,5 s/)).toBeTruthy()
    rerender(<Live zadanie={zadanie({ status: 'blad', blad: 'Przerwano zadanie.' })} prosba={null} onZgoda={() => {}} onPrzyklad={() => {}} />)
    expect(screen.getByText('Przerwano zadanie.')).toBeTruthy()
  })

  it('panel narzędzi oznacza te, które wymagają zgody', () => {
    render(<NarzedziaAgenta />)
    expect(screen.getAllByText('wymaga zgody')).toHaveLength(1)
  })
})
