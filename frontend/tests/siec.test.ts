import { describe, expect, it } from 'vitest'
import {
  etykietaDokumentu,
  etykietaWidoczna,
  jasnoscSkupisk,
  kadrSasiadow,
  krawedzWidoczna,
  liczWidoczneKrawedzie,
  najwazniejsze,
  poziomPrzyblizenia,
  przykladySieci,
  rozsunPodpisy,
  miejscePodpisu,
  srodkiSkupisk,
  folderDokumentu,
  idDokumentowZrodel,
  kolorBytu,
  przemnozAlfe,
  przygasKolor,
  rozmiarBytu,
  sasiedzi,
  szukajBytow,
  widoczne,
  zbudujGraf,
} from '../src/siec/graf'
import { kolorObszaru } from '../src/uklad'
import type { GrafDane, Zrodlo } from '../src/typy'

const dane: GrafDane = {
  byty: [
    { id: 'g:projekty', nazwa: 'projekty', rodzaj: 'grupa', obszar: 'projekty', waga: 2 },
    { id: 'd:projekty/a.md', nazwa: 'a.md', rodzaj: 'dokument', obszar: 'projekty', waga: 7 },
    { id: 'd:kariera/b.md', nazwa: 'b.md', rodzaj: 'dokument', obszar: 'kariera', waga: 3 },
    { id: 'n:sql', nazwa: 'SQL', rodzaj: 'narzedzie', obszar: 'projekty', waga: 3 },
    { id: 'p:prognoz-popyt', nazwa: 'Prognoza popytu', rodzaj: 'pojecie', obszar: 'projekty', waga: 4 },
    { id: 'p:model-prognoz', nazwa: 'Model prognozy', rodzaj: 'pojecie', obszar: 'projekty', waga: 9 },
    { id: 'a:lodz', nazwa: 'Łódź', rodzaj: 'nazwa', obszar: 'kariera', waga: 2 },
  ],
  relacje: [
    { od: 'g:projekty', do: 'd:projekty/a.md', rodzaj: 'zawiera', waga: 1 },
    { od: 'd:projekty/a.md', do: 'n:sql', rodzaj: 'uzywa', waga: 2 },
    { od: 'd:projekty/a.md', do: 'p:prognoz-popyt', rodzaj: 'wspomina', waga: 5 },
    { od: 'd:projekty/a.md', do: 'd:kariera/b.md', rodzaj: 'podobny', waga: 1 },
  ],
  statystyki: { byty: 7, relacje: 4, pominiete_byty: 0 },
}

describe('zbudujGraf', () => {
  it('układ jest deterministyczny', () => {
    const a = zbudujGraf(dane)
    const b = zbudujGraf(dane)
    expect(a.order).toBe(7)
    expect(a.size).toBe(4)
    a.forEachNode((id, atr) => {
      expect(atr.x).toBe(b.getNodeAttribute(id, 'x'))
      expect(atr.y).toBe(b.getNodeAttribute(id, 'y'))
      expect(Number.isFinite(atr.x)).toBe(true)
    })
  })
  it('druga relacja innego rodzaju między tą samą parą jest pomijana', () => {
    const podwojna: GrafDane = {
      ...dane,
      relacje: [
        { od: 'd:projekty/a.md', do: 'd:kariera/b.md', rodzaj: 'odwoluje_sie', waga: 1 },
        { od: 'd:projekty/a.md', do: 'd:kariera/b.md', rodzaj: 'podobny', waga: 1 },
      ],
    }
    const g = zbudujGraf(podwojna)
    expect(g.size).toBe(1)
  })
  it('węzły mają kolor, rozmiar i etykietę', () => {
    const g = zbudujGraf(dane)
    expect(g.getNodeAttribute('n:sql', 'label')).toBe('SQL')
    expect(g.getNodeAttribute('n:sql', 'color')).toBe('#ffd166')
  })
})

describe('kolorBytu i rozmiarBytu', () => {
  it('kolory wg rodzaju', () => {
    expect(kolorBytu(dane.byty[0])).toBe(kolorObszaru('projekty'))
    expect(kolorBytu(dane.byty[2])).toBe(kolorObszaru('kariera'))
    expect(kolorBytu(dane.byty[3])).toBe('#ffd166')
    expect(kolorBytu(dane.byty[4])).toBe('#e6f7ff')
    expect(kolorBytu(dane.byty[6])).toBe('#ff8fa3')
  })
  it('grupy największe, dokumenty małe i jednolite, pozostałe wg liczby dokumentów', () => {
    const grupa = rozmiarBytu(dane.byty[0])
    const dokMaly = rozmiarBytu({ ...dane.byty[1], waga: 1 })
    const dokDuzy = rozmiarBytu({ ...dane.byty[1], waga: 1e9 })
    const narzMaly = rozmiarBytu({ ...dane.byty[3], waga: 1 })
    const narzDuzy = rozmiarBytu({ ...dane.byty[3], waga: 1e9 })
    expect(grupa).toBeGreaterThan(narzDuzy)
    expect(dokDuzy - dokMaly).toBeLessThanOrEqual(2)
    expect(dokDuzy).toBeLessThanOrEqual(6)
    expect(narzDuzy).toBeGreaterThan(dokDuzy * 2)
    expect(rozmiarBytu({ ...dane.byty[3], waga: 20 })).toBeGreaterThan(rozmiarBytu({ ...dane.byty[3], waga: 3 }))
    expect(narzMaly).toBeGreaterThanOrEqual(dokMaly)
  })
})

describe('widoczne', () => {
  it('włączone rodzaje', () => {
    expect(widoczne(dane, new Set(['narzedzie', 'nazwa']))).toEqual(new Set(['n:sql', 'a:lodz']))
  })
  it('pusty zbiór daje pusty wynik', () => {
    expect(widoczne(dane, new Set()).size).toBe(0)
  })
})

describe('szukajBytow', () => {
  it('początek nazwy przed zawieraniem', () => {
    const w = szukajBytow(dane, 'prognoz')
    expect(w.map((b) => b.id)).toEqual(['p:prognoz-popyt', 'p:model-prognoz'])
  })
  it('bez ogonków i wielkości liter, także ł', () => {
    expect(szukajBytow(dane, 'łódź')).toEqual(szukajBytow(dane, 'lodz'))
    expect(szukajBytow(dane, 'LODZ').map((b) => b.id)).toEqual(['a:lodz'])
  })
  it('limit i pusta fraza', () => {
    expect(szukajBytow(dane, 'o', 2)).toHaveLength(2)
    expect(szukajBytow(dane, '  ')).toEqual([])
  })
})

describe('sasiedzi', () => {
  it('sortuje wg rodzaju relacji (priorytet), potem wagi, potem nazwy', () => {
    const s = sasiedzi(dane, 'd:projekty/a.md')
    expect(s.map((x) => x.byt.id)).toEqual(['d:kariera/b.md', 'g:projekty', 'n:sql', 'p:prognoz-popyt'])
    expect(s[3].rodzaj).toBe('wspomina')
  })
  it('w obrębie rodzaju: waga malejąco, remis wg nazwy', () => {
    const wiecej: GrafDane = {
      ...dane,
      relacje: [
        { od: 'd:projekty/a.md', do: 'p:prognoz-popyt', rodzaj: 'wspomina', waga: 2 },
        { od: 'd:projekty/a.md', do: 'p:model-prognoz', rodzaj: 'wspomina', waga: 5 },
        { od: 'd:projekty/a.md', do: 'a:lodz', rodzaj: 'wspomina', waga: 2 },
      ],
    }
    expect(sasiedzi(wiecej, 'd:projekty/a.md').map((x) => x.byt.id)).toEqual(['p:model-prognoz', 'a:lodz', 'p:prognoz-popyt'])
  })
})

describe('idDokumentowZrodel', () => {
  it('pomija nieistniejące', () => {
    const zr = [{ sciezka: 'projekty/a.md' }, { sciezka: 'brak.md' }] as Zrodlo[]
    expect(idDokumentowZrodel(zr, dane)).toEqual(['d:projekty/a.md'])
  })
})

describe('przemnozAlfe', () => {
  it('przemnaża składowe rgba przez alfę (mieszanie w WebGL Sigmy)', () => {
    expect(przemnozAlfe('rgba(120,200,255,0.18)')).toBe('rgba(22,36,46,0.18)')
    expect(przemnozAlfe('rgba(100, 100, 100, 0.5)')).toBe('rgba(50,50,50,0.5)')
  })
  it('inne zapisy bez zmian', () => {
    expect(przemnozAlfe('#ff2944')).toBe('#ff2944')
  })
})

describe('przygasKolor', () => {
  it('miesza kolor z tłem płótna', () => {
    expect(przygasKolor('#ffffff', 1)).toBe('#ffffff')
    expect(przygasKolor('#ffffff', 0)).toBe('#030a12')
    expect(przygasKolor('rgba(1,2,3,0.5)', 0.5)).toBe('rgba(1,2,3,0.5)')
  })
})

describe('nazwy dokumentów o tej samej nazwie pliku', () => {
  const powtorzone: GrafDane = {
    byty: [
      { id: 'd:Projekty/Rowery/README.md', nazwa: 'README.md', rodzaj: 'dokument', obszar: 'projekty', waga: 3 },
      { id: 'd:Projekty/Sad/README.md', nazwa: 'README.md', rodzaj: 'dokument', obszar: 'projekty', waga: 3 },
      { id: 'd:Notatki/kurs.md', nazwa: 'kurs.md', rodzaj: 'dokument', obszar: 'wiedza', waga: 3 },
    ],
    relacje: [],
    statystyki: { byty: 3, relacje: 0, pominiete_byty: 0 },
  }
  it('folderDokumentu zwraca bezpośredni folder', () => {
    expect(folderDokumentu(powtorzone.byty[0])).toBe('Rowery')
    expect(folderDokumentu(powtorzone.byty[2])).toBe('Notatki')
  })
  it('etykieta z folderem tylko przy niejednoznacznej nazwie', () => {
    expect(etykietaDokumentu(powtorzone.byty[0], powtorzone)).toBe('Rowery/README.md')
    expect(etykietaDokumentu(powtorzone.byty[2], powtorzone)).toBe('kurs.md')
  })
  it('zbudujGraf ustawia takie etykiety na płótnie', () => {
    const g = zbudujGraf(powtorzone)
    expect(g.getNodeAttribute('d:Projekty/Sad/README.md', 'label')).toBe('Sad/README.md')
    expect(g.getNodeAttribute('d:Notatki/kurs.md', 'label')).toBe('kurs.md')
  })
})

// Trzy grupy po 8 dokumentów; dokumenty grupy wspominają wspólne pojęcia, kilka relacji między grupami
function grafSkupisk(): GrafDane {
  const byty: GrafDane['byty'] = []
  const relacje: GrafDane['relacje'] = []
  const grupy = ['Rowery', 'Sad', 'Kariera']
  grupy.forEach((g, gi) => {
    byty.push({ id: `g:${g}/`, nazwa: g, rodzaj: 'grupa', obszar: 'projekty', waga: 8 })
    for (let p = 0; p < 3; p++) byty.push({ id: `p:${g}-${p}`, nazwa: `${g} ${p}`, rodzaj: 'pojecie', obszar: 'projekty', waga: 4 })
    for (let d = 0; d < 8; d++) {
      const id = `d:${g}/plik${d}.md`
      byty.push({ id, nazwa: `plik${d}.md`, rodzaj: 'dokument', obszar: 'projekty', waga: 3 })
      relacje.push({ od: `g:${g}/`, do: id, rodzaj: 'zawiera', waga: 1 })
      relacje.push({ od: id, do: `p:${g}-${d % 3}`, rodzaj: 'wspomina', waga: 2 })
      if (d > 0) relacje.push({ od: id, do: `d:${g}/plik${d - 1}.md`, rodzaj: 'podobny', waga: 0.8 })
    }
    relacje.push({ od: `d:${g}/plik0.md`, do: `p:${grupy[(gi + 1) % 3]}-0`, rodzaj: 'wspomina', waga: 1 })
  })
  byty.push({ id: 'n:python', nazwa: 'Python', rodzaj: 'narzedzie', obszar: 'projekty', waga: 3 })
  for (const g of grupy) relacje.push({ od: `d:${g}/plik1.md`, do: 'n:python', rodzaj: 'uzywa', waga: 1 })
  return { byty, relacje, statystyki: { byty: byty.length, relacje: relacje.length, pominiete_byty: 0 } }
}

describe('układ w skupiskach', () => {
  const skupiska = grafSkupisk()
  it('deterministyczny także dla większego grafu', () => {
    const a = zbudujGraf(skupiska)
    const b = zbudujGraf(skupiska)
    a.forEachNode((id, atr) => {
      expect(atr.x).toBe(b.getNodeAttribute(id, 'x'))
      expect(atr.y).toBe(b.getNodeAttribute(id, 'y'))
    })
  })
  it('dokumenty grupy leżą (średnio) bliżej środka swojej grupy niż środków innych grup', () => {
    const g = zbudujGraf(skupiska)
    const grupy = skupiska.byty.filter((b) => b.rodzaj === 'grupa').map((b) => b.id)
    const poz = (id: string) => g.getNodeAttributes(id) as { x: number; y: number }
    const odl = (a: string, b: string) => Math.hypot(poz(a).x - poz(b).x, poz(a).y - poz(b).y)
    for (const grupa of grupy) {
      const dokumenty = skupiska.relacje.filter((r) => r.od === grupa && r.rodzaj === 'zawiera').map((r) => r.do)
      const doSwojej = dokumenty.reduce((s, d) => s + odl(d, grupa), 0) / dokumenty.length
      for (const inna of grupy.filter((x) => x !== grupa)) {
        const doInnej = dokumenty.reduce((s, d) => s + odl(d, inna), 0) / dokumenty.length
        expect(doSwojej).toBeLessThan(doInnej / 2)
      }
    }
  })
  it('węzły się nie nakładają (noverlap)', () => {
    const g = zbudujGraf(skupiska)
    const punkty = g.mapNodes((_, a) => [a.x as number, a.y as number])
    let minimum = Infinity
    for (let i = 0; i < punkty.length; i++)
      for (let j = i + 1; j < punkty.length; j++)
        minimum = Math.min(minimum, Math.hypot(punkty[i][0] - punkty[j][0], punkty[i][1] - punkty[j][1]))
    expect(minimum).toBeGreaterThan(0)
  })
  it('środki skupisk: po jednym na grupę, w pobliżu jej dokumentów', () => {
    const g = zbudujGraf(skupiska)
    const srodki = srodkiSkupisk(g, skupiska)
    expect(srodki.map((s) => s.nazwa)).toEqual(['Rowery', 'Sad', 'Kariera'])
    expect(srodki[0].czlonkowie).toHaveLength(9) // grupa i 8 dokumentów
    const rowery = srodki[0]
    const d = g.getNodeAttributes('d:Rowery/plik3.md') as { x: number; y: number }
    const sad = g.getNodeAttributes('d:Sad/plik3.md') as { x: number; y: number }
    expect(Math.hypot(d.x - rowery.x, d.y - rowery.y)).toBeLessThan(Math.hypot(sad.x - rowery.x, sad.y - rowery.y))
  })
  it('300 bytów i 1500 relacji układa się w mniej niż sekundę', () => {
    const byty: GrafDane['byty'] = []
    const relacje: GrafDane['relacje'] = []
    for (let g = 0; g < 3; g++) byty.push({ id: `g:${g}/`, nazwa: `G${g}`, rodzaj: 'grupa', obszar: 'projekty', waga: 60 })
    for (let p = 0; p < 120; p++) byty.push({ id: `p:${p}`, nazwa: `P${p}`, rodzaj: 'pojecie', obszar: 'projekty', waga: 5 })
    for (let d = 0; d < 177; d++) {
      byty.push({ id: `d:${d % 3}/${d}.md`, nazwa: `${d}.md`, rodzaj: 'dokument', obszar: 'projekty', waga: 4 })
      relacje.push({ od: `g:${d % 3}/`, do: `d:${d % 3}/${d}.md`, rodzaj: 'zawiera', waga: 1 })
      for (let k = 0; k < 7; k++) relacje.push({ od: `d:${d % 3}/${d}.md`, do: `p:${(d * 7 + k * 13) % 120}`, rodzaj: 'wspomina', waga: 1 })
      relacje.push({ od: `d:${d % 3}/${d}.md`, do: `d:${(d + 3) % 3}/${(d + 3) % 177}.md`, rodzaj: 'podobny', waga: 0.7 })
    }
    const duze: GrafDane = { byty, relacje, statystyki: { byty: byty.length, relacje: relacje.length, pominiete_byty: 0 } }
    // najlepszy z trzech pomiarów: chwilowe obciążenie maszyny (CI, równoległe testy) nie zawala testu,
    // a prawdziwe spowolnienie algorytmu (np. kwadratowe) i tak przekroczy limit w każdym pomiarze
    const czasy = [0, 1, 2].map(() => {
      const start = performance.now()
      zbudujGraf(duze)
      return performance.now() - start
    })
    expect(Math.min(...czasy)).toBeLessThan(1000)
  })
})

// Dane jak u autora: trzy grupy (80/75/20 dokumentów), 20 narzędzi wspólnych dla dwóch pierwszych
function grafTrzechGrup(): GrafDane {
  const byty: GrafDane['byty'] = []
  const relacje: GrafDane['relacje'] = []
  const rozmiary = [80, 75, 20]
  rozmiary.forEach((n, gi) => {
    byty.push({ id: `g:G${gi}/`, nazwa: `G${gi}`, rodzaj: 'grupa', obszar: 'projekty', waga: n })
    for (let d = 0; d < n; d++) {
      const id = `d:G${gi}/p${d}.md`
      byty.push({ id, nazwa: `p${d}.md`, rodzaj: 'dokument', obszar: 'projekty', waga: 3 })
      relacje.push({ od: `g:G${gi}/`, do: id, rodzaj: 'zawiera', waga: 1 })
      if (d > 0) relacje.push({ od: id, do: `d:G${gi}/p${d - 1}.md`, rodzaj: 'podobny', waga: 0.8 })
      for (let k = 0; k < 3; k++) relacje.push({ od: id, do: `n:t${(d * 3 + k) % 20}`, rodzaj: 'uzywa', waga: 1 })
    }
  })
  for (let t = 0; t < 20; t++) byty.push({ id: `n:t${t}`, nazwa: `T${t}`, rodzaj: 'narzedzie', obszar: 'projekty', waga: 30 })
  // trzecia grupa ma własne pojęcia
  for (let d = 0; d < 20; d++) relacje.push({ od: `d:G2/p${d}.md`, do: `n:t${d}`, rodzaj: 'uzywa', waga: 1 })
  return { byty, relacje, statystyki: { byty: byty.length, relacje: relacje.length, pominiete_byty: 0 } }
}

describe('rozsunięcie dużych skupisk', () => {
  it('środki dwóch największych skupisk dzieli więcej niż suma ich mediany promieni', () => {
    const dane3 = grafTrzechGrup()
    const g = zbudujGraf(dane3)
    const srodki = srodkiSkupisk(g, dane3)
    const medianaPromieni = (s: (typeof srodki)[number]) => {
      const r = s.czlonkowie.map((id) => Math.hypot(g.getNodeAttribute(id, 'x') - s.x, g.getNodeAttribute(id, 'y') - s.y)).sort((a, b) => a - b)
      return r[r.length >> 1]
    }
    const [a, b] = srodki
    expect(Math.hypot(a.x - b.x, a.y - b.y)).toBeGreaterThan(2 * (medianaPromieni(a) + medianaPromieni(b)))
  })
})

describe('przykladySieci', () => {
  it('krótkie pojęcie małymi literami pokazuje jako skrót (pse → PSE)', () => {
    const w = przykladySieci({
      byty: [{ id: 'p:pse', nazwa: 'pse', rodzaj: 'pojecie', obszar: 'projekty', waga: 4 }],
      relacje: [],
      statystyki: { byty: 1, relacje: 0, pominiete_byty: 0 },
    })
    expect(w[0].tekst).toBe('Co łączy się z PSE?')
  })

  it('wybiera narzędzie, pojęcie i grupę o największej wadze', () => {
    const w = przykladySieci({
      byty: [
        { id: 'g:a/', nazwa: 'a', rodzaj: 'grupa', obszar: 'projekty', waga: 3 },
        { id: 'g:b/', nazwa: 'b', rodzaj: 'grupa', obszar: 'projekty', waga: 9 },
        { id: 'n:sql', nazwa: 'SQL', rodzaj: 'narzedzie', obszar: 'projekty', waga: 2 },
        { id: 'n:py', nazwa: 'Python', rodzaj: 'narzedzie', obszar: 'projekty', waga: 7 },
        { id: 'p:x', nazwa: 'popyt', rodzaj: 'pojecie', obszar: 'projekty', waga: 4 },
      ],
      relacje: [],
      statystyki: { byty: 5, relacje: 0, pominiete_byty: 0 },
    })
    expect(w).toEqual([
      { id: 'n:py', tekst: 'Gdzie używam Python?' },
      { id: 'p:x', tekst: 'Co łączy się z popyt?' },
      { id: 'g:b/', tekst: 'Pokaż skupisko b' },
    ])
  })
  it('pomija rodzaje, których nie ma w danych', () => {
    expect(przykladySieci({ byty: [], relacje: [], statystyki: { byty: 0, relacje: 0, pominiete_byty: 0 } })).toEqual([])
  })
})

describe('rozsunPodpisy', () => {
  it('rozsuwa nachodzące podpisy w pionie, nienachodzące zostawia', () => {
    const w = rozsunPodpisy([
      { x: 100, y: 200, szer: 120, wys: 40 },
      { x: 150, y: 200, szer: 120, wys: 40 },
      { x: 600, y: 200, szer: 120, wys: 40 },
    ])
    expect(w[0].y).toBe(200)
    expect(w[1].y).toBe(160)
    expect(w[2].y).toBe(200)
  })
})

describe('krawedzWidoczna', () => {
  it('z oddali tylko zawiera, podobny, odwołanie', () => {
    const k = { wszystkie: false, aktywna: false }
    expect(krawedzWidoczna('zawiera', k)).toBe(true)
    expect(krawedzWidoczna('podobny', k)).toBe(true)
    expect(krawedzWidoczna('odwoluje_sie', k)).toBe(true)
    expect(krawedzWidoczna('uzywa', k)).toBe(false)
    expect(krawedzWidoczna('wspomina', k)).toBe(false)
    expect(krawedzWidoczna('wspolwystepuje', k)).toBe(false)
  })
  it('krawędź wybranego lub najechanego bytu zawsze widoczna', () => {
    expect(krawedzWidoczna('wspomina', { wszystkie: false, aktywna: true })).toBe(true)
  })
  it('przełącznik „Wszystkie powiązania” pokazuje każdy rodzaj', () => {
    expect(krawedzWidoczna('wspolwystepuje', { wszystkie: true, aktywna: false })).toBe(true)
  })
})

describe('liczWidoczneKrawedzie', () => {
  it('liczy wg reguły widoczności i filtrów rodzajów', () => {
    const g = zbudujGraf(dane)
    const wszystkie = new Set(dane.byty.map((b) => b.id))
    // z oddali: zawiera + podobny
    expect(liczWidoczneKrawedzie(g, wszystkie, new Set(), false)).toBe(2)
    // wybrany a.md: jego uzywa i wspomina też
    expect(liczWidoczneKrawedzie(g, wszystkie, new Set(['d:projekty/a.md']), false)).toBe(4)
    expect(liczWidoczneKrawedzie(g, wszystkie, new Set(), true)).toBe(4)
    // ukryte grupy: znika „zawiera”
    wszystkie.delete('g:projekty')
    expect(liczWidoczneKrawedzie(g, wszystkie, new Set(), false)).toBe(1)
  })
})

describe('etykiety wg przybliżenia', () => {
  const czolowe = new Set(['p:model-prognoz'])
  const nic = { wymuszona: false, czolowe }
  const [grupa, dokument, , narzedzie, pojecie, czolowePojecie] = dane.byty
  it('z oddali: tylko czołowe byty (grupy mają etykiety skupisk)', () => {
    expect(etykietaWidoczna(czolowePojecie, 1.2, nic)).toBe(true)
    expect(etykietaWidoczna(pojecie, 1.2, nic)).toBe(false)
    expect(etykietaWidoczna(narzedzie, 1.2, nic)).toBe(false)
    expect(etykietaWidoczna(dokument, 1.2, nic)).toBe(false)
    expect(etykietaWidoczna(grupa, 1.2, nic)).toBe(false)
  })
  it('po przybliżeniu narzędzia, pojęcia i nazwy; przy dużym także dokumenty i grupy', () => {
    expect(etykietaWidoczna(narzedzie, 0.5, nic)).toBe(true)
    expect(etykietaWidoczna(pojecie, 0.5, nic)).toBe(true)
    expect(etykietaWidoczna(dokument, 0.5, nic)).toBe(false)
    expect(etykietaWidoczna(dokument, 0.2, nic)).toBe(true)
    expect(etykietaWidoczna(grupa, 0.2, nic)).toBe(true)
  })
  it('wybrany, najechany, sąsiedzi i źródła zawsze podpisane', () => {
    expect(etykietaWidoczna(dokument, 2, { wymuszona: true, czolowe })).toBe(true)
  })
  it('poziom przybliżenia zmienia się tylko na progach', () => {
    expect(poziomPrzyblizenia(1.5)).toBe(poziomPrzyblizenia(0.7))
    expect(poziomPrzyblizenia(0.5)).not.toBe(poziomPrzyblizenia(0.7))
    expect(poziomPrzyblizenia(0.2)).not.toBe(poziomPrzyblizenia(0.5))
  })
  it('etykiety skupisk gasną przy dużym przybliżeniu', () => {
    expect(jasnoscSkupisk(1)).toBe(1)
    expect(jasnoscSkupisk(0.1)).toBe(0)
    const srodek = jasnoscSkupisk(0.45)
    expect(srodek).toBeGreaterThan(0)
    expect(srodek).toBeLessThan(1)
  })
})

describe('najwazniejsze', () => {
  it('n najcięższych bytów niebędących dokumentami ani grupami', () => {
    expect(najwazniejsze(dane, 2)).toEqual(new Set(['p:model-prognoz', 'p:prognoz-popyt']))
  })
})

describe('kadrSasiadow', () => {
  const srodek = { x: 0, y: 0 }
  it('pomija sąsiadów daleko poza resztą (inne skupiska), żeby kamera nie oddalała się do całego grafu', () => {
    const blisko = ['a', 'b', 'c', 'd', 'e'].map((id, i) => ({ id, x: 0.02 * (i + 1), y: 0.01 }))
    const wynik = kadrSasiadow(srodek, [...blisko, { id: 'daleko', x: 0.9, y: 0.8 }])
    expect(wynik).toEqual(['a', 'b', 'c', 'd', 'e'])
  })
  it('sąsiedzi w jednym punkcie ze środkiem nie wyrzucają pozostałych z kadru', () => {
    const wPunkcie = ['a', 'b', 'c'].map((id) => ({ id, x: 0, y: 0 }))
    const wynik = kadrSasiadow(srodek, [...wPunkcie, { id: 'd', x: 0.1, y: 0 }, { id: 'e', x: 0.2, y: 0 }])
    expect(wynik).toEqual(['a', 'b', 'c', 'd', 'e'])
  })
  it('przy kilku sąsiadach zostawia wszystkich', () => {
    const kilku = [{ id: 'a', x: 0.01, y: 0 }, { id: 'b', x: 0.9, y: 0.9 }, { id: 'c', x: -0.5, y: 0 }]
    expect(kadrSasiadow(srodek, kilku)).toEqual(['a', 'b', 'c'])
  })
  it('równo rozłożeni sąsiedzi zostają w kadrze', () => {
    const krag = Array.from({ length: 8 }, (_, i) => ({ id: String(i), x: Math.cos(i) * 0.2, y: Math.sin(i) * 0.2 }))
    expect(kadrSasiadow(srodek, krag)).toHaveLength(8)
  })
})


describe('miejscePodpisu', () => {
  const podpis = { x: 100, szer: 80, wys: 20, gora: 200, dol: 300, srodek: 250, maksY: 1000, margines: 6 }
  it('domyślnie nad skupiskiem', () => {
    expect(miejscePodpisu({ ...podpis, obce: [] })).toBe(194)
  })
  it('pod skupiskiem, gdy nad nim leżą obce węzły (np. narzędzia)', () => {
    expect(miejscePodpisu({ ...podpis, obce: [{ x: 100, y: 185 }, { x: 120, y: 190 }] })).toBe(326)
  })
  it('na środku skupiska, gdy pod nim brak miejsca na płótnie', () => {
    expect(miejscePodpisu({ ...podpis, maksY: 310, obce: [{ x: 100, y: 185 }] })).toBe(260)
  })
  it('zostaje nad, gdy wszędzie indziej jest tłoczniej', () => {
    const obce = [{ x: 100, y: 185 }, { x: 100, y: 315 }, { x: 110, y: 318 }, { x: 100, y: 250 }, { x: 90, y: 255 }]
    expect(miejscePodpisu({ ...podpis, obce })).toBe(194)
  })
})
