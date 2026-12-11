// Rozpoznawanie mowy lokalnie: przeglądarka nagrywa mikrofon, sama wykrywa początek i koniec wypowiedzi,
// a nagranie (float32, 16 kHz) idzie do Whispera na tym komputerze: POST /api/rozpoznaj.
// Ten sam interfejs co useRozpoznawanie z glos.ts, więc HUD nie musi wiedzieć, które działa.
import { useCallback, useEffect, useRef, useState } from 'react'
import { wyodrebnijPolecenie } from './glos'

export const CZESTOTLIWOSC = 16000
const RAMKA = 4096 // próbek na ramkę z mikrofonu (~85 ms przy 48 kHz)
const CZEKAJ_NA_MOWE_MS = 8000 // tryb jednorazowy: tyle czekamy, aż ktoś zacznie mówić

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

export function useRozpoznawanieLokalne({ naTekst, wlaczone }: Opcje) {
  const dostepne = wlaczone && typeof navigator !== 'undefined' && !!navigator.mediaDevices?.getUserMedia
    && typeof window !== 'undefined' && window.isSecureContext
  const [slucha, setSlucha] = useState(false)
  const [nasluch, setNasluch] = useState(false)
  const [blad, setBlad] = useState<string | null>(null)
  const naTekstRef = useRef(naTekst)
  naTekstRef.current = naTekst
  const stan = useRef({ raz: false, czeka: false, nasluch: false })
  const sprzet = useRef<{ strumien: MediaStream; kontekst: AudioContext; wezel: ScriptProcessorNode } | null>(null)

  const wylacz = useCallback(() => {
    const s = sprzet.current
    sprzet.current = null
    if (!s) return
    s.wezel.disconnect()
    s.strumien.getTracks().forEach((t) => t.stop())
    void s.kontekst.close()
    setSlucha(false)
  }, [])

  const obsluz = useCallback((tekst: string) => {
    const d = decyzjaPoTekscie(tekst, stan.current)
    stan.current.czeka = d.czeka
    if (d.polecenie) naTekstRef.current(d.polecenie)
  }, [])

  const wlacz = useCallback(async () => {
    if (sprzet.current) return
    try {
      const strumien = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, channelCount: 1 } })
      const kontekst = new AudioContext()
      const zrodlo = kontekst.createMediaStreamSource(strumien)
      const wezel = kontekst.createScriptProcessor(RAMKA, 1, 1)
      const detektor = new DetektorMowy()
      let kawalki: Float32Array[] = []
      const start = performance.now()
      wezel.onaudioprocess = (e) => {
        // ARGUS mówi: nie słuchamy samego siebie
        if (typeof speechSynthesis !== 'undefined' && speechSynthesis.speaking) return
        const ramka = new Float32Array(e.inputBuffer.getChannelData(0))
        const teraz = performance.now()
        const zd = detektor.ramka(rms(ramka), teraz)
        if (zd === 'start') kawalki = []
        if (zd === 'start' || (kawalki.length && zd === null)) kawalki.push(ramka)
        if (zd === 'odrzuc') kawalki = []
        if (zd === 'koniec') {
          const calosc = new Float32Array(kawalki.reduce((n, k) => n + k.length, 0))
          let o = 0
          for (const k of kawalki) { calosc.set(k, o); o += k.length }
          kawalki = []
          const raz = stan.current.raz && !stan.current.czeka
          if (raz && !stan.current.nasluch) wylacz() // jednorazowo: mikrofon gaśnie od razu
          wyslijDoWhispera(przeprobkuj(calosc, kontekst.sampleRate))
            .then((t) => { obsluz(t); if (!stan.current.czeka) stan.current.raz = false })
            .catch(() => setBlad('Lokalne rozpoznawanie mowy nie odpowiada'))
        }
        if (stan.current.raz && !stan.current.nasluch && kawalki.length === 0 && teraz - start > CZEKAJ_NA_MOWE_MS) {
          stan.current.raz = false
          wylacz()
        }
      }
      zrodlo.connect(wezel)
      wezel.connect(kontekst.destination)
      sprzet.current = { strumien, kontekst, wezel }
      setSlucha(true)
    } catch {
      stan.current = { raz: false, czeka: false, nasluch: false }
      setNasluch(false)
      setBlad('Brak dostępu do mikrofonu')
    }
  }, [obsluz, wylacz])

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
      stan.current.nasluch = false
      setNasluch(false)
      wylacz()
    } else {
      stan.current.nasluch = true
      setBlad(null)
      setNasluch(true)
      void wlacz()
    }
  }, [dostepne, wlacz, wylacz])

  useEffect(() => () => wylacz(), [wylacz])

  return { slucha, nasluch, przelaczNasluch, sluchajRaz, dostepne, blad }
}

/** Którego rozpoznawania używa serwer (GET /api/glos). */
export function useTrybGlosu(polaczony: boolean) {
  const [tryb, setTryb] = useState<{ rozpoznawanie: string; model: string | null }>({ rozpoznawanie: 'przegladarka', model: null })
  useEffect(() => {
    if (!polaczony) return
    let zywy = true
    fetch('/api/glos')
      .then((o) => (o.ok ? o.json() : null))
      .then((d) => { if (zywy && d) setTryb(d) })
      .catch(() => {})
    return () => { zywy = false }
  }, [polaczony])
  return tryb
}
