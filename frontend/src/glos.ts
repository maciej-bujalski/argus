// Głos w przeglądarce: synteza mowy (powiedz) i rozpoznawanie (useRozpoznawanie, Web Speech API).
import { useCallback, useEffect, useRef, useState } from 'react'

// "argusie" przed "argus", żeby dopasowało się w całości (inaczej zostałoby "ie")
const SLOWO_BUDZACE = /argusie|argus|argos/i
const LIMIT_MOWY_MS = 30000

// Zwraca polecenie po słowie budzącym, "" gdy samo słowo, null gdy go nie ma.
export function wyodrebnijPolecenie(tekst: string): string | null {
  const m = SLOWO_BUDZACE.exec(tekst)
  if (!m) return null
  return tekst
    .slice(m.index + m[0].length)
    .replace(/^[\s,.:;!?-]+/, '')
    .trim()
}

// ?bezglosu=1 wyłącza syntezę mowy (testy e2e): powiedz kończy się od razu
function bezGlosu(): boolean {
  return typeof location !== 'undefined' && new URLSearchParams(location.search).get('bezglosu') === '1'
}

export function syntezaDostepna(): boolean {
  return typeof window !== 'undefined' && 'speechSynthesis' in window && typeof SpeechSynthesisUtterance !== 'undefined'
}

// Odnośniki do źródeł ("[1]") są dla oczu, nie dla ucha: synteza czytałaby "nawias jeden"
export function tekstDoMowy(tekst: string): string {
  return tekst.replace(/\s*\[\d+\]/g, '')
}

export function powiedz(tekst: string): Promise<void> {
  return new Promise<void>((gotowe) => {
    if (bezGlosu() || !syntezaDostepna()) return gotowe()
    speechSynthesis.cancel()
    const u = new SpeechSynthesisUtterance(tekstDoMowy(tekst))
    u.lang = 'pl-PL'
    u.rate = 1.02
    u.pitch = 0.8
    const pl = speechSynthesis.getVoices().filter((g) => g.lang.toLowerCase().startsWith('pl'))
    u.voice = pl.find((g) => /krzysztof|male|mężczyzna/i.test(g.name)) ?? pl[0] ?? null
    const limit = setTimeout(() => { speechSynthesis.cancel(); gotowe() }, LIMIT_MOWY_MS)
    u.onend = u.onerror = () => { clearTimeout(limit); gotowe() }
    speechSynthesis.speak(u)
  })
}

/* ---------- rozpoznawanie mowy ---------- */
// Minimalne typy (TypeScript nie ma ich w standardowych bibliotekach)
type Wynik = { isFinal: boolean; 0: { transcript: string } }
type ZdarzenieWyniku = { resultIndex: number; results: ArrayLike<Wynik> }
type Rozpoznawanie = {
  lang: string
  continuous: boolean
  interimResults: boolean
  onresult: ((e: ZdarzenieWyniku) => void) | null
  onend: (() => void) | null
  onerror: ((e: { error: string }) => void) | null
  start(): void
  abort(): void
}
type Konstruktor = new () => Rozpoznawanie

function konstruktor(): Konstruktor | null {
  if (typeof window === 'undefined') return null
  const w = window as unknown as { SpeechRecognition?: Konstruktor; webkitSpeechRecognition?: Konstruktor }
  return w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null
}

function opisBledu(kod: string): string {
  if (kod === 'not-allowed' || kod === 'service-not-allowed') return 'Brak dostępu do mikrofonu'
  if (kod === 'audio-capture') return 'Nie znaleziono mikrofonu'
  if (kod === 'network') return 'Usługa rozpoznawania mowy niedostępna'
  return 'Błąd rozpoznawania mowy'
}

type Opcje = { naTekst(t: string): void; slowoBudzace: 'argus' }

export function useRozpoznawanie({ naTekst }: Opcje) {
  const Ctor = konstruktor()
  const dostepne = Ctor !== null
  const [slucha, setSlucha] = useState(false)
  const [nasluch, setNasluch] = useState(false)
  const [blad, setBlad] = useState<string | null>(null)

  const nasluchRef = useRef(false)
  const razRef = useRef(false)
  const czekaRef = useRef(false) // po samym słowie budzącym następna wypowiedź to polecenie
  const aktualne = useRef<Rozpoznawanie | null>(null)
  const naTekstRef = useRef(naTekst)
  naTekstRef.current = naTekst
  const uruchomRef = useRef<() => void>(() => {})

  const obsluz = useCallback((tekst: string) => {
    if (!tekst) return
    if (czekaRef.current) {
      czekaRef.current = false
      naTekstRef.current(tekst)
      return
    }
    const polecenie = wyodrebnijPolecenie(tekst)
    if (polecenie === null) {
      // w trybie jednorazowym użytkownik mówi do nas wprost, słowo budzące niepotrzebne
      if (razRef.current) naTekstRef.current(tekst)
      return
    }
    if (polecenie === '') czekaRef.current = true
    else naTekstRef.current(polecenie)
  }, [])

  const uruchom = useCallback(() => {
    if (!Ctor) return
    const rec = new Ctor()
    rec.lang = 'pl-PL'
    rec.interimResults = false
    rec.continuous = nasluchRef.current && !razRef.current
    rec.onresult = (e) => {
      for (let i = e.resultIndex; i < e.results.length; i++) {
        if (e.results[i].isFinal) obsluz(e.results[i][0].transcript.trim())
      }
    }
    rec.onerror = (e) => {
      // "no-speech" i "aborted" są normalne; reszta (mikrofon, sieć) kończy nasłuch, żeby nie restartować w pętli
      if (e.error === 'no-speech' || e.error === 'aborted') return
      nasluchRef.current = false
      razRef.current = false
      czekaRef.current = false
      setNasluch(false)
      setBlad(opisBledu(e.error))
    }
    rec.onend = () => {
      if (aktualne.current !== rec) return // zastąpione nowym
      aktualne.current = null
      if (razRef.current && czekaRef.current) return uruchomRef.current() // czekamy na polecenie po słowie
      razRef.current = false
      if (nasluchRef.current) setTimeout(() => { if (nasluchRef.current && !aktualne.current) uruchomRef.current() }, 300)
      else setSlucha(false)
    }
    aktualne.current = rec
    try { rec.start(); setSlucha(true) } catch { aktualne.current = null; setSlucha(false) }
  }, [Ctor, obsluz])
  uruchomRef.current = uruchom

  const zatrzymaj = useCallback(() => {
    const r = aktualne.current
    aktualne.current = null
    r?.abort()
    setSlucha(false)
  }, [])

  const przelaczNasluch = useCallback(() => {
    if (!dostepne) return
    if (nasluchRef.current) {
      nasluchRef.current = false
      setNasluch(false)
      if (!razRef.current) zatrzymaj()
    } else {
      nasluchRef.current = true
      setBlad(null)
      setNasluch(true)
      if (!aktualne.current) uruchom()
    }
  }, [dostepne, uruchom, zatrzymaj])

  const sluchajRaz = useCallback(() => {
    if (!dostepne) return
    zatrzymaj()
    setBlad(null)
    razRef.current = true
    czekaRef.current = false
    uruchom()
  }, [dostepne, uruchom, zatrzymaj])

  useEffect(() => () => {
    nasluchRef.current = false
    razRef.current = false
    const r = aktualne.current
    aktualne.current = null
    r?.abort()
  }, [])

  return { slucha, nasluch, przelaczNasluch, sluchajRaz, dostepne, blad }
}
