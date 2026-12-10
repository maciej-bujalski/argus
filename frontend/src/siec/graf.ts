// Czysta logika widoku Sieć: budowa grafu graphology, kolory, rozmiary, filtry i szukanie.
import type { CSSProperties } from 'react'
import Graph from 'graphology'
import forceAtlas2 from 'graphology-layout-forceatlas2'
import noverlap from 'graphology-layout-noverlap'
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
const MAKS_ROZMIAR = 15
const ROZMIAR_GRUPY = 20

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

// Grupy wyraźnie największe; dokumenty małe i prawie jednakowe (tło skupiska), narzędzia, pojęcia
// i nazwy rosną z liczbą dokumentów, więc to one wyróżniają się w skupisku
export function rozmiarBytu(b: Byt): number {
  if (b.rodzaj === 'grupa') return ROZMIAR_GRUPY
  if (b.rodzaj === 'dokument') return Math.min(5, 3.5 + 0.3 * Math.log2(1 + b.waga))
  return Math.min(MAKS_ROZMIAR, 4 + 2.2 * Math.log2(1 + b.waga))
}

// Znak rodzaju w legendzie: grupy i dokumenty mają kolor swojego obszaru, więc dostają znak ze wszystkimi
// trzema kolorami obszarów; pozostałe rodzaje mają jeden stały kolor
const OBSZARY = ['projekty', 'wiedza', 'kariera']

export function znakRodzaju(rodzaj: RodzajBytu): CSSProperties {
  if (rodzaj === 'grupa' || rodzaj === 'dokument') {
    const [a, b, c] = OBSZARY.map(kolorObszaru)
    return { ['--k' as string]: b, background: `conic-gradient(${a} 0 33%, ${b} 33% 66%, ${c} 66% 100%)` }
  }
  return { ['--k' as string]: kolorBytu({ id: '', nazwa: '', rodzaj, obszar: 'projekty', waga: 0 }) }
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

// Kolor #rrggbb zmieszany z tłem płótna (udział koloru 0..1): przygaszenie bez przezroczystości
export function przygasKolor(kolor: string, udzial: number): string {
  const m = /^#([0-9a-f]{6})$/i.exec(kolor)
  if (!m) return kolor
  const tlo = [3, 10, 18]
  const skladowe = [0, 2, 4].map((i, k) => Math.round(parseInt(m[1].slice(i, i + 2), 16) * udzial + tlo[k] * (1 - udzial)))
  return '#' + skladowe.map((c) => c.toString(16).padStart(2, '0')).join('')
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

/* ---------- układ w skupiskach ---------- */

const PROMIEN_GRUP = 100 // środki grup na okręgu
const PROMIEN_DOKUMENTOW = 22 // minimalny rozrzut startowy dokumentów wokół środka grupy
// Siła krawędzi w układzie wg rodzaju: przynależność do grupy trzyma skupisko razem, pojęcia i narzędzia
// ciągną mocno do swoich dokumentów (inaczej grawitacja zbiera je w kłębek na środku), a współwystępowanie
// pojęć (łączy wszystko ze wszystkim) prawie nie ciągnie. Wartości dobrane na danych demo.
const SILA_RELACJI: Record<string, number> = {
  zawiera: 10,
  odwoluje_sie: 1,
  podobny: 1,
  uzywa: 3,
  wspomina: 3,
  wspolwystepuje: 0.15,
}
// Rozmiar węzła w pikselach przy ratio 1 przeliczony na jednostki układu (noverlap): przy ratio 1 cały graf
// zajmuje ok. 450 px (krótszy bok płótna minus margines Sigmy)
const PIKSELE_PLOTNA = 450

// Grupa każdego dokumentu (relacja `zawiera` grupa -> dokument)
function grupyDokumentow(dane: GrafDane): Map<string, string> {
  const grupy = new Set(dane.byty.filter((b) => b.rodzaj === 'grupa').map((b) => b.id))
  const wynik = new Map<string, string>()
  for (const r of dane.relacje) if (r.rodzaj === 'zawiera' && grupy.has(r.od) && !wynik.has(r.do)) wynik.set(r.do, r.od)
  return wynik
}

// Orientacyjny promień skupiska grupy (jednostki układu) rośnie z pierwiastkiem z liczby dokumentów
const PROMIEN_NA_DOKUMENT = 6
const ODSTEP_SKUPISK = 3.2 // tyle promieni największego skupiska dzieli sąsiednie grupy na okręgu

function dokumentyWGrupach(dane: GrafDane): Map<string, number> {
  const ile = new Map<string, number>()
  for (const [, g] of grupyDokumentow(dane)) ile.set(g, (ile.get(g) ?? 0) + 1)
  return ile
}

// Promień okręgu grup: tak duży, by sąsiednie skupiska (największe w parze) się nie stykały
function promienOkregu(ile: ReadonlyMap<string, number>, liczbaGrup: number): number {
  const maks = Math.max(1, ...ile.values())
  const rSkupiska = PROMIEN_NA_DOKUMENT * Math.sqrt(maks)
  // odległość sąsiadów na okręgu to 2 R sin(pi/n)
  const odstep = ODSTEP_SKUPISK * rSkupiska
  return liczbaGrup > 1 ? Math.max(PROMIEN_GRUP, odstep / (2 * Math.sin(Math.PI / liczbaGrup))) : 0
}

// Start deterministyczny: grupy na okręgu, dokumenty wokół swojej grupy, reszta w średniej swoich dokumentów
function pozycjeStartowe(dane: GrafDane): Map<string, { x: number; y: number }> {
  const poz = new Map<string, { x: number; y: number }>()
  const grupy = dane.byty.filter((b) => b.rodzaj === 'grupa')
  const ile = dokumentyWGrupach(dane)
  const R = promienOkregu(ile, grupy.length)
  grupy.forEach((g, i) => {
    const kat = (i / grupy.length) * Math.PI * 2 - Math.PI / 2
    poz.set(g.id, { x: Math.cos(kat) * R, y: Math.sin(kat) * R })
  })
  const grupaDok = grupyDokumentow(dane)
  for (const b of dane.byty) {
    if (b.rodzaj !== 'dokument') continue
    const srodek = poz.get(grupaDok.get(b.id) ?? '') ?? { x: 0, y: 0 }
    const kat = hasz01(b.id) * Math.PI * 2
    const rSkupiska = PROMIEN_NA_DOKUMENT * Math.sqrt(ile.get(grupaDok.get(b.id) ?? '') ?? 1) * 0.6
    const r = Math.max(PROMIEN_DOKUMENTOW * 0.5, rSkupiska) * (0.3 + 0.7 * Math.sqrt(hasz01('r:' + b.id)))
    poz.set(b.id, { x: srodek.x + Math.cos(kat) * r, y: srodek.y + Math.sin(kat) * r })
  }
  const dokumentySasiadow = new Map<string, { x: number; y: number }[]>()
  for (const r of dane.relacje) {
    for (const [a, b] of [[r.od, r.do], [r.do, r.od]]) {
      const p = poz.get(b)
      if (!p || poz.has(a) || !b.startsWith('d:')) continue
      const lista = dokumentySasiadow.get(a) ?? []
      lista.push(p)
      dokumentySasiadow.set(a, lista)
    }
  }
  for (const b of dane.byty) {
    if (poz.has(b.id)) continue
    const lista = dokumentySasiadow.get(b.id)
    const kat = hasz01(b.id) * Math.PI * 2
    if (lista?.length) {
      const sx = lista.reduce((s, p) => s + p.x, 0) / lista.length
      const sy = lista.reduce((s, p) => s + p.y, 0) / lista.length
      const r = 4 + 8 * hasz01('r:' + b.id)
      poz.set(b.id, { x: sx + Math.cos(kat) * r, y: sy + Math.sin(kat) * r })
    } else {
      const r = Math.max(PROMIEN_GRUP, promienOkregu(ile, grupy.length)) * (1.3 + 0.3 * hasz01('r:' + b.id))
      poz.set(b.id, { x: Math.cos(kat) * r, y: Math.sin(kat) * r })
    }
  }
  return poz
}

// Układ skupiska osobno (grupa i jej dokumenty, tylko krawędzie wewnątrz grupy), znormalizowany do promienia
// zależnego od liczby dokumentów; współrzędne względem środka ciężkości
function ukladSkupiska(
  grupa: string,
  dokumenty: string[],
  relacje: GrafDane['relacje'],
  start: ReadonlyMap<string, { x: number; y: number }>,
  promien: number,
): Map<string, { x: number; y: number }> {
  const ids = [grupa, ...dokumenty]
  const wynik = new Map<string, { x: number; y: number }>()
  if (ids.length < 2) return wynik.set(grupa, { x: 0, y: 0 })
  const podgraf = new Graph({ type: 'undirected', multi: false })
  const g0 = start.get(grupa) ?? { x: 0, y: 0 }
  for (const id of ids) {
    const p = start.get(id) ?? g0
    podgraf.addNode(id, { x: p.x - g0.x, y: p.y - g0.y, size: 1 })
  }
  for (const r of relacje) {
    if (r.od === r.do || !podgraf.hasNode(r.od) || !podgraf.hasNode(r.do) || podgraf.hasEdge(r.od, r.do)) continue
    if (r.rodzaj === 'zawiera' || r.rodzaj === 'podobny' || r.rodzaj === 'odwoluje_sie') podgraf.addEdge(r.od, r.do, { rodzaj: r.rodzaj })
  }
  forceAtlas2.assign(podgraf, {
    iterations: 150,
    getEdgeWeight: (_, atr) => SILA_RELACJI[atr.rodzaj as string] ?? 0.5,
    settings: { linLogMode: true, outboundAttractionDistribution: true, gravity: 0.5, scalingRatio: 2, slowDown: 2 },
  })
  let sx = 0
  let sy = 0
  podgraf.forEachNode((_, a) => {
    sx += a.x
    sy += a.y
  })
  const cx = sx / ids.length
  const cy = sy / ids.length
  let kw = 0
  podgraf.forEachNode((_, a) => {
    kw += (a.x - cx) ** 2 + (a.y - cy) ** 2
  })
  const skala = promien / Math.max(Math.sqrt(kw / ids.length), 1e-6)
  podgraf.forEachNode((id, a) => wynik.set(id, { x: (a.x - cx) * skala, y: (a.y - cy) * skala }))
  return wynik
}

// Układ: skupiska grup (każde liczone osobno) stoją na okręgu, a pozostałe byty (narzędzia, pojęcia, nazwy)
// siadają w średniej swoich dokumentów, więc wspólne narzędzia lądują między skupiskami. Całość deterministyczna.
function ukladSkupisk(dane: GrafDane): Map<string, { x: number; y: number }> {
  const start = pozycjeStartowe(dane)
  const grupy = dane.byty.filter((b) => b.rodzaj === 'grupa')
  const grupaDok = grupyDokumentow(dane)
  const ile = dokumentyWGrupach(dane)
  const R = promienOkregu(ile, grupy.length)
  const poz = new Map<string, { x: number; y: number }>()
  grupy.forEach((g, i) => {
    const dokumenty = dane.byty.filter((b) => b.rodzaj === 'dokument' && grupaDok.get(b.id) === g.id).map((b) => b.id)
    const kat = (i / grupy.length) * Math.PI * 2 - Math.PI / 2
    const srodek = { x: Math.cos(kat) * R, y: Math.sin(kat) * R }
    const rSkupiska = PROMIEN_NA_DOKUMENT * Math.sqrt(dokumenty.length)
    for (const [id, p] of ukladSkupiska(g.id, dokumenty, dane.relacje, start, 0.6 * rSkupiska)) poz.set(id, { x: srodek.x + p.x, y: srodek.y + p.y })
  })
  // Pozostałe byty: średnia pozycja sąsiadów już ustawionych, w kilku przejściach (byt może łączyć się tylko z innym bytem)
  const sasiedzi = new Map<string, string[]>()
  for (const r of dane.relacje) {
    sasiedzi.set(r.od, [...(sasiedzi.get(r.od) ?? []), r.do])
    sasiedzi.set(r.do, [...(sasiedzi.get(r.do) ?? []), r.od])
  }
  const reszta = dane.byty.filter((b) => !poz.has(b.id))
  for (let przejscie = 0; przejscie < 3; przejscie++) {
    const nowe = new Map<string, { x: number; y: number }>()
    for (const b of reszta) {
      if (poz.has(b.id)) continue
      const ustawieni = (sasiedzi.get(b.id) ?? []).map((id) => poz.get(id)).filter((p): p is { x: number; y: number } => p !== undefined)
      if (ustawieni.length === 0) continue
      const x = ustawieni.reduce((s, p) => s + p.x, 0) / ustawieni.length
      const y = ustawieni.reduce((s, p) => s + p.y, 0) / ustawieni.length
      const kat = hasz01(b.id) * Math.PI * 2
      const r = 3 + 9 * hasz01('r:' + b.id)
      nowe.set(b.id, { x: x + Math.cos(kat) * r, y: y + Math.sin(kat) * r })
    }
    for (const [id, p] of nowe) poz.set(id, p)
  }
  const okrag = Math.max(PROMIEN_GRUP, R)
  for (const b of reszta) {
    if (poz.has(b.id)) continue
    const kat = hasz01(b.id) * Math.PI * 2
    const r = okrag * (1.3 + 0.3 * hasz01('r:' + b.id))
    poz.set(b.id, { x: Math.cos(kat) * r, y: Math.sin(kat) * r })
  }
  return poz
}

export function zbudujGraf(dane: GrafDane): Graph {
  const powtorzone = powtorzoneNazwy(dane)
  const uklad = ukladSkupisk(dane)
  const graf = new Graph({ type: 'undirected', multi: false })
  for (const b of dane.byty) {
    graf.addNode(b.id, {
      ...uklad.get(b.id),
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
    // Węzły nie mogą na siebie nachodzić: rozmiar w pikselach przeliczamy na jednostki układu
    let [x0, x1, y0, y1] = [Infinity, -Infinity, Infinity, -Infinity]
    graf.forEachNode((_, a) => {
      ;[x0, x1, y0, y1] = [Math.min(x0, a.x), Math.max(x1, a.x), Math.min(y0, a.y), Math.max(y1, a.y)]
    })
    const skala = Math.max(x1 - x0, y1 - y0, 1e-6) / PIKSELE_PLOTNA
    noverlap.assign(graf, { maxIterations: 200, settings: { ratio: skala, margin: 2 * skala, speed: 3 } })
  }
  return graf
}

// Środek ciężkości skupiska (grupa i jej dokumenty) do podpisu skupiska na płótnie
export type Skupisko = { id: string; nazwa: string; obszar: string; x: number; y: number; czlonkowie: string[] }

export function srodkiSkupisk(graf: Graph, dane: GrafDane): Skupisko[] {
  const grupaDok = grupyDokumentow(dane)
  return dane.byty
    .filter((b) => b.rodzaj === 'grupa' && graf.hasNode(b.id))
    .map((g) => {
      const czlonkowie = [g.id, ...[...grupaDok].filter(([, gr]) => gr === g.id).map(([d]) => d)].filter((id) => graf.hasNode(id))
      const x = czlonkowie.reduce((s, id) => s + (graf.getNodeAttribute(id, 'x') as number), 0) / czlonkowie.length
      const y = czlonkowie.reduce((s, id) => s + (graf.getNodeAttribute(id, 'y') as number), 0) / czlonkowie.length
      return { id: g.id, nazwa: g.nazwa, obszar: g.obszar, x, y, czlonkowie }
    })
}

// Podpisy skupisk na ekranie: każdy wyśrodkowany nad skupiskiem (y to dolna krawędź podpisu). Gdy dwa nachodzą
// na siebie, późniejszy idzie w górę o wysokość podpisu; kolejność wejścia decyduje, więc wynik jest powtarzalny.
export type PodpisSkupiska = { x: number; y: number; szer: number; wys: number }

export function rozsunPodpisy(podpisy: PodpisSkupiska[]): PodpisSkupiska[] {
  const wynik: PodpisSkupiska[] = []
  for (const p of podpisy) {
    let y = p.y
    for (let i = 0; i <= podpisy.length; i++) {
      const kolizja = wynik.find((w) => Math.abs(w.x - p.x) < (w.szer + p.szer) / 2 && Math.abs(w.y - y) < (w.wys + p.wys) / 2)
      if (!kolizja) break
      y = kolizja.y - (kolizja.wys + p.wys) / 2
    }
    wynik.push({ ...p, y })
  }
  return wynik
}

// Podpis skupiska idzie nad nie, chyba że nad nim leżą węzły spoza skupiska (np. strefa narzędzi w środku sieci):
// wtedy pod skupisko (jeśli mieści się na płótnie), a w ostateczności na jego środek, na własne węzły.
// Wygrywa miejsce z najmniejszą liczbą obcych węzłów; przy remisie kolejność: nad, pod, środek. Zwraca y dolnej krawędzi.
type MiejscePodpisu = {
  x: number; szer: number; wys: number; gora: number; dol: number; srodek: number; maksY: number; margines: number
  obce: { x: number; y: number }[]
}

export function miejscePodpisu({ x, szer, wys, gora, dol, srodek, maksY, margines, obce }: MiejscePodpisu): number {
  const ile = (y: number) => obce.filter((p) => Math.abs(p.x - x) <= szer / 2 && p.y <= y && p.y >= y - wys).length
  const kandydaci = [gora - margines, dol + margines + wys, srodek + wys / 2].filter((y, i) => i !== 1 || y <= maksY)
  let najlepszy = kandydaci[0]
  for (const y of kandydaci.slice(1)) if (ile(y) < ile(najlepszy)) najlepszy = y
  return najlepszy
}

/* ---------- co widać z oddali ---------- */

// Bez wyboru widać tylko krawędzie strukturalne; reszta (dokument -> pojęcie itd.) to szum z oddali
const KRAWEDZIE_Z_ODDALI = new Set(['zawiera', 'podobny', 'odwoluje_sie'])

export type KontekstKrawedzi = { wszystkie: boolean; aktywna: boolean } // aktywna: dotyka wybranego/najechanego

export function krawedzWidoczna(rodzaj: string, k: KontekstKrawedzi): boolean {
  return k.wszystkie || k.aktywna || KRAWEDZIE_Z_ODDALI.has(rodzaj)
}

export function liczWidoczneKrawedzie(
  graf: Graph,
  widoczneId: ReadonlySet<string>,
  aktywne: ReadonlySet<string>,
  wszystkie: boolean,
): number {
  let n = 0
  graf.forEachEdge((_, atr, a, b) => {
    if (!widoczneId.has(a) || !widoczneId.has(b)) return
    if (krawedzWidoczna(atr.rodzaj as string, { wszystkie, aktywna: aktywne.has(a) || aktywne.has(b) })) n++
  })
  return n
}

// Progi ratio kamery Sigmy (1 = cały graf, mniej = bliżej)
export const PROG_POJEC = 0.6 // od tego przybliżenia podpisy narzędzi, pojęć i nazw
export const PROG_DOKUMENTOW = 0.3 // od tego także dokumentów i węzłów grup

export type KontekstEtykiety = { wymuszona: boolean; czolowe: ReadonlySet<string> }

export function etykietaWidoczna(b: Byt, ratio: number, k: KontekstEtykiety): boolean {
  if (k.wymuszona || k.czolowe.has(b.id)) return true
  if (b.rodzaj === 'grupa' || b.rodzaj === 'dokument') return ratio < PROG_DOKUMENTOW
  return ratio < PROG_POJEC
}

// Numer przedziału przybliżenia: etykiety przeliczamy (refresh Sigmy) tylko po przekroczeniu progu
export function poziomPrzyblizenia(ratio: number): number {
  return ratio < PROG_DOKUMENTOW ? 2 : ratio < PROG_POJEC ? 1 : 0
}

// Krycie podpisów skupisk: pełne z oddali, gaśnie między progami, przy dużym przybliżeniu zero
export function jasnoscSkupisk(ratio: number): number {
  const t = (ratio - PROG_DOKUMENTOW) / (PROG_POJEC - PROG_DOKUMENTOW)
  return Math.round(Math.min(1, Math.max(0, t)) * 100) / 100
}

// Sąsiedzi, których obejmuje kamera po wyborze: bez tych dużo dalej niż reszta (np. podobny dokument
// w innym skupisku), bo jeden taki sąsiad oddalałby kamerę do całego grafu i podpisy zlewałyby się
// w środku. Dalecy sąsiedzi zostają na liście w panelu „Wybrany byt” i na krawędziach płótna.
export function kadrSasiadow(srodek: { x: number; y: number }, sasiedzi: { id: string; x: number; y: number }[]): string[] {
  if (sasiedzi.length <= 3) return sasiedzi.map((s) => s.id)
  const odl = sasiedzi.map((s) => Math.hypot(s.x - srodek.x, s.y - srodek.y))
  const posortowane = [...odl].sort((a, b) => a - b)
  const mediana = posortowane[posortowane.length >> 1]
  // sąsiedzi w jednym punkcie dają medianę 0: wtedy nie ma z czym porównać, kadrujemy wszystkich
  if (mediana <= 0) return sasiedzi.map((s) => s.id)
  return sasiedzi.filter((_, i) => odl[i] <= 2.5 * mediana).map((s) => s.id)
}

// Najcięższe byty poza dokumentami i grupami: podpisane już z oddali
export function najwazniejsze(dane: GrafDane, n = 8): Set<string> {
  const kandydaci = dane.byty.filter((b) => b.rodzaj !== 'dokument' && b.rodzaj !== 'grupa')
  kandydaci.sort((a, b) => b.waga - a.waga || a.nazwa.localeCompare(b.nazwa, 'pl'))
  return new Set(kandydaci.slice(0, n).map((b) => b.id))
}

// Trzy przykłady na pusty panel „Do czego służy Sieć”: narzędzie i pojęcie z największą liczbą dokumentów oraz
// największa grupa (przy remisie wygrywa nazwa wcześniejsza alfabetycznie, więc wynik jest powtarzalny)
export type PrzykladSieci = { id: string; tekst: string }

// Pojęcia z indeksu są małymi literami; krótkie (2–4 litery) to zwykle skróty, np. pse, mape
const nazwaPojecia = (nazwa: string) => (/^\p{Ll}{2,4}$/u.test(nazwa) ? nazwa.toUpperCase() : nazwa)

export function przykladySieci(dane: GrafDane): PrzykladSieci[] {
  const najwiekszy = (rodzaj: RodzajBytu) =>
    dane.byty.filter((b) => b.rodzaj === rodzaj).sort((a, b) => b.waga - a.waga || a.nazwa.localeCompare(b.nazwa, 'pl'))[0]
  const wynik: PrzykladSieci[] = []
  const narzedzie = najwiekszy('narzedzie')
  if (narzedzie) wynik.push({ id: narzedzie.id, tekst: `Gdzie używam ${narzedzie.nazwa}?` })
  const pojecie = najwiekszy('pojecie')
  if (pojecie) wynik.push({ id: pojecie.id, tekst: `Co łączy się z ${nazwaPojecia(pojecie.nazwa)}?` })
  const grupa = najwiekszy('grupa')
  if (grupa) wynik.push({ id: grupa.id, tekst: `Pokaż skupisko ${grupa.nazwa}` })
  return wynik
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
