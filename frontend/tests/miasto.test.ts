import { describe, expect, it } from 'vitest'
import { celeDronow, ukladMiasta, WIEZA } from '../src/miasto/uklad'
import type { Byt, GrafDane, Zadanie } from '../src/typy'

const dok = (sciezka: string, obszar: string, waga: number): Byt => ({ id: `d:${sciezka}`, nazwa: sciezka.split('/').pop()!, rodzaj: 'dokument', obszar, waga })
const dane: GrafDane = {
  byty: [
    dok('Projekty/Energia/a.md', 'projekty', 40),
    dok('Projekty/Energia/b.md', 'projekty', 2),
    dok('Projekty/Sklep/c.py', 'projekty', 8),
    dok('Notatki/d.md', 'wiedza', 5),
    dok('Kariera/cv.pdf', 'kariera', 3),
    { id: 'n:sql', nazwa: 'SQL', rodzaj: 'narzedzie', obszar: 'projekty', waga: 3 },
  ],
  relacje: [],
  statystyki: { byty: 6, relacje: 0, pominiete_byty: 0 },
}

describe('ukladMiasta', () => {
  const m = ukladMiasta(dane)

  it('jeden budynek na dokument i jedna dzielnica na obszar', () => {
    expect(m.budynki.map((b) => b.id).sort()).toEqual(dane.byty.filter((b) => b.rodzaj === 'dokument').map((b) => b.id).sort())
    expect(m.dzielnice.map((d) => d.obszar).sort()).toEqual(['kariera', 'projekty', 'wiedza'])
  })

  it('wyższy budynek dla dokumentu z większą liczbą fragmentów', () => {
    const wys = (id: string) => m.budynki.find((b) => b.id === id)!.wys
    expect(wys('d:Projekty/Energia/a.md')).toBeGreaterThan(wys('d:Projekty/Sklep/c.py'))
    expect(wys('d:Projekty/Sklep/c.py')).toBeGreaterThan(wys('d:Projekty/Energia/b.md'))
  })

  it('budynki się nie nakładają i stoją w swojej dzielnicy', () => {
    for (const a of m.budynki) {
      const d = m.dzielnice.find((x) => x.obszar === a.obszar)!
      expect(Math.abs(a.x - d.x) + a.szer / 2).toBeLessThanOrEqual(d.szer / 2 + 1e-9)
      expect(Math.abs(a.z - d.z) + a.szer / 2).toBeLessThanOrEqual(d.gl / 2 + 1e-9)
      for (const b of m.budynki) {
        if (a === b) continue
        const nachodza = Math.abs(a.x - b.x) < (a.szer + b.szer) / 2 && Math.abs(a.z - b.z) < (a.szer + b.szer) / 2
        expect(nachodza).toBe(false)
      }
    }
  })

  it('dzielnice nie zachodzą na wieżę ARGUS-a w środku ani na siebie', () => {
    for (const d of m.dzielnice) {
      const odWiezy = Math.max(Math.abs(d.x) - d.szer / 2, Math.abs(d.z) - d.gl / 2)
      expect(odWiezy).toBeGreaterThanOrEqual(WIEZA.promien)
    }
  })

  it('wynik jest powtarzalny', () => {
    expect(ukladMiasta(dane)).toEqual(m)
  })

  it('pusty graf daje puste miasto', () => {
    expect(ukladMiasta({ byty: [], relacje: [], statystyki: { byty: 0, relacje: 0, pominiete_byty: 0 } }).budynki).toEqual([])
  })
})

describe('celeDronow', () => {
  const zadanie = (kroki: Zadanie['kroki']): Zadanie => ({ id: 'z', tekst: '', status: 'trwa', kroki, odpowiedz: null, blad: null, czas_s: null })

  it('czytanie dokumentu leci do budynku, internet do anteny, inne narzędzia nigdzie', () => {
    const cele = celeDronow(zadanie([
      { nr: 1, mysl: '', narzedzie: 'czytaj_dokument', argumenty: { sciezka: 'Notatki/d.md' }, status: 'ok', wynik: '' },
      { nr: 2, mysl: '', narzedzie: 'szukaj_w_wikipedii', argumenty: { fraza: 'x' }, status: 'trwa', wynik: '' },
      { nr: 3, mysl: '', narzedzie: 'zapisz_notatke', argumenty: {}, status: 'czeka', wynik: '' },
    ]))
    expect(cele).toEqual([
      { nr: 1, cel: 'd:Notatki/d.md', aktywny: false },
      { nr: 2, cel: 'internet', aktywny: true },
    ])
  })

  it('szukanie w dokumentach leci do budynków z wyniku', () => {
    const cele = celeDronow(zadanie([
      { nr: 1, mysl: '', narzedzie: 'szukaj_w_dokumentach', argumenty: { fraza: 'x' }, status: 'ok',
        wynik: '[1] Projekty/Energia/a.md — Wstęp: tekst\n[2] Kariera/cv.pdf: tekst' },
    ]))
    expect(cele.map((c) => c.cel)).toEqual(['d:Projekty/Energia/a.md', 'd:Kariera/cv.pdf'])
  })

  it('bez zadania nie ma dronów', () => {
    expect(celeDronow(null)).toEqual([])
  })
})
