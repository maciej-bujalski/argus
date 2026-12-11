// @vitest-environment jsdom
import { act, renderHook } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { komunikatOffline, usePolaczenie } from '../src/polaczenie'

class FalszywyWS {
  static instancje: FalszywyWS[] = []
  static OPEN = 1
  readyState = 0
  wyslane: string[] = []
  onopen: (() => void) | null = null
  onclose: (() => void) | null = null
  onmessage: ((e: { data: string }) => void) | null = null
  onerror: (() => void) | null = null
  constructor(public url: string) {
    FalszywyWS.instancje.push(this)
  }
  send(d: string) {
    this.wyslane.push(d)
  }
  close() {
    this.readyState = 3
    this.onclose?.()
  }
  otworz() {
    this.readyState = 1
    this.onopen?.()
  }
  odbierz(d: unknown) {
    this.onmessage?.({ data: typeof d === 'string' ? d : JSON.stringify(d) })
  }
}

const SWIAT = {
  wlasciciel: 'Ada',
  wezly: [{ id: 'a', nazwa: 'A', opis: 'o', obszar: 'projekty' }],
  liczba_wezlow: 1,
  liczba_polaczen: 0,
  aktywnosc_24h: [0, 1],
}

beforeEach(() => {
  vi.useFakeTimers()
  FalszywyWS.instancje = []
  vi.stubGlobal('WebSocket', FalszywyWS)
  vi.stubGlobal(
    'fetch',
    vi.fn(async () => ({ ok: true, json: async () => SWIAT })),
  )
})
afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

const ostatni = () => FalszywyWS.instancje[FalszywyWS.instancje.length - 1]

describe('usePolaczenie', () => {
  it('łączy się z /ws na tym samym hoście', () => {
    renderHook(() => usePolaczenie())
    expect(FalszywyWS.instancje).toHaveLength(1)
    expect(ostatni().url).toBe(`ws://${location.host}/ws`)
  })

  it('RF3: zerwanie = offline i czuwanie, po 2 s nowe gniazdo, open = online', async () => {
    const { result } = renderHook(() => usePolaczenie())
    act(() => ostatni().otworz())
    act(() => ostatni().odbierz({ typ: 'stan', stan: 'mowie' }))
    expect(result.current.polaczony).toBe(true)
    expect(result.current.stan).toBe('mowie')

    act(() => ostatni().close())
    expect(result.current.polaczony).toBe(false)
    expect(result.current.stan).toBe('czuwanie')

    expect(FalszywyWS.instancje).toHaveLength(1)
    act(() => {
      vi.advanceTimersByTime(1999)
    })
    expect(FalszywyWS.instancje).toHaveLength(1)
    act(() => {
      vi.advanceTimersByTime(1)
    })
    expect(FalszywyWS.instancje).toHaveLength(2)

    act(() => ostatni().otworz())
    expect(result.current.polaczony).toBe(true)
  })

  it('ignoruje uszkodzone wiadomości', () => {
    const { result } = renderHook(() => usePolaczenie())
    act(() => ostatni().otworz())
    act(() => ostatni().odbierz('to nie json'))
    act(() => ostatni().odbierz('[1,2]'))
    act(() => ostatni().odbierz({ typ: 'nieznany' }))
    expect(result.current.polaczony).toBe(true)
    expect(result.current.dziennik).toHaveLength(0)
  })

  it('przyjmuje zdarzenie zrodla', () => {
    const { result } = renderHook(() => usePolaczenie())
    act(() => ostatni().otworz())
    const zrodlo = { nr: 1, sciezka: 'a.md', obszar: 'wiedza', naglowek: '', cytat: 'x', wynik: 0.5 }
    act(() => ostatni().odbierz({ typ: 'zrodla', zrodla: [zrodlo] }))
    expect(result.current.zrodla).toEqual([zrodlo])
  })

  it('wysyła polecenia tylko przy otwartym gnieździe', () => {
    const { result } = renderHook(() => usePolaczenie())
    act(() => result.current.zapytaj('a'))
    expect(ostatni().wyslane).toHaveLength(0)
    act(() => ostatni().otworz())
    act(() => {
      result.current.zapytaj('cześć')
      result.current.reset()
      result.current.mowienieKoniec()
    })
    expect(ostatni().wyslane.map((w) => JSON.parse(w))).toEqual([
      { typ: 'zapytaj', tekst: 'cześć' },
      { typ: 'reset' },
      { typ: 'mowienie_koniec' },
    ])
  })

  it('po odmontowaniu nie łączy się ponownie', () => {
    const { unmount } = renderHook(() => usePolaczenie())
    act(() => ostatni().otworz())
    unmount()
    act(() => {
      vi.advanceTimersByTime(5000)
    })
    expect(FalszywyWS.instancje).toHaveLength(1)
  })

  it('pobiera świat raz po montażu', async () => {
    const { result } = renderHook(() => usePolaczenie())
    await act(async () => {
      await vi.advanceTimersByTimeAsync(0)
    })
    expect(result.current.swiat?.wlasciciel).toBe('Ada')
    expect(fetch).toHaveBeenCalledTimes(1)
    expect(fetch).toHaveBeenCalledWith('/api/swiat')
  })

  it('ponawia pobranie świata po udanym połączeniu, jeśli pierwsze zawiodło', async () => {
    const f = vi
      .fn()
      .mockRejectedValueOnce(new Error('offline'))
      .mockResolvedValue({ ok: true, json: async () => SWIAT })
    vi.stubGlobal('fetch', f)
    const { result } = renderHook(() => usePolaczenie())
    await act(async () => {
      await vi.advanceTimersByTimeAsync(0)
    })
    expect(result.current.swiat).toBeNull()
    act(() => ostatni().otworz())
    await act(async () => {
      await vi.advanceTimersByTimeAsync(0)
    })
    expect(result.current.swiat?.wlasciciel).toBe('Ada')
    expect(f).toHaveBeenCalledTimes(2)
  })
})

describe('komunikatOffline', () => {
  it('na tym komputerze: uruchom serwer', () => {
    expect(komunikatOffline('localhost')).toContain('porcie 8765')
    expect(komunikatOffline('127.0.0.1')).toContain('porcie 8765')
  })
  it('serwer w chmurze: internet i Tailscale', () => {
    const k = komunikatOffline('argus.twoj-tailnet.ts.net')
    expect(k).toContain('Tailscale')
    expect(k).not.toContain('8765')
  })
  it('sieć domowa: komputer z ARGUS-em', () => {
    expect(komunikatOffline('192.168.1.20')).toContain('komputerze')
    expect(komunikatOffline('mac.local')).toContain('komputerze')
  })
})
