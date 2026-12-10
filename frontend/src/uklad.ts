// Układ węzłów świata na scenie 3D.

// Węzły leżą na elipsie wokół rdzenia, z pominięciem środka przodu (tam jest podpis rdzenia i pole rozmowy).
// Tył jest wyżej, przód niżej; zakresy dobrane tak, żeby etykiety mieściły się między panelami bocznymi,
// paskiem u góry i polem rozmowy przy 1280x800 i 1440x900.
const LUKA_PRZODU = (35 * Math.PI) / 180
const X_MAX = 3.1
const Z_MAX = 2.0
// Układ jest strojony i sprawdzany (e2e) dla 7 węzłów; przy mniejszej liczbie węzły zajmują
// rozłożone równo miejsca z tego układu, więc etykiety nie mogą na siebie nachodzić.
const MIEJSCA = 7

export function pozycjaWezla(indeks: number, ile: number): [number, number, number] {
  if (ile < MIEJSCA) {
    const miejsce = ile === 1 ? MIEJSCA - 1 : Math.round((indeks * (MIEJSCA - 1)) / (ile - 1))
    return pozycjaWezla(miejsce, MIEJSCA)
  }
  const zakres = Math.PI * 2 - 2 * LUKA_PRZODU
  const kat = Math.PI / 2 + LUKA_PRZODU + ((indeks + 0.5) / ile) * zakres
  const promien = 1 + (indeks % 3) * 0.02 // lekkie zróżnicowanie odległości
  const sin = Math.sin(kat) // z kamerą z przodu: sin>0 to przód (niżej), sin<0 tył (wyżej)
  // przód opada liniowo, tył rośnie z kwadratem (boki niżej, środek tyłu wysoko), żeby etykiety z tyłu nie nachodziły na siebie
  const y = sin > 0 ? 0.2 - 2.7 * sin : 0.2 + 1.9 * sin * sin
  // tył szerzej (najmocniej po skosie z tyłu), żeby etykiety rosnące ku środkowi nie nachodziły na siebie;
  // kwadrat sinusa trzyma boki blisko X_MAX, więc węzły nie wchodzą pod panele boczne
  const rozstaw = sin < 0 ? 1 + 0.6 * sin * sin : 1
  return [Math.cos(kat) * X_MAX * promien * rozstaw, y, Math.sin(kat) * Z_MAX * promien]
}

const KOLORY: Record<string, string> = {
  projekty: '#5fd8ff',
  wiedza: '#9fe8ff',
  kariera: '#b99bff',
  internet: '#ffb347',
}

export function kolorObszaru(obszar: string): string {
  return KOLORY[obszar] ?? KOLORY.projekty
}
