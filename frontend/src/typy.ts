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

// Zdarzenia wysyłane przez serwer (pole `typ` rozróżnia rodzaje)
export type Zdarzenie =
  | { typ: 'stan'; stan: Stan }
  | { typ: 'pytanie'; tekst: string }
  | { typ: 'fokus'; wezel: string } // tylko gdy pytanie pasuje do węzła świata
  | { typ: 'fragment'; tekst: string }
  | { typ: 'odpowiedz'; tekst: string; czas_s: number }
  | { typ: 'blad'; tekst: string }
  | ({ typ: 'dziennik' } & Wpis)
