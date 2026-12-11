// Układ widoku Miasto: dzielnica = obszar świata, budynek = dokument (wysokość z liczby fragmentów).
// Czysta logika bez three.js, żeby dało się ją przetestować.
import type { GrafDane, Zadanie } from '../typy'

export type Budynek = { id: string; nazwa: string; obszar: string; folder: string; fragmenty: number; x: number; z: number; szer: number; wys: number }
export type Dzielnica = { obszar: string; x: number; z: number; szer: number; gl: number; budynki: number }
export type Miasto = { dzielnice: Dzielnica[]; budynki: Budynek[] }

export const WIEZA = { promien: 6, wys: 14 } // ARGUS w środku miasta
export const ANTENA = { x: 0, z: -1 } // kierunek anteny „internet”, przeliczany na skraj miasta
const SZER_BUDYNKU = 1.4
const ODSTEP = 0.6 // ulica między budynkami
const MARGINES = 1.2 // chodnik wokół dzielnicy
const PRZERWA = 3 // aleja między dzielnicami

export function wysokosc(fragmenty: number): number {
  return 0.6 + Math.log2(1 + Math.max(0, fragmenty)) * 1.3
}

function folder(sciezka: string): string {
  const czesci = sciezka.split('/')
  return czesci.length > 1 ? czesci.slice(0, -1).join('/') : ''
}

export function ukladMiasta(dane: GrafDane): Miasto {
  const dokumenty = dane.byty.filter((b) => b.rodzaj === 'dokument')
  const wgObszaru = new Map<string, typeof dokumenty>()
  for (const d of dokumenty) wgObszaru.set(d.obszar, [...(wgObszaru.get(d.obszar) ?? []), d])
  const obszary = [...wgObszaru.keys()].sort((a, b) => (wgObszaru.get(b)!.length - wgObszaru.get(a)!.length) || a.localeCompare(b, 'pl'))

  // Dzielnice jak bloki kwadratowe, ułożone wokół wieży: kolejno po stronach (wschód, zachód, północ, południe...)
  const boki = obszary.map((obszar) => {
    const n = wgObszaru.get(obszar)!.length
    const kolumny = Math.max(1, Math.ceil(Math.sqrt(n)))
    const wiersze = Math.ceil(n / kolumny)
    return {
      obszar, kolumny,
      szer: kolumny * SZER_BUDYNKU + (kolumny - 1) * ODSTEP + 2 * MARGINES,
      gl: wiersze * SZER_BUDYNKU + (wiersze - 1) * ODSTEP + 2 * MARGINES,
    }
  })
  const kierunki: [number, number][] = [[1, 0], [-1, 0], [0, 1], [0, -1]]
  const zajete = [0, 0, 0, 0] // jak daleko od wieży sięga już każda strona
  const dzielnice: Dzielnica[] = []
  const budynki: Budynek[] = []
  boki.forEach((b, i) => {
    const k = i % 4
    const [dx, dz] = kierunki[k]
    const rozmiar = dx !== 0 ? b.szer : b.gl
    const odleglosc = (zajete[k] === 0 ? WIEZA.promien + PRZERWA : zajete[k] + PRZERWA) + rozmiar / 2
    zajete[k] = odleglosc + rozmiar / 2
    const d: Dzielnica = { obszar: b.obszar, x: dx * odleglosc, z: dz * odleglosc, szer: b.szer, gl: b.gl, budynki: 0 }
    // w dzielnicy: od folderu do folderu, w folderze od najwyższego
    const lista = [...wgObszaru.get(b.obszar)!].sort((p, q) => {
      const s = p.id.slice(2), t = q.id.slice(2)
      return folder(s).localeCompare(folder(t), 'pl') || q.waga - p.waga || s.localeCompare(t, 'pl')
    })
    lista.forEach((dokument, j) => {
      const kol = j % b.kolumny
      const wie = Math.floor(j / b.kolumny)
      budynki.push({
        id: dokument.id, nazwa: dokument.nazwa, obszar: b.obszar, folder: folder(dokument.id.slice(2)), fragmenty: dokument.waga,
        x: d.x - b.szer / 2 + MARGINES + SZER_BUDYNKU / 2 + kol * (SZER_BUDYNKU + ODSTEP),
        z: d.z - b.gl / 2 + MARGINES + SZER_BUDYNKU / 2 + wie * (SZER_BUDYNKU + ODSTEP),
        szer: SZER_BUDYNKU, wys: wysokosc(dokument.waga),
      })
    })
    d.budynki = lista.length
    dzielnice.push(d)
  })
  return { dzielnice, budynki }
}

export type CelDrona = { nr: number; cel: string; aktywny: boolean } // cel: id budynku albo 'internet'

const SCIEZKA_W_WYNIKU = /^\[\d+\]\s+(.+?)(?:\s+—\s+|:\s)/

// Dokąd lecą drony agenta: czytany dokument, dokumenty z wyniku wyszukiwania albo antena (internet)
export function celeDronow(zadanie: Zadanie | null): CelDrona[] {
  if (!zadanie) return []
  const cele: CelDrona[] = []
  for (const k of zadanie.kroki) {
    const aktywny = k.status === 'trwa'
    if (k.narzedzie === 'czytaj_dokument' && typeof k.argumenty.sciezka === 'string') {
      cele.push({ nr: k.nr, cel: `d:${k.argumenty.sciezka}`, aktywny })
    } else if (k.narzedzie === 'szukaj_w_dokumentach') {
      for (const linia of k.wynik.split('\n')) {
        const m = SCIEZKA_W_WYNIKU.exec(linia)
        if (m) cele.push({ nr: k.nr, cel: `d:${m[1]}`, aktywny })
      }
    } else if (k.narzedzie === 'szukaj_w_wikipedii' || k.narzedzie === 'pobierz_strone') {
      cele.push({ nr: k.nr, cel: 'internet', aktywny })
    }
  }
  return cele
}
