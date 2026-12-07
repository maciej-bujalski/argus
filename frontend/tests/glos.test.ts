// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from 'vitest'
import { powiedz, tekstDoMowy, wyodrebnijPolecenie } from '../src/glos'

describe('wyodrebnijPolecenie', () => {
  it('zwraca polecenie po słowie budzącym', () => {
    expect(wyodrebnijPolecenie('Argus, jaka pogoda')).toBe('jaka pogoda')
  })
  it('obsługuje formę "argusie"', () => {
    expect(wyodrebnijPolecenie('argusie pokaż projekty')).toBe('pokaż projekty')
  })
  it('samo słowo budzące daje pusty tekst', () => {
    expect(wyodrebnijPolecenie('Argus')).toBe('')
  })
  it('brak słowa budzącego daje null', () => {
    expect(wyodrebnijPolecenie('dzień dobry')).toBeNull()
  })
})

describe('powiedz', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
    window.history.replaceState({}, '', '/')
  })

  it('kończy się od razu przy ?bezglosu=1', async () => {
    window.history.replaceState({}, '', '/?bezglosu=1')
    await expect(powiedz('test')).resolves.toBeUndefined()
  })

  it('kończy się, gdy brak speechSynthesis (jsdom)', async () => {
    await expect(powiedz('test')).resolves.toBeUndefined()
  })
})

describe('useRozpoznawanie: błędy', () => {
  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllGlobals()
  })

  it('błąd "not-allowed" kończy nasłuch i ustawia komunikat, bez restartów', async () => {
    vi.useFakeTimers()
    const { renderHook, act } = await import('@testing-library/react')
    const { useRozpoznawanie } = await import('../src/glos')
    const instancje: FakeRec[] = []
    class FakeRec {
      lang = ''; continuous = false; interimResults = false
      onresult: unknown = null; onend: (() => void) | null = null; onerror: ((e: { error: string }) => void) | null = null
      start = vi.fn(); abort = vi.fn()
      constructor() { instancje.push(this) }
    }
    vi.stubGlobal('webkitSpeechRecognition', FakeRec)
    ;(window as unknown as Record<string, unknown>).webkitSpeechRecognition = FakeRec

    const { result } = renderHook(() => useRozpoznawanie({ naTekst: () => {}, slowoBudzace: 'argus' }))
    act(() => result.current.przelaczNasluch())
    expect(result.current.nasluch).toBe(true)
    expect(instancje).toHaveLength(1)

    act(() => {
      instancje[0].onerror?.({ error: 'not-allowed' })
      instancje[0].onend?.()
    })
    act(() => { vi.advanceTimersByTime(2000) })

    expect(result.current.nasluch).toBe(false)
    expect(result.current.blad).toBe('Brak dostępu do mikrofonu')
    expect(instancje).toHaveLength(1) // brak restartu
    delete (window as unknown as Record<string, unknown>).webkitSpeechRecognition
  })
})

describe('tekstDoMowy', () => {
  it('usuwa odnośniki [n] razem ze spacją przed nimi', () => {
    expect(tekstDoMowy('Model ma MAE 3,1 [1]. Drugi wynik [2][3] jest gorszy.')).toBe('Model ma MAE 3,1. Drugi wynik jest gorszy.')
  })
  it('zostawia zwykłe nawiasy i liczby', () => {
    expect(tekstDoMowy('Wynik (2024) to [brak danych] i 5 punktów.')).toBe('Wynik (2024) to [brak danych] i 5 punktów.')
  })
})
