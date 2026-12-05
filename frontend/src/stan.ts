export type Stan = 'czuwanie' | 'mysle' | 'mowie'

export type Wezel = {
  id: string
  nazwa: string
  opis: string
  kolor: string
  kat: number
  promien: number
  wysokosc: number
}

// Przykładowy "świat": w docelowej aplikacji wczytany z grafu wiedzy
export const WEZLY: Wezel[] = [
  // kat 0..π = przód sceny (niżej), π..2π = tył (wyżej), żeby etykiety nie wchodziły na rdzeń
  { id: 'energia', nazwa: 'Energia PL', opis: 'prognoza · 4 modele', kolor: '#5fd8ff', kat: 0.2, promien: 4.0, wysokosc: -0.6 },
  { id: 'paczkomaty', nazwa: 'Paczkomaty', opis: 'popyt · LightGBM', kolor: '#ff3352', kat: 1.05, promien: 4.2, wysokosc: -1.9 },
  { id: 'notatki', nazwa: 'Notatki', opis: '48 plików', kolor: '#9fe8ff', kat: 2.2, promien: 4.1, wysokosc: -1.5 },
  { id: 'kariera', nazwa: 'Kariera', opis: 'InPost · Allegro', kolor: '#b99bff', kat: 3.05, promien: 4.0, wysokosc: 0.2 },
  { id: 'cv', nazwa: 'CV', opis: 'wersja 7', kolor: '#b99bff', kat: 3.9, promien: 4.0, wysokosc: 2.0 },
  { id: 'skarbowy', nazwa: 'Desk skarbowy', opis: 'analiza · SQL', kolor: '#5fd8ff', kat: 4.75, promien: 4.2, wysokosc: 2.5 },
  { id: 'internet', nazwa: 'Internet', opis: 'wyszukiwanie', kolor: '#ffb347', kat: 5.6, promien: 4.0, wysokosc: 1.5 },
]
