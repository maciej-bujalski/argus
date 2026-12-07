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

// Zdarzenia wysyłane przez serwer (pole `typ` rozróżnia rodzaje)
export type Zdarzenie =
  | { typ: 'stan'; stan: Stan }
  | { typ: 'pytanie'; tekst: string }
  | { typ: 'zrodla'; zrodla: Zrodlo[] } // po `pytanie`, przed `fokus` i odpowiedzią
  | { typ: 'fokus'; wezel: string } // tylko gdy pytanie pasuje do węzła świata
  | { typ: 'fragment'; tekst: string }
  | { typ: 'odpowiedz'; tekst: string; czas_s: number }
  | { typ: 'blad'; tekst: string }
  | ({ typ: 'dziennik' } & Wpis)
