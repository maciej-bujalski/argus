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
