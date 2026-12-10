// @vitest-environment jsdom
// Stany widoku Sieć bez płótna: Sigma (WebGL) nie powstaje, gdy nie ma danych albo graf jest pusty
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
// Sigma przy imporcie sięga po WebGL, którego jsdom nie ma; w tych stanach i tak nie powstaje
vi.mock('sigma', () => ({ default: class {} }))
import Siec from '../src/siec/Siec'
import type { StanGrafu } from '../src/siec/dane'
import type { GrafDane } from '../src/typy'

afterEach(cleanup)

const wspolne = {
  onPonow: () => {},
  rodzaje: new Set<string>(),
  wszystkiePowiazania: false,
  wybrany: null,
  onWybierz: () => {},
  zrodla: [],
}

function pokaz(stanGrafu: StanGrafu, dane: GrafDane | null = null, onPonow = () => {}) {
  return render(<Siec {...wspolne} dane={dane} stanGrafu={stanGrafu} onPonow={onPonow} />)
}

describe('Siec: stany bez grafu', () => {
  it('offline mówi, że sieć pojawi się po połączeniu', () => {
    pokaz('offline')
    expect(screen.getByText(/Rdzeń offline/)).toBeTruthy()
  })

  it('w trakcie wczytywania mówi, że wczytuje', () => {
    pokaz('wczytuje')
    expect(screen.getByText('Wczytuję sieć wiedzy…')).toBeTruthy()
  })

  it('błąd daje przycisk ponowienia', () => {
    const onPonow = vi.fn()
    pokaz('blad', null, onPonow)
    fireEvent.click(screen.getByRole('button', { name: 'Spróbuj ponownie' }))
    expect(onPonow).toHaveBeenCalledOnce()
  })

  it('pusty graf podpowiada, co zrobić, i nie tworzy płótna', () => {
    const { container } = pokaz('ok', { byty: [], relacje: [], statystyki: { byty: 0, relacje: 0, pominiete_byty: 0 } })
    expect(screen.getByText(/Sieć jest pusta/)).toBeTruthy()
    expect(container.querySelector('.siec-plotno')).toBeNull()
  })
})
