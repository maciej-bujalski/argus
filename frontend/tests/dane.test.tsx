// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import Dane, { type DaneMetryk } from '../src/dane/Dane'

afterEach(cleanup)

const dni = Array.from({ length: 30 }, (_, i) => ({ data: `2026-11-${String(i + 1).padStart(2, '0')}`, liczba: i === 29 ? 1200 : 0 }))
const dane: DaneMetryk = {
  kpi: { pytania_7d: 1200, mediana_s: 12.5, p90_s: 31.2, trafienie: 0.734, bledy: 3, zadania_7d: 4, zadania_wykonane: 0.75 },
  pytania_dziennie: dni,
  mozgi: [{ mozg: 'ollama', liczba: 10, mediana_s: 14.2, p90_s: 20 }, { mozg: 'router', liczba: 5, mediana_s: 2, p90_s: 3 }],
  narzedzia: [{ narzedzie: 'zapisz_notatke', liczba: 2, odmowy: 1, bledy: 0 }],
  swiat: { obszary: [{ obszar: 'projekty', pliki: 120, fragmenty: 900 }], typy: [{ typ: 'md', pliki: 100 }] },
}

describe('Dane', () => {
  it('kafle KPI w polskim zapisie', () => {
    render(<Dane dane={dane} blad={false} />)
    expect(screen.getAllByText(/^1\s200$/).length).toBeGreaterThan(0)
    expect(screen.getByText(/^12,5\ss$/)).toBeTruthy()
    expect(screen.getByText('73%')).toBeTruthy()
    expect(screen.getByText('wykonane 75%')).toBeTruthy()
  })

  it('mózgi i narzędzia mają czytelne nazwy', () => {
    render(<Dane dane={dane} blad={false} />)
    expect(screen.getByText('Bielik')).toBeTruthy()
    expect(screen.getByText('Darmowe')).toBeTruthy()
    expect(screen.getByText('Notatka')).toBeTruthy()
    expect(screen.getByText(/odmowy 1/)).toBeTruthy()
  })

  it('najechanie słupka pokazuje dzień i liczbę; jest też tabela', () => {
    const { container } = render(<Dane dane={dane} blad={false} />)
    const cele = container.querySelectorAll('rect.cel')
    fireEvent.mouseEnter(cele[29].parentElement!)
    expect(screen.getByRole('status').textContent).toMatch(/1\s200/)
    expect(screen.getAllByRole('table').length).toBeGreaterThan(0)
  })

  it('pusty stan wyjaśnia, skąd biorą się dane', () => {
    const puste = { ...dane, kpi: { ...dane.kpi, pytania_7d: 0, zadania_7d: 0 }, pytania_dziennie: dni.map((d) => ({ ...d, liczba: 0 })) }
    render(<Dane dane={puste} blad={false} />)
    expect(screen.getByText(/nie treść rozmów/)).toBeTruthy()
  })

  it('bez danych: wczytywanie albo błąd', () => {
    const { rerender } = render(<Dane dane={null} blad={false} />)
    expect(screen.getByText('Wczytuję metryki…')).toBeTruthy()
    rerender(<Dane dane={null} blad />)
    expect(screen.getByText('Nie udało się wczytać metryk.')).toBeTruthy()
  })
})
