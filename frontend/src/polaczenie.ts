import { useCallback, useEffect, useReducer, useRef, useState } from 'react'
import type { OpcjaMozgu, Stan, Swiat, Wpis, Zdarzenie, Zrodlo } from './typy'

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
    case 'rozlaczono':
      return { ...s, polaczony: false, stan: 'czuwanie', mozg: null }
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

const TYPY = ['stan', 'pytanie', 'zrodla', 'fokus', 'fragment', 'odpowiedz', 'blad', 'dziennik', 'mozg']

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

  return { ...s, swiat, zapytaj, reset, mowienieKoniec, zmienMozg }
}
