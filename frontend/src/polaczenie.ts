import { useCallback, useEffect, useReducer, useRef, useState } from 'react'
import type { KrokZadania, OpcjaMozgu, ProsbaZgody, Stan, Swiat, Wpis, Zadanie, Zdarzenie, Zrodlo } from './typy'

export type StanAplikacji = {
  polaczony: boolean
  stan: Stan
  fokus: string | null
  pytanie: string
  odpowiedz: string
  czasOdpowiedzi: number | null
  wymiany: number
  dziennik: Wpis[]
  blad: string | null
  zrodla: Zrodlo[] // źródła ostatniego pytania
  zadanoPytanie: boolean // czy w tej sesji padło już jakieś pytanie (pusty stan panelu źródeł)
  mozg: { aktualny: string; opcje: OpcjaMozgu[] } | null // null: serwer nie przysłał (offline albo bez wyboru)
  zadanie: Zadanie | null // ostatnie zadanie agenta (widok Live)
  prosba: ProsbaZgody | null // krok czekający na zgodę
}

export const stanPoczatkowy: StanAplikacji = {
  polaczony: false,
  stan: 'czuwanie',
  fokus: null,
  pytanie: '',
  odpowiedz: '',
  czasOdpowiedzi: null,
  wymiany: 0,
  dziennik: [],
  blad: null,
  zrodla: [],
  zadanoPytanie: false,
  mozg: null,
  zadanie: null,
  prosba: null,
}

type Akcja = Zdarzenie | { typ: 'polaczono' } | { typ: 'rozlaczono' }

const MAX_WPISOW = 9
const PONOW_MS = 2000

// Lokalny czas HH:MM:SS (do wpisów tworzonych po stronie przeglądarki)
function czasLokalny(): string {
  const d = new Date()
  const p = (n: number) => String(n).padStart(2, '0')
  return `${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`
}

function dodajWpis(dziennik: Wpis[], wpis: Wpis): Wpis[] {
  return [wpis, ...dziennik].slice(0, MAX_WPISOW)
}

// Reduktor: z poprzedniego stanu i zdarzenia liczy nowy stan, bez efektów ubocznych.
export function reduktor(s: StanAplikacji, z: Akcja): StanAplikacji {
  switch (z.typ) {
    case 'polaczono':
      return { ...s, polaczony: true }
    case 'rozlaczono': {
      // zadanie po stronie serwera ginie razem z połączeniem
      const zadanie = s.zadanie?.status === 'trwa' ? { ...s.zadanie, status: 'blad' as const, blad: 'Połączenie z rdzeniem zerwane.' } : s.zadanie
      return { ...s, polaczony: false, stan: 'czuwanie', mozg: null, prosba: null, zadanie }
    }
    case 'zadanie_start':
      return {
        ...s,
        zadanie: { id: z.id, tekst: z.tekst, status: 'trwa', kroki: [], odpowiedz: null, blad: null, czas_s: null },
        prosba: null,
        dziennik: dodajWpis(s.dziennik, { czas: czasLokalny(), tekst: `Zadanie: ${z.tekst}`, rodzaj: 'akcent' }),
      }
    case 'zadanie_krok': {
      if (s.zadanie?.id !== z.id) return s
      const krok: KrokZadania = { nr: z.nr, mysl: z.mysl, narzedzie: z.narzedzie, argumenty: z.argumenty ?? {}, status: z.status, wynik: z.wynik ?? '' }
      const kroki = s.zadanie.kroki.some((k) => k.nr === z.nr)
        ? s.zadanie.kroki.map((k) => (k.nr === z.nr ? krok : k))
        : [...s.zadanie.kroki, krok]
      const prosba = s.prosba && s.prosba.krok === z.nr && z.status !== 'czeka' ? null : s.prosba
      return { ...s, zadanie: { ...s.zadanie, kroki }, prosba }
    }
    case 'zgoda_prosba':
      if (s.zadanie?.id !== z.zadanie) return s
      return {
        ...s,
        prosba: { id: z.id, zadanie: z.zadanie, krok: z.krok, narzedzie: z.narzedzie, argumenty: z.argumenty ?? {}, opis: z.opis },
        dziennik: dodajWpis(s.dziennik, { czas: czasLokalny(), tekst: 'Krok czeka na Twoją zgodę', rodzaj: 'akcent' }),
      }
    case 'zadanie_koniec':
      if (s.zadanie?.id !== z.id) return s
      return {
        ...s,
        zadanie: { ...s.zadanie, status: 'koniec', odpowiedz: z.odpowiedz, czas_s: z.czas_s },
        prosba: null,
        dziennik: dodajWpis(s.dziennik, { czas: czasLokalny(), tekst: `Zadanie wykonane w ${String(z.czas_s).replace('.', ',')} s`, rodzaj: 'ok' }),
      }
    case 'zadanie_blad':
      if (s.zadanie?.id !== z.id) return s
      return {
        ...s,
        zadanie: { ...s.zadanie, status: 'blad', blad: z.tekst },
        prosba: null,
        dziennik: dodajWpis(s.dziennik, { czas: czasLokalny(), tekst: `Zadanie: ${z.tekst}`, rodzaj: 'akcent' }),
      }
    case 'stan':
      return { ...s, stan: z.stan }
    case 'pytanie':
      // fokus czyścimy: serwer wysyła `fokus` tylko, gdy pytanie pasuje do węzła świata
      // źródła też: należą do poprzedniego pytania
      return { ...s, pytanie: z.tekst, odpowiedz: '', blad: null, fokus: null, zrodla: [], zadanoPytanie: true }
    case 'zrodla':
      return { ...s, zrodla: Array.isArray(z.zrodla) ? z.zrodla : [] }
    case 'fokus':
      return { ...s, fokus: z.wezel }
    case 'fragment':
      return { ...s, odpowiedz: s.odpowiedz + z.tekst }
    case 'odpowiedz':
      return { ...s, odpowiedz: z.tekst, czasOdpowiedzi: z.czas_s, wymiany: s.wymiany + 1 }
    case 'blad':
      return {
        ...s,
        blad: z.tekst,
        dziennik: dodajWpis(s.dziennik, { czas: czasLokalny(), tekst: z.tekst, rodzaj: 'akcent' }),
      }
    case 'mozg':
      return { ...s, mozg: { aktualny: z.aktualny, opcje: Array.isArray(z.opcje) ? z.opcje : [] } }
    case 'dziennik':
      return { ...s, dziennik: dodajWpis(s.dziennik, { czas: z.czas, tekst: z.tekst, rodzaj: z.rodzaj }) }
    default:
      return s
  }
}

const TYPY = ['stan', 'pytanie', 'zrodla', 'fokus', 'fragment', 'odpowiedz', 'blad', 'dziennik', 'mozg',
  'zadanie_start', 'zadanie_krok', 'zgoda_prosba', 'zadanie_koniec', 'zadanie_blad']

function czyZdarzenie(x: unknown): x is Zdarzenie {
  return (
    typeof x === 'object' &&
    x !== null &&
    typeof (x as { typ?: unknown }).typ === 'string' &&
    TYPY.includes((x as { typ: string }).typ)
  )
}

function adresWs(): string {
  const protokol = location.protocol === 'https:' ? 'wss:' : 'ws:'
  return `${protokol}//${location.host}/ws`
}

export function usePolaczenie() {
  const [s, dispatch] = useReducer(reduktor, stanPoczatkowy)
  const [swiat, setSwiat] = useState<Swiat | null>(null)
  const gniazdo = useRef<WebSocket | null>(null)
  const swiatPobrany = useRef(false)

  const pobierzSwiat = useCallback(async () => {
    if (swiatPobrany.current) return
    swiatPobrany.current = true // także w trakcie pobierania, żeby dwa równoległe żądania nie podmieniały świata
    try {
      const odp = await fetch('/api/swiat')
      if (!odp.ok) throw new Error('swiat')
      setSwiat((await odp.json()) as Swiat)
    } catch {
      swiatPobrany.current = false // backend jeszcze niedostępny: spróbujemy przy następnym połączeniu
    }
  }, [])

  useEffect(() => {
    let zywy = true
    let licznik: ReturnType<typeof setTimeout> | undefined

    const polacz = () => {
      const ws = new WebSocket(adresWs())
      gniazdo.current = ws
      ws.onopen = () => {
        dispatch({ typ: 'polaczono' })
        void pobierzSwiat()
      }
      ws.onmessage = (e) => {
        try {
          const dane: unknown = JSON.parse(e.data as string)
          if (czyZdarzenie(dane)) dispatch(dane)
        } catch {
          // uszkodzona wiadomość: pomijamy
        }
      }
      ws.onclose = () => {
        if (!zywy) return
        dispatch({ typ: 'rozlaczono' })
        licznik = setTimeout(polacz, PONOW_MS)
      }
    }

    polacz()
    void pobierzSwiat()
    return () => {
      zywy = false
      clearTimeout(licznik)
      const ws = gniazdo.current
      if (ws) {
        ws.onclose = null
        ws.close()
      }
    }
  }, [pobierzSwiat])

  const wyslij = useCallback((obiekt: object) => {
    const ws = gniazdo.current
    if (ws && ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify(obiekt))
  }, [])

  const zapytaj = useCallback((tekst: string) => wyslij({ typ: 'zapytaj', tekst }), [wyslij])
  const reset = useCallback(() => wyslij({ typ: 'reset' }), [wyslij])
  const mowienieKoniec = useCallback(() => wyslij({ typ: 'mowienie_koniec' }), [wyslij])
  const zmienMozg = useCallback((nazwa: string) => wyslij({ typ: 'mozg', nazwa }), [wyslij])

  const zlecZadanie = useCallback((tekst: string) => wyslij({ typ: 'zadanie', tekst }), [wyslij])
  const zgoda = useCallback((id: string, decyzja: boolean) => wyslij({ typ: 'zgoda', id, decyzja }), [wyslij])
  const zatrzymajZadanie = useCallback(() => wyslij({ typ: 'zadanie_stop' }), [wyslij])

  return { ...s, swiat, zapytaj, reset, mowienieKoniec, zmienMozg, zlecZadanie, zgoda, zatrzymajZadanie }
}

/** Co powiedzieć, gdy rdzeń nie odpowiada: zależy od tego, skąd otwarto HUD (ten komputer, sieć domowa, chmura). */
export function komunikatOffline(host: string): string {
  if (host === 'localhost' || host === '127.0.0.1' || host === '[::1]') {
    return 'Rdzeń jest offline, sir. Uruchom serwer na porcie 8765.'
  }
  if (host.endsWith('.ts.net')) {
    return 'Nie mogę połączyć się z serwerem, sir. Sprawdź internet i czy Tailscale jest włączony.'
  }
  return 'Nie mogę połączyć się z rdzeniem, sir. Czy ARGUS działa na komputerze w tej sieci?'
}
