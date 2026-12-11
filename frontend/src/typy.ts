export type Stan = 'czuwanie' | 'mysle' | 'mowie'

export type Wezel = {
  id: string
  nazwa: string
  opis: string
  obszar: string
}

// Odpowiada Swiat.do_json() z backendu
export type Swiat = {
  wlasciciel: string
  wezly: Wezel[]
  liczba_wezlow: number
  liczba_polaczen: number
  aktywnosc_24h: number[]
}

export type Wpis = {
  czas: string
  tekst: string
  rodzaj: 'info' | 'ok' | 'akcent'
}

// Fragment z pamięci wiedzy, na którym oparto odpowiedź (backend: rozmowa._zrodlo_do_json)
export type Zrodlo = {
  nr: number // numer odnośnika [nr] w tekście odpowiedzi
  sciezka: string // ścieżka względna pliku w świecie
  obszar: string
  naglowek: string // nagłówek sekcji, z której pochodzi fragment ("" gdy brak)
  cytat: string // początek fragmentu
  wynik: number // trafność 0..1
}

// Mózg do wyboru w HUD (backend: WyborMozgu.opcje)
export type OpcjaMozgu = {
  nazwa: string // lokalny | ollama | claude | atrapa
  etykieta: string
  opis: string // co ten mózg znaczy dla użytkownika (np. czy zużywa limit)
  dostepny: boolean
  powod: string | null // dlaczego niedostępny
}

// Agent (etap 4): zadanie z krokami i prośba o zgodę na krok ryzykowny
export type StatusKroku = 'trwa' | 'czeka' | 'ok' | 'blad' | 'odmowa'

export type KrokZadania = {
  nr: number
  mysl: string
  narzedzie: string | null
  argumenty: Record<string, unknown>
  status: StatusKroku
  wynik: string
}

export type Zadanie = {
  id: string
  tekst: string
  status: 'trwa' | 'koniec' | 'blad'
  kroki: KrokZadania[]
  odpowiedz: string | null
  blad: string | null
  czas_s: number | null
}

export type ProsbaZgody = {
  id: string
  zadanie: string
  krok: number
  narzedzie: string
  argumenty: Record<string, unknown>
  opis: string
}

// Zdarzenia wysyłane przez serwer (pole `typ` rozróżnia rodzaje)
export type Zdarzenie =
  | { typ: 'stan'; stan: Stan }
  | { typ: 'pytanie'; tekst: string }
  | { typ: 'zrodla'; zrodla: Zrodlo[] } // po `pytanie`, przed `fokus` i odpowiedzią
  | { typ: 'fokus'; wezel: string } // tylko gdy pytanie pasuje do węzła świata
  | { typ: 'fragment'; tekst: string }
  | { typ: 'odpowiedz'; tekst: string; czas_s: number }
  | { typ: 'blad'; tekst: string }
  | { typ: 'mozg'; aktualny: string; opcje: OpcjaMozgu[] } // przy połączeniu i po zmianie mózgu
  | ({ typ: 'dziennik' } & Wpis)
  | { typ: 'zadanie_start'; id: string; tekst: string }
  | ({ typ: 'zadanie_krok'; id: string } & KrokZadania)
  | ({ typ: 'zgoda_prosba' } & ProsbaZgody)
  | { typ: 'zadanie_koniec'; id: string; odpowiedz: string; kroki: number; czas_s: number }
  | { typ: 'zadanie_blad'; id: string; tekst: string }

// Odpowiada Graf.do_json() z backendu (/api/graf)
export type RodzajBytu = 'grupa' | 'dokument' | 'narzedzie' | 'pojecie' | 'nazwa'

export type Byt = {
  id: string // g:<prefiks>, d:<wzgledna>, n:<slug>, p:<klucz>, a:<slug>
  nazwa: string
  rodzaj: RodzajBytu
  obszar: string
  waga: number // dokument: liczba fragmentów; pozostałe: liczba dokumentów
}

export type Relacja = {
  od: string
  do: string
  rodzaj: 'zawiera' | 'odwoluje_sie' | 'uzywa' | 'wspomina' | 'podobny' | 'wspolwystepuje'
  waga: number
}

export type GrafDane = {
  byty: Byt[]
  relacje: Relacja[]
  statystyki: { byty: number; relacje: number; pominiete_byty: number }
}
