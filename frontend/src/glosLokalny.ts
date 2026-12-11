// Rozpoznawanie mowy lokalnie: przeglądarka nagrywa mikrofon, sama wykrywa początek i koniec wypowiedzi,
// a nagranie (float32, 16 kHz) idzie do Whispera na tym komputerze: POST /api/rozpoznaj.
// Ten sam interfejs co useRozpoznawanie z glos.ts, więc HUD nie musi wiedzieć, które działa.
import { useCallback, useEffect, useRef, useState } from 'react'
import { wyodrebnijPolecenie } from './glos'

export const CZESTOTLIWOSC = 16000
const RAMKA = 4096 // próbek na ramkę z mikrofonu (~85 ms przy 48 kHz)
export const CZEKAJ_NA_MOWE_MS = 8000 // tyle czekamy, aż ktoś zacznie mówić (jednorazowo albo po samym „Argus”)

export function rms(probki: Float32Array): number {
  if (probki.length === 0) return 0
  let suma = 0
  for (const p of probki) suma += p * p
  return Math.sqrt(suma / probki.length)
}

// Proste przepróbkowanie liniowe (wystarcza dla mowy; Whisper i tak pracuje na 16 kHz)
export function przeprobkuj(probki: Float32Array, z: number, na = CZESTOTLIWOSC): Float32Array {
  if (z === na) return probki
  const stosunek = z / na
  const wynik = new Float32Array(Math.floor(probki.length / stosunek))
  for (let i = 0; i < wynik.length; i++) {
    const poz = i * stosunek
    const a = Math.floor(poz)
    const b = Math.min(a + 1, probki.length - 1)
    wynik[i] = probki[a] + (probki[b] - probki[a]) * (poz - a)
  }
  return wynik
}

export type ZdarzenieMowy = 'start' | 'koniec' | 'odrzuc' | null

/** Wykrywanie mowy po głośności: próg dopasowuje się do szumu tła (np. wentylatora). */
export class DetektorMowy {
  szum = 0.005
  private poczatek: number | null = null
  private ostatniGlos = 0
  private o: { minMowyMs: number; ciszaMs: number; maksMs: number }
  constructor(opcje: Partial<{ minMowyMs: number; ciszaMs: number; maksMs: number }> = {}) {
    this.o = { minMowyMs: 250, ciszaMs: 700, maksMs: 15000, ...opcje }
  }

  get prog(): number {
    return Math.max(0.012, this.szum * 3)
  }

  /** Porzuca zaczętą wypowiedź (np. gdy ARGUS zaczął mówić); poziom szumu zostaje. */
  przerwij(): void {
    this.poczatek = null
  }

  ramka(glosnosc: number, czasMs: number): ZdarzenieMowy {
    const glos = glosnosc > this.prog
    if (this.poczatek === null) {
      if (!glos) {
        this.szum = this.szum * 0.95 + glosnosc * 0.05 // tło uczy się tylko w ciszy
        return null
      }
      this.poczatek = czasMs
      this.ostatniGlos = czasMs
      return 'start'
    }
    if (glos) this.ostatniGlos = czasMs
    const trwa = czasMs - this.poczatek
    if (czasMs - this.ostatniGlos >= this.o.ciszaMs || trwa >= this.o.maksMs) {
      const mowa = this.ostatniGlos - this.poczatek
      this.poczatek = null
      // „mowa” bez przerwy do limitu to najpewniej głośne tło: od teraz traktujemy ją jak szum
      if (trwa >= this.o.maksMs) this.szum = Math.max(this.szum, glosnosc)
      return mowa >= this.o.minMowyMs || trwa >= this.o.maksMs ? 'koniec' : 'odrzuc'
    }
    return null
  }
}

/** Co zrobić z rozpoznanym tekstem: polecenie po słowie „Argus”, czekanie na polecenie albo nic. */
export function decyzjaPoTekscie(tekst: string, s: { raz: boolean; czeka: boolean }): { polecenie: string | null; czeka: boolean } {
  if (!tekst.trim()) return { polecenie: null, czeka: s.czeka }
  if (s.czeka) return { polecenie: tekst.trim(), czeka: false }
  const po = wyodrebnijPolecenie(tekst)
  if (po === null) return { polecenie: s.raz ? tekst.trim() : null, czeka: false }
  if (po.replace(/[.!?…]+$/, '') === '') return { polecenie: null, czeka: true }
  return { polecenie: po, czeka: false }
}

async function wyslijDoWhispera(probki: Float32Array): Promise<string> {
  const odp = await fetch('/api/rozpoznaj', { method: 'POST', headers: { 'Content-Type': 'application/octet-stream' }, body: probki.buffer as ArrayBuffer })
  if (!odp.ok) throw new Error(`rozpoznawanie ${odp.status}`)
  return ((await odp.json()) as { tekst: string }).tekst
}

type Opcje = { naTekst(t: string): void; wlaczone: boolean }
type Sprzet = { strumien: MediaStream; kontekst: AudioContext; wezel: ScriptProcessorNode }

export function useRozpoznawanieLokalne({ naTekst, wlaczone }: Opcje) {
  const dostepne = wlaczone && typeof navigator !== 'undefined' && !!navigator.mediaDevices?.getUserMedia
    && typeof window !== 'undefined' && window.isSecureContext
  const [slucha, setSlucha] = useState(false)
  const [nasluch, setNasluch] = useState(false)
  const [blad, setBlad] = useState<string | null>(null)
  const naTekstRef = useRef(naTekst)
  naTekstRef.current = naTekst
  // raz: jednorazowe słuchanie (spacja), czeka: było samo „Argus”, czekamy na polecenie od czekaOd,
  // wynik: nagranie poszło do Whispera, w tym czasie nie zbieramy nowego
  const stan = useRef({ raz: false, czeka: false, czekaOd: 0, nasluch: false, wynik: false })
  const sprzet = useRef<Sprzet | null>(null)
  // Każde otwarcie mikrofonu dostaje numer; wyłączenie go podbija. Zgoda na mikrofon przychodzi asynchronicznie,
  // więc gdy w międzyczasie ktoś wyłączył (albo włączył drugi raz), spóźniony strumień od razu zamykamy.
  const pokolenie = useRef(0)
  const otwiera = useRef(false)

  const wylacz = useCallback(() => {
    pokolenie.current++
    otwiera.current = false
    const s = sprzet.current
    sprzet.current = null
    setSlucha(false)
    if (!s) return
    s.wezel.onaudioprocess = null
    s.wezel.disconnect()
    s.strumien.getTracks().forEach((t) => t.stop())
    s.kontekst.close().catch(() => {})
  }, [])

  const zakonczNasluch = useCallback((komunikat: string | null) => {
    stan.current = { raz: false, czeka: false, czekaOd: 0, nasluch: false, wynik: false }
    setNasluch(false)
    wylacz()
    if (komunikat) setBlad(komunikat)
  }, [wylacz])

  const wlacz = useCallback(async () => {
    if (sprzet.current || otwiera.current) return
    otwiera.current = true
    const moje = ++pokolenie.current
    let strumien: MediaStream
    try {
      strumien = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, channelCount: 1 } })
    } catch {
      if (moje === pokolenie.current) zakonczNasluch('Brak dostępu do mikrofonu')
      return
    }
    if (moje !== pokolenie.current) {
      strumien.getTracks().forEach((t) => t.stop()) // wyłączono, zanim przyszła zgoda
      return
    }
    otwiera.current = false
    const kontekst = new AudioContext()
    void kontekst.resume?.().catch(() => {}) // Safari tworzy kontekst wstrzymany
    const zrodlo = kontekst.createMediaStreamSource(strumien)
    const wezel = kontekst.createScriptProcessor(RAMKA, 1, 1)
    const detektor = new DetektorMowy()
    let kawalki: Float32Array[] = []
    let start = performance.now()
    const jednorazowo = () => stan.current.raz && !stan.current.nasluch

    const poWyniku = (tekst: string) => {
      if (moje !== pokolenie.current) return
      stan.current.wynik = false
      const d = decyzjaPoTekscie(tekst, stan.current)
      if (d.czeka && !stan.current.czeka) stan.current.czekaOd = performance.now()
      stan.current.czeka = d.czeka
      if (d.polecenie) naTekstRef.current(d.polecenie)
      if (!jednorazowo()) return
      if (d.czeka) start = performance.now() // samo „Argus”: słuchamy dalej na polecenie
      else { stan.current.raz = false; wylacz() }
    }

    wezel.onaudioprocess = (e) => {
      const teraz = performance.now()
      // ARGUS mówi albo czekamy na Whispera: nie zbieramy dźwięku i porzucamy zaczętą wypowiedź
      if ((typeof speechSynthesis !== 'undefined' && speechSynthesis.speaking) || stan.current.wynik) {
        kawalki = []
        detektor.przerwij()
        start = teraz
        return
      }
      const ramka = new Float32Array(e.inputBuffer.getChannelData(0))
      const zd = detektor.ramka(rms(ramka), teraz)
      if (zd === 'start') kawalki = []
      if (zd === 'start' || (kawalki.length && zd === null)) kawalki.push(ramka)
      if (zd === 'odrzuc') kawalki = []
      if (zd === 'koniec') {
        const calosc = new Float32Array(kawalki.reduce((n, k) => n + k.length, 0))
        let o = 0
        for (const k of kawalki) { calosc.set(k, o); o += k.length }
        kawalki = []
        stan.current.wynik = true
        wyslijDoWhispera(przeprobkuj(calosc, kontekst.sampleRate))
          .then(poWyniku)
          .catch(() => {
            if (moje !== pokolenie.current) return
            stan.current.wynik = false
            setBlad('Lokalne rozpoznawanie mowy nie odpowiada')
            if (jednorazowo()) { stan.current.raz = false; wylacz() }
          })
        return
      }
      if (kawalki.length) return
      // Nikt nie mówi: po „Argus” czekamy na polecenie ograniczony czas, jednorazowo tak samo na początek mowy
      if (stan.current.czeka && teraz - stan.current.czekaOd > CZEKAJ_NA_MOWE_MS) stan.current.czeka = false
      if (jednorazowo() && teraz - start > CZEKAJ_NA_MOWE_MS) {
        stan.current.raz = false
        stan.current.czeka = false
        wylacz()
      }
    }
    // Odłączony mikrofon (słuchawki, Bluetooth) kończy strumień: bez tego wskaźnik świeciłby dalej
    for (const t of strumien.getAudioTracks()) {
      t.onended = () => { if (moje === pokolenie.current) zakonczNasluch('Mikrofon został odłączony') }
    }
    zrodlo.connect(wezel)
    wezel.connect(kontekst.destination)
    sprzet.current = { strumien, kontekst, wezel }
    setSlucha(true)
  }, [wylacz, zakonczNasluch])

  const sluchajRaz = useCallback(() => {
    if (!dostepne) return
    setBlad(null)
    stan.current.raz = true
    stan.current.czeka = false
    void wlacz()
  }, [dostepne, wlacz])

  const przelaczNasluch = useCallback(() => {
    if (!dostepne) return
    if (stan.current.nasluch) {
      zakonczNasluch(null)
    } else {
      stan.current.nasluch = true
      setBlad(null)
      setNasluch(true)
      void wlacz()
    }
  }, [dostepne, wlacz, zakonczNasluch])

  useEffect(() => () => wylacz(), [wylacz])

  return { slucha, nasluch, przelaczNasluch, sluchajRaz, dostepne, blad }
}

/** Którego rozpoznawania używa serwer (GET /api/glos). gotowy: serwer już odpowiedział (albo nie odpowie). */
/** Silnik na serwerze (Whisper na Macu, faster-whisper albo Groq w chmurze): nagrywamy i wysyłamy na /api/rozpoznaj. */
export function rozpoznawanieNaSerwerze(tryb: string): boolean {
  return tryb !== 'przegladarka'
}

export function useTrybGlosu(polaczony: boolean) {
  const [tryb, setTryb] = useState<{ rozpoznawanie: string; model: string | null; gotowy: boolean }>(
    { rozpoznawanie: 'przegladarka', model: null, gotowy: false },
  )
  useEffect(() => {
    if (!polaczony) return
    let zywy = true
    fetch('/api/glos')
      .then((o) => (o.ok ? o.json() : null))
      .catch(() => null)
      .then((d) => { if (zywy) setTryb((t) => ({ ...t, ...(d ?? {}), gotowy: true })) })
    return () => { zywy = false }
  }, [polaczony])
  return tryb
}
