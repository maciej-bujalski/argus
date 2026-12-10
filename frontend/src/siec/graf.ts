// Czysta logika widoku Sieć: budowa grafu graphology, kolory, rozmiary, filtry i szukanie.
import Graph from 'graphology'
import forceAtlas2 from 'graphology-layout-forceatlas2'
import type { Byt, GrafDane, RodzajBytu, Zrodlo } from '../typy'
import { kolorObszaru } from '../uklad'

// Rodzaje bytów w kolejności filtrów, z podpisami do HUD
export const RODZAJE: { rodzaj: RodzajBytu; nazwa: string; jeden: string }[] = [
  { rodzaj: 'grupa', nazwa: 'Grupy', jeden: 'grupa' },
  { rodzaj: 'dokument', nazwa: 'Dokumenty', jeden: 'dokument' },
  { rodzaj: 'narzedzie', nazwa: 'Narzędzia', jeden: 'narzędzie' },
  { rodzaj: 'pojecie', nazwa: 'Pojęcia', jeden: 'pojęcie' },
  { rodzaj: 'nazwa', nazwa: 'Nazwy własne', jeden: 'nazwa' },
]

const KOLOR_NARZEDZIA = '#ffd166'
const KOLOR_POJECIA = '#e6f7ff'
const KOLOR_NAZWY = '#ff8fa3'
const MAKS_ROZMIAR = 16

export function kolorBytu(b: Byt): string {
  switch (b.rodzaj) {
    case 'narzedzie':
      return KOLOR_NARZEDZIA
    case 'pojecie':
      return KOLOR_POJECIA
    case 'nazwa':
      return KOLOR_NAZWY
    default:
      return kolorObszaru(b.obszar)
  }
}

export function rozmiarBytu(b: Byt): number {
  if (b.rodzaj === 'grupa') return 14
  const r = b.rodzaj === 'dokument' ? 4 + Math.log2(1 + b.waga) : 3 + 2 * Math.log2(1 + b.waga)
  return Math.min(MAKS_ROZMIAR, r)
}

// Prosty hasz tekstu (FNV-1a) -> liczba 0..1; zastępuje Math.random, żeby układ był powtarzalny.
function hasz01(tekst: string): number {
  let h = 2166136261
  for (let i = 0; i < tekst.length; i++) {
    h ^= tekst.charCodeAt(i)
    h = Math.imul(h, 16777619)
  }
  return (h >>> 0) / 4294967296
}

// Sigma miesza kolory w WebGL jak przy alfie przemnożonej (blendFunc ONE, ONE_MINUS_SRC_ALPHA), więc
// zwykłe rgba z alfą 0,18 świeciłoby prawie pełną jasnością. Przemnażamy składowe przez alfę sami.
export function przemnozAlfe(kolor: string): string {
  const m = /^rgba\((\d+),\s*(\d+),\s*(\d+),\s*([\d.]+)\)$/.exec(kolor)
  if (!m) return kolor
  const a = Number(m[4])
  const [r, g, b] = [m[1], m[2], m[3]].map((x) => Math.round(Number(x) * a))
  return `rgba(${r},${g},${b},${a})`
}

// Bezpośredni folder dokumentu (id to `d:<względna ścieżka>`); dla pliku w korzeniu pusty napis
export function folderDokumentu(b: Byt): string {
  const czesci = b.id.slice(2).split('/')
  return czesci.length > 1 ? czesci[czesci.length - 2] : ''
}

function powtorzoneNazwy(dane: GrafDane): Set<string> {
  const ile = new Map<string, number>()
  for (const b of dane.byty) if (b.rodzaj === 'dokument') ile.set(b.nazwa, (ile.get(b.nazwa) ?? 0) + 1)
  return new Set([...ile].filter(([, n]) => n > 1).map(([nazwa]) => nazwa))
}

function etykieta(b: Byt, powtorzone: ReadonlySet<string>): string {
  const folder = b.rodzaj === 'dokument' && powtorzone.has(b.nazwa) ? folderDokumentu(b) : ''
  return folder ? `${folder}/${b.nazwa}` : b.nazwa
}

// Etykieta dokumentu: nazwa pliku, a gdy ta sama nazwa jest w grafie więcej niż raz (README.md), z folderem
export function etykietaDokumentu(b: Byt, dane: GrafDane): string {
  return etykieta(b, powtorzoneNazwy(dane))
}

export function zbudujGraf(dane: GrafDane): Graph {
  const powtorzone = powtorzoneNazwy(dane)
  const graf = new Graph({ type: 'undirected', multi: false })
  for (const b of dane.byty) {
    const kat = hasz01(b.id) * Math.PI * 2
    const promien = 20 + hasz01('r:' + b.id) * 80
    graf.addNode(b.id, {
      x: Math.cos(kat) * promien,
      y: Math.sin(kat) * promien,
      size: rozmiarBytu(b),
      color: kolorBytu(b),
      label: etykieta(b, powtorzone),
    })
  }
  for (const r of dane.relacje) {
    if (r.od === r.do || !graf.hasNode(r.od) || !graf.hasNode(r.do) || graf.hasEdge(r.od, r.do)) continue
    graf.addEdge(r.od, r.do, { weight: r.waga, rodzaj: r.rodzaj })
  }
  if (graf.order > 1) {
    forceAtlas2.assign(graf, { iterations: 200, settings: forceAtlas2.inferSettings(graf) })
  }
  return graf
}

export function widoczne(dane: GrafDane, rodzaje: ReadonlySet<string>): Set<string> {
  return new Set(dane.byty.filter((b) => rodzaje.has(b.rodzaj)).map((b) => b.id))
}

// Małe litery bez ogonków; ł/Ł nie rozkłada się w NFD, więc mapujemy je jawnie.
function normalizuj(tekst: string): string {
  return tekst
    .toLowerCase()
    .replace(/ł/g, 'l')
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .trim()
}

export function szukajBytow(dane: GrafDane, fraza: string, limit = 8): Byt[] {
  const q = normalizuj(fraza)
  if (!q) return []
  const trafienia: { byt: Byt; poczatek: boolean }[] = []
  for (const byt of dane.byty) {
    const n = normalizuj(byt.nazwa)
    if (n.startsWith(q)) trafienia.push({ byt, poczatek: true })
    else if (n.includes(q)) trafienia.push({ byt, poczatek: false })
  }
  trafienia.sort((a, b) => Number(b.poczatek) - Number(a.poczatek) || b.byt.waga - a.byt.waga)
  return trafienia.slice(0, limit).map((t) => t.byt)
}

const KOLEJNOSC_RELACJI = ['odwoluje_sie', 'podobny', 'zawiera', 'uzywa', 'wspomina', 'wspolwystepuje']

export function sasiedzi(dane: GrafDane, id: string): { byt: Byt; rodzaj: string }[] {
  const poId = new Map(dane.byty.map((b) => [b.id, b]))
  const wynik: { byt: Byt; rodzaj: string; waga: number }[] = []
  for (const r of dane.relacje) {
    const inny = r.od === id ? r.do : r.do === id ? r.od : null
    const byt = inny ? poId.get(inny) : undefined
    if (byt) wynik.push({ byt, rodzaj: r.rodzaj, waga: r.waga })
  }
  // Wagi różnych relacji mają inne skale (podobieństwo vs liczba dokumentów), więc najpierw rodzaj
  const priorytet = (rodzaj: string) => {
    const i = KOLEJNOSC_RELACJI.indexOf(rodzaj)
    return i === -1 ? KOLEJNOSC_RELACJI.length : i
  }
  wynik.sort((a, b) => priorytet(a.rodzaj) - priorytet(b.rodzaj) || b.waga - a.waga || a.byt.nazwa.localeCompare(b.byt.nazwa, 'pl'))
  return wynik.map(({ byt, rodzaj }) => ({ byt, rodzaj }))
}

export function idDokumentowZrodel(zrodla: Zrodlo[], dane: GrafDane): string[] {
  const ids = new Set(dane.byty.map((b) => b.id))
  return zrodla.map((z) => `d:${z.sciezka}`).filter((id) => ids.has(id))
}
