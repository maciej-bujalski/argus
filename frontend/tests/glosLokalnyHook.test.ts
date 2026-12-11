// @vitest-environment jsdom
import { act, renderHook, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { CZEKAJ_NA_MOWE_MS, useRozpoznawanieLokalne, useTrybGlosu } from '../src/glosLokalny'

// Atrapy mikrofonu i Web Audio: test sam podaje ramki dźwięku do węzła
type Wezel = { onaudioprocess: ((e: unknown) => void) | null; connect(): void; disconnect(): void }
let wezly: Wezel[] = []
let sciezki: { stop: ReturnType<typeof vi.fn>; onended: (() => void) | null }[] = []
let zgoda: { resolve: () => void }[] = []
let czas = 0

class AtrapaKontekstu {
  sampleRate = 16000
  destination = {}
  state = 'running'
  createMediaStreamSource() { return { connect() {} } }
  createScriptProcessor() {
    const w: Wezel = { onaudioprocess: null, connect() {}, disconnect() {} }
    wezly.push(w)
    return w
  }
  resume() { return Promise.resolve() }
  close() { return Promise.reject(new Error('już zamknięty')) } // błąd przy zamykaniu nie może wyjść na zewnątrz
}

function getUserMedia() {
  return new Promise((resolve) => {
    zgoda.push({
      resolve: () => {
        const s = { stop: vi.fn(), onended: null as (() => void) | null }
        sciezki.push(s)
        resolve({ getTracks: () => [s], getAudioTracks: () => [s] })
      },
    })
  })
}

function ramka(wezel: Wezel, glosnosc: number, ms = 100) {
  czas += ms
  wezel.onaudioprocess?.({ inputBuffer: { getChannelData: () => new Float32Array(1600).fill(glosnosc) } })
}

beforeEach(() => {
  wezly = []; sciezki = []; zgoda = []; czas = 0
  vi.stubGlobal('AudioContext', AtrapaKontekstu)
  vi.spyOn(performance, 'now').mockImplementation(() => czas)
  Object.defineProperty(navigator, 'mediaDevices', { value: { getUserMedia: vi.fn(getUserMedia) }, configurable: true })
  Object.defineProperty(window, 'isSecureContext', { value: true, configurable: true })
})
afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks() })

const hook = (naTekst = vi.fn()) => renderHook(() => useRozpoznawanieLokalne({ naTekst, wlaczone: true }))

describe('useRozpoznawanieLokalne', () => {
  it('dwa szybkie naciśnięcia otwierają mikrofon tylko raz', async () => {
    const { result } = hook()
    act(() => { result.current.sluchajRaz() })
    act(() => { result.current.sluchajRaz() })
    expect(navigator.mediaDevices.getUserMedia).toHaveBeenCalledTimes(1)
    await act(async () => { zgoda[0].resolve() })
    expect(result.current.slucha).toBe(true)
  })

  it('wyłączenie nasłuchu w trakcie pytania o mikrofon zamyka go od razu po zgodzie', async () => {
    const { result } = hook()
    act(() => { result.current.przelaczNasluch() })
    act(() => { result.current.przelaczNasluch() })
    await act(async () => { zgoda[0].resolve() })
    expect(sciezki[0].stop).toHaveBeenCalled()
    expect(result.current.slucha).toBe(false)
    expect(result.current.nasluch).toBe(false)
  })

  it('odłączony mikrofon kończy nasłuch z komunikatem', async () => {
    const { result } = hook()
    act(() => { result.current.przelaczNasluch() })
    await act(async () => { zgoda[0].resolve() })
    act(() => { sciezki[0].onended?.() })
    expect(result.current.slucha).toBe(false)
    expect(result.current.nasluch).toBe(false)
    expect(result.current.blad).toMatch(/mikrofon/i)
  })

  it('jednorazowo samo „Argus” zostawia mikrofon na polecenie, a potem gaśnie po czasie', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, json: async () => ({ tekst: 'Argus.' }) })))
    const naTekst = vi.fn()
    const { result } = hook(naTekst)
    act(() => { result.current.sluchajRaz() })
    await act(async () => { zgoda[0].resolve() })
    const w = wezly[0]
    act(() => { for (let i = 0; i < 5; i++) ramka(w, 0.1); for (let i = 0; i < 10; i++) ramka(w, 0) })
    await waitFor(() => expect(fetch).toHaveBeenCalledTimes(1))
    await act(async () => {})
    expect(result.current.slucha).toBe(true) // czeka na polecenie
    expect(naTekst).not.toHaveBeenCalled()
    act(() => { ramka(w, 0, CZEKAJ_NA_MOWE_MS + 100) })
    expect(result.current.slucha).toBe(false)
    expect(sciezki[0].stop).toHaveBeenCalled()
  })

  it('zwykłe polecenie jednorazowo wysyła tekst i zamyka mikrofon', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, json: async () => ({ tekst: 'która godzina' }) })))
    const naTekst = vi.fn()
    const { result } = hook(naTekst)
    act(() => { result.current.sluchajRaz() })
    await act(async () => { zgoda[0].resolve() })
    const w = wezly[0]
    act(() => { for (let i = 0; i < 5; i++) ramka(w, 0.1); for (let i = 0; i < 10; i++) ramka(w, 0) })
    await waitFor(() => expect(naTekst).toHaveBeenCalledWith('która godzina'))
    expect(result.current.slucha).toBe(false)
  })
})

describe('useTrybGlosu', () => {
  it('nie jest gotowy, dopóki serwer nie odpowie', async () => {
    let odpowiedz: (v: unknown) => void = () => {}
    vi.stubGlobal('fetch', vi.fn(() => new Promise((r) => { odpowiedz = r })))
    const { result } = renderHook(() => useTrybGlosu(true))
    expect(result.current.gotowy).toBe(false)
    await act(async () => { odpowiedz({ ok: true, json: async () => ({ rozpoznawanie: 'whisper', model: 'x' }) }) })
    expect(result.current).toMatchObject({ gotowy: true, rozpoznawanie: 'whisper' })
  })

  it('błąd serwera też kończy czekanie (wtedy Chrome)', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => { throw new Error('brak') }))
    const { result } = renderHook(() => useTrybGlosu(true))
    await waitFor(() => expect(result.current.gotowy).toBe(true))
    expect(result.current.rozpoznawanie).toBe('przegladarka')
  })
})
