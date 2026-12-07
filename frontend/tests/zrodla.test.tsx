// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { useState } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { podzielOdnosniki } from '../src/format'
import { PodgladZrodla, TekstZOdnosnikami, Zrodla } from '../src/hud/Zrodla'
import type { Zrodlo } from '../src/typy'

const ZRODLA: Zrodlo[] = [
  { nr: 1, sciezka: 'projekty/rowery miejskie/wyniki modeli.md', obszar: 'projekty', naglowek: 'Wyniki', cytat: 'LightGBM: MAE 3,1 roweru na stację.', wynik: 0.82 },
  { nr: 2, sciezka: 'kariera/cv.md', obszar: 'kariera', naglowek: '', cytat: 'Doświadczenie w Pythonie.', wynik: 0.4 },
]

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

const domyslne = {
  zrodla: ZRODLA,
  zadanoPytanie: true,
  liczbaFragmentow: 208,
  podswietlone: null,
  onPodswietl: () => {},
  onOtworz: () => {},
}

describe('Zrodla', () => {
  it('renderuje pozycje: numer, nazwę pliku, nagłówek i cytat', () => {
    render(<Zrodla {...domyslne} />)
    const pozycje = screen.getAllByRole('listitem')
    expect(pozycje).toHaveLength(2)
    expect(pozycje[0].textContent).toContain('[1]')
    expect(pozycje[0].textContent).toContain('wyniki modeli.md')
    expect(pozycje[0].textContent).toContain('Wyniki')
    expect(pozycje[0].textContent).toContain('LightGBM: MAE 3,1')
    expect(pozycje[1].textContent).toContain('cv.md')
  })

  it('pasek trafności jest względny: najlepsze źródło ma pełny pasek', () => {
    // wynik z backendu to RRF (ok. 0,03), więc skala bezwzględna 0..1 nic by nie pokazała
    const { container } = render(<Zrodla {...domyslne} />)
    const paski = container.querySelectorAll<HTMLElement>('.trafnosc b')
    expect(paski[0].style.width).toBe('100%')
    expect(paski[1].style.width).toBe('49%')
  })

  it('po pytaniu bez źródeł: komunikat o braku', () => {
    render(<Zrodla {...domyslne} zrodla={[]} />)
    expect(screen.getByText('Brak źródeł w Twoim świecie')).toBeTruthy()
  })

  it('przed pierwszym pytaniem: zaproszenie i liczba fragmentów świata', () => {
    const { container } = render(<Zrodla {...domyslne} zrodla={[]} zadanoPytanie={false} />)
    expect(container.textContent).toContain('Zadaj pytanie — odpowiem ze źródłami z Twojego świata')
    expect(container.textContent?.replace(/[  ]/g, ' ')).toContain('208 fragmentów wiedzy')
  })

  it('klik w pozycję otwiera źródło, najechanie podświetla', () => {
    const onOtworz = vi.fn()
    const onPodswietl = vi.fn()
    render(<Zrodla {...domyslne} onOtworz={onOtworz} onPodswietl={onPodswietl} />)
    const przycisk = screen.getAllByRole('button')[1]
    fireEvent.mouseEnter(przycisk)
    expect(onPodswietl).toHaveBeenLastCalledWith(2)
    fireEvent.click(przycisk)
    expect(onOtworz).toHaveBeenCalledWith(ZRODLA[1])
  })

  it('podświetlona pozycja ma klasę', () => {
    render(<Zrodla {...domyslne} podswietlone={1} />)
    expect(screen.getAllByRole('listitem')[0].className).toContain('swieci')
    expect(screen.getAllByRole('listitem')[1].className).not.toContain('swieci')
  })
})

// Panel z podglądem połączone jak w App
function ZPodgladem() {
  const [otwarte, setOtwarte] = useState<Zrodlo | null>(null)
  return (
    <>
      <Zrodla {...domyslne} onOtworz={setOtwarte} />
      {otwarte && <PodgladZrodla key={otwarte.nr} zrodlo={otwarte} onZamknij={() => setOtwarte(null)} />}
    </>
  )
}

const odpowiedz = (ok: boolean, status: number, dane: unknown) => vi.fn(async () => ({ ok, status, json: async () => dane }))

describe('PodgladZrodla', () => {
  it('klik w źródło pobiera /api/zrodlo z zakodowaną ścieżką i pokazuje tekst', async () => {
    const f = odpowiedz(true, 200, { sciezka: ZRODLA[0].sciezka, tekst: '# Wyniki\nLightGBM: MAE 3,1 roweru na stację.' })
    vi.stubGlobal('fetch', f)
    render(<ZPodgladem />)
    await act(async () => {
      fireEvent.click(screen.getAllByRole('button')[0])
    })
    expect(f).toHaveBeenCalledWith('/api/zrodlo?sciezka=projekty%2Frowery%20miejskie%2Fwyniki%20modeli.md')
    const okno = screen.getByRole('dialog')
    expect(okno.textContent).toContain('projekty/rowery miejskie/wyniki modeli.md')
    expect(okno.textContent).toContain('# Wyniki')
    // cytat jest zaznaczony w pełnym tekście
    expect(okno.querySelector('mark')?.textContent).toBe('LightGBM: MAE 3,1 roweru na stację.')
  })

  it('404: komunikat po polsku', async () => {
    vi.stubGlobal('fetch', odpowiedz(false, 404, { detail: 'Nie ma takiego źródła' }))
    await act(async () => {
      render(<PodgladZrodla zrodlo={ZRODLA[1]} onZamknij={() => {}} />)
    })
    expect(screen.getByRole('dialog').textContent).toContain('Tego źródła nie ma już w indeksie')
  })

  it('Esc i przycisk zamykają podgląd', async () => {
    vi.stubGlobal('fetch', odpowiedz(true, 200, { sciezka: 'kariera/cv.md', tekst: 'x' }))
    const onZamknij = vi.fn()
    await act(async () => {
      render(<PodgladZrodla zrodlo={ZRODLA[1]} onZamknij={onZamknij} />)
    })
    fireEvent.keyDown(document, { key: 'Escape' })
    expect(onZamknij).toHaveBeenCalledTimes(1)
    fireEvent.click(screen.getByRole('button', { name: 'Zamknij podgląd' }))
    expect(onZamknij).toHaveBeenCalledTimes(2)
  })

  it('po otwarciu fokus jest w oknie, po zamknięciu wraca na przycisk źródła', async () => {
    vi.stubGlobal('fetch', odpowiedz(true, 200, { sciezka: 'kariera/cv.md', tekst: 'x' }))
    render(<ZPodgladem />)
    const przycisk = screen.getAllByRole('button')[1]
    przycisk.focus()
    await act(async () => {
      fireEvent.click(przycisk)
    })
    expect(document.activeElement).toBe(screen.getByRole('button', { name: 'Zamknij podgląd' }))
    await act(async () => {
      fireEvent.keyDown(document, { key: 'Escape' })
    })
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(document.activeElement).toBe(przycisk)
  })
})

describe('odnośniki w odpowiedzi', () => {
  it('podzielOdnosniki rozdziela tekst i numery', () => {
    expect(podzielOdnosniki('MAE 3,1 [1], a RMSE [2][3].')).toEqual([
      'MAE 3,1 ', 1, ', a RMSE ', 2, 3, '.',
    ])
    expect(podzielOdnosniki('bez odnośników')).toEqual(['bez odnośników'])
  })

  it('odnośnik do znanego źródła jest znacznikiem, nieznany zostaje tekstem', () => {
    const onPodswietl = vi.fn()
    const { container } = render(
      <TekstZOdnosnikami tekst="Wynik [1] i [7]." zrodla={ZRODLA} podswietlone={null} onPodswietl={onPodswietl} onOtworz={() => {}} />,
    )
    const znaczniki = container.querySelectorAll('.odnosnik')
    expect(znaczniki).toHaveLength(1)
    expect(container.textContent).toContain('[7]')
    fireEvent.mouseEnter(znaczniki[0])
    expect(onPodswietl).toHaveBeenLastCalledWith(1)
    fireEvent.focus(znaczniki[0])
    expect(onPodswietl).toHaveBeenLastCalledWith(1)
    fireEvent.mouseLeave(znaczniki[0])
    expect(onPodswietl).toHaveBeenLastCalledWith(null)
  })
})
