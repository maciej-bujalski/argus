// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

// Canvas (WebGL) nie działa w jsdom; testujemy stany bez sceny i panel opisu
vi.mock('@react-three/fiber', () => ({ Canvas: () => null, useFrame: () => {} }))
vi.mock('@react-three/postprocessing', () => ({ EffectComposer: () => null, Bloom: () => null }))
import Miasto, { OpisMiasta } from '../src/miasto/Miasto'
import type { GrafDane } from '../src/typy'

afterEach(cleanup)

const dane: GrafDane = {
  byty: [{ id: 'd:Projekty/a.md', nazwa: 'a.md', rodzaj: 'dokument', obszar: 'projekty', waga: 12 }],
  relacje: [],
  statystyki: { byty: 1, relacje: 0, pominiete_byty: 0 },
}

describe('Miasto', () => {
  it('stany bez danych', () => {
    const { rerender } = render(<Miasto dane={null} stanGrafu="offline" zrodla={[]} zadanie={null} wybrany={null} onWybierz={() => {}} />)
    expect(screen.getByText(/Rdzeń offline/)).toBeTruthy()
    rerender(<Miasto dane={{ ...dane, byty: [] }} stanGrafu="ok" zrodla={[]} zadanie={null} wybrany={null} onWybierz={() => {}} />)
    expect(screen.getByText(/Miasto jest puste/)).toBeTruthy()
  })

  it('panel opisu: legenda, a po wyborze budynek z podglądem', () => {
    const onPodglad = vi.fn()
    const { rerender } = render(<OpisMiasta dane={dane} wybrany={null} onPodglad={onPodglad} />)
    expect(screen.getByText(/dzielnica to obszar/)).toBeTruthy()
    rerender(<OpisMiasta dane={dane} wybrany="d:Projekty/a.md" onPodglad={onPodglad} />)
    expect(screen.getByText('a.md')).toBeTruthy()
    expect(screen.getByText(/12 fragmentów/)).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Pokaż dokument' }))
    expect(onPodglad).toHaveBeenCalledWith('d:Projekty/a.md')
  })
})
