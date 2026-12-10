import { describe, expect, it } from 'vitest'
import {
  etykietaDokumentu,
  folderDokumentu,
  idDokumentowZrodel,
  kolorBytu,
  przemnozAlfe,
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
  it('rozmiary wg reguł, maks. 16', () => {
    expect(rozmiarBytu(dane.byty[0])).toBe(14)
    expect(rozmiarBytu(dane.byty[1])).toBeCloseTo(4 + Math.log2(8))
    expect(rozmiarBytu(dane.byty[3])).toBeCloseTo(3 + 2 * Math.log2(4))
    expect(rozmiarBytu({ ...dane.byty[1], waga: 1e9 })).toBe(16)
    expect(rozmiarBytu({ ...dane.byty[3], waga: 1e9 })).toBe(16)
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
