// Źródła odpowiedzi: panel z listą fragmentów, podgląd pliku i odnośniki [n] w tekście odpowiedzi.
import { Fragment, useEffect, useRef, useState, type KeyboardEvent } from 'react'
import { createPortal } from 'react-dom'
import { liczba, odmiana, podzielOdnosniki } from '../format'
import type { Zrodlo } from '../typy'
import { kolorObszaru } from '../uklad'
import { Panel } from './elementy'

const nazwaPliku = (sciezka: string) => sciezka.split('/').pop() || sciezka
// Skala wyniku zależy od trybu (wektor: kosinus, hybryda: suma RRF), więc pasek pokazuje trafność względem najlepszego źródła
const procentWzgledny = (wynik: number, najlepszy: number) =>
  najlepszy > 0 ? Math.round(Math.min(Math.max(wynik / najlepszy, 0), 1) * 100) : 0

type Podswietlanie = {
  podswietlone: number | null
  onPodswietl(nr: number | null): void
  onOtworz(z: Zrodlo): void
}

/* ---------- panel ---------- */
type PropsPanelu = Podswietlanie & {
  zrodla: Zrodlo[]
  zadanoPytanie: boolean
  liczbaFragmentow: number | null
}

export function Zrodla({ zrodla, zadanoPytanie, liczbaFragmentow, podswietlone, onPodswietl, onOtworz }: PropsPanelu) {
  const lista = useRef<HTMLOListElement>(null)
  const najlepszy = Math.max(0, ...zrodla.map((z) => z.wynik))

  // Najechanie na [n] w odpowiedzi przewija listę do tej pozycji (gdy panel jest za niski na wszystkie);
  // gdy wskazujemy w samej liście, nie przewijamy, żeby pozycja nie uciekała spod kursora
  useEffect(() => {
    if (podswietlone === null || lista.current?.matches(':hover, :focus-within')) return
    lista.current?.querySelector(`[data-nr="${podswietlone}"]`)?.scrollIntoView?.({ block: 'nearest' })
  }, [podswietlone])

  const status = zadanoPytanie
    ? `${liczba(zrodla.length)} ${odmiana(zrodla.length, ['źródło', 'źródła', 'źródeł'])}`
    : 'czeka'

  return (
    <Panel kod="B·03" tytul="Źródła" status={status} className="zrodla">
      {zrodla.length > 0 ? (
        <ol ref={lista}>
          {zrodla.map((z, i) => {
            const proc = procentWzgledny(z.wynik, najlepszy)
            return (
            <li
              key={z.nr}
              data-nr={z.nr}
              className={podswietlone === z.nr ? 'swieci' : undefined}
              style={{ ['--k' as string]: kolorObszaru(z.obszar), ['--i' as string]: i }}
            >
              <button
                type="button"
                title={`${z.sciezka} · otwórz podgląd`}
                onClick={() => onOtworz(z)}
                onMouseEnter={() => onPodswietl(z.nr)}
                onMouseLeave={() => onPodswietl(null)}
                onFocus={() => onPodswietl(z.nr)}
                onBlur={() => onPodswietl(null)}
              >
                <span className="zr-glowa">
                  <span className="zr-nr">[{z.nr}]</span>
                  <b>{nazwaPliku(z.sciezka)}</b>
                  <span className="trafnosc" title={`trafność względem najlepszego źródła: ${proc}%`}>
                    <b style={{ width: `${proc}%` }} />
                  </span>
                </span>
                <span className="zr-meta">
                  <i />
                  <span>{z.obszar}{z.naglowek && ` · ${z.naglowek}`}</span>
                </span>
                <span className="zr-cytat">{z.cytat}</span>
              </button>
            </li>
            )
          })}
        </ol>
      ) : zadanoPytanie ? (
        <p className="zr-pusto">Brak źródeł w Twoim świecie</p>
      ) : (
        <div className="zr-pusto">
          <p>Zadaj pytanie — odpowiem ze źródłami z Twojego świata</p>
          {liczbaFragmentow !== null && (
            <p className="zr-licznik">
              <b>{liczba(liczbaFragmentow)}</b> {odmiana(liczbaFragmentow, ['fragment', 'fragmenty', 'fragmentów'])} wiedzy w indeksie
            </p>
          )}
        </div>
      )}
    </Panel>
  )
}

/* ---------- odnośniki [n] w odpowiedzi ---------- */
export function TekstZOdnosnikami({ tekst, zrodla, podswietlone, onPodswietl, onOtworz }: Podswietlanie & { tekst: string; zrodla: Zrodlo[] }) {
  return (
    <>
      {podzielOdnosniki(tekst).map((czesc, i) => {
        const z = typeof czesc === 'number' ? zrodla.find((x) => x.nr === czesc) : undefined
        if (typeof czesc === 'string') return <Fragment key={i}>{czesc}</Fragment>
        // numer bez źródła (np. model wymyślił [7]) zostaje zwykłym tekstem
        if (!z) return <Fragment key={i}>[{czesc}]</Fragment>
        return (
          <button
            key={i}
            type="button"
            className={`odnosnik ${podswietlone === z.nr ? 'swieci' : ''}`}
            style={{ ['--k' as string]: kolorObszaru(z.obszar) }}
            aria-label={`Źródło ${z.nr}: ${nazwaPliku(z.sciezka)}`}
            onClick={() => onOtworz(z)}
            onMouseEnter={() => onPodswietl(z.nr)}
            onMouseLeave={() => onPodswietl(null)}
            onFocus={() => onPodswietl(z.nr)}
            onBlur={() => onPodswietl(null)}
          >
            {z.nr}
          </button>
        )
      })}
    </>
  )
}

/* ---------- podgląd pliku ---------- */
type StanPodgladu = { rodzaj: 'laduje' } | { rodzaj: 'ok'; tekst: string } | { rodzaj: 'blad'; komunikat: string }

// Miejsce cytatu w pełnym tekście (cytat to początek fragmentu, fragmenty pochodzą z tego pliku)
function znajdzCytat(tekst: string, cytat: string): [number, number] | null {
  const c = cytat.trim()
  if (!c) return null
  for (const proba of [c, c.slice(0, 60)]) {
    const i = tekst.indexOf(proba)
    if (i >= 0) return [i, i + proba.length]
  }
  return null
}

const FOKUSOWALNE = 'button:not([disabled]), [tabindex="0"]'

export function PodgladZrodla({ zrodlo, onZamknij }: { zrodlo: Zrodlo; onZamknij(): void }) {
  const [stan, setStan] = useState<StanPodgladu>({ rodzaj: 'laduje' })
  const okno = useRef<HTMLDivElement>(null)
  const zamknij = useRef<HTMLButtonElement>(null)
  const znacznik = useRef<HTMLElement>(null)

  // App montuje podgląd z kluczem źródła, więc każde źródło zaczyna od stanu „laduje”
  useEffect(() => {
    let zywy = true
    fetch(`/api/zrodlo?sciezka=${encodeURIComponent(zrodlo.sciezka)}`)
      .then(async (odp) => {
        if (!zywy) return
        if (odp.status === 404) return setStan({ rodzaj: 'blad', komunikat: 'Tego źródła nie ma już w indeksie. Zapytaj ponownie, żeby odświeżyć źródła.' })
        if (!odp.ok) return setStan({ rodzaj: 'blad', komunikat: 'Nie udało się wczytać źródła.' })
        const dane = (await odp.json()) as { tekst: string }
        if (zywy) setStan({ rodzaj: 'ok', tekst: dane.tekst })
      })
      .catch(() => {
        if (zywy) setStan({ rodzaj: 'blad', komunikat: 'Rdzeń nie odpowiada, nie udało się wczytać źródła.' })
      })
    return () => {
      zywy = false
    }
  }, [zrodlo.sciezka])

  // Fokus: przy otwarciu na przycisk zamknięcia, po zamknięciu wraca tam, skąd otwarto podgląd
  useEffect(() => {
    const poprzedni = document.activeElement instanceof HTMLElement ? document.activeElement : null
    zamknij.current?.focus()
    return () => poprzedni?.focus()
  }, [])

  useEffect(() => {
    const esc = (e: globalThis.KeyboardEvent) => {
      if (e.key === 'Escape') onZamknij()
    }
    document.addEventListener('keydown', esc)
    return () => document.removeEventListener('keydown', esc)
  }, [onZamknij])

  // Po wczytaniu przewijamy do cytowanego miejsca
  useEffect(() => {
    if (stan.rodzaj === 'ok') znacznik.current?.scrollIntoView?.({ block: 'center' })
  }, [stan])

  // Tab nie wychodzi poza okno (okno modalne)
  const pulapka = (e: KeyboardEvent) => {
    if (e.key !== 'Tab' || !okno.current) return
    const el = [...okno.current.querySelectorAll<HTMLElement>(FOKUSOWALNE)]
    if (!el.length) return
    const [pierwszy, ostatni] = [el[0], el[el.length - 1]]
    if (e.shiftKey && document.activeElement === pierwszy) {
      e.preventDefault()
      ostatni.focus()
    } else if (!e.shiftKey && document.activeElement === ostatni) {
      e.preventDefault()
      pierwszy.focus()
    }
  }

  const miejsce = stan.rodzaj === 'ok' ? znajdzCytat(stan.tekst, zrodlo.cytat) : null

  return createPortal(
    <div className="podglad-tlo" onMouseDown={(e) => e.target === e.currentTarget && onZamknij()}>
      <div
        ref={okno}
        className="podglad"
        role="dialog"
        aria-modal="true"
        aria-labelledby="podglad-tytul"
        onKeyDown={pulapka}
        style={{ ['--k' as string]: kolorObszaru(zrodlo.obszar) }}
      >
        <header>
          {zrodlo.nr > 0 && <span className="zr-nr">[{zrodlo.nr}]</span>}
          <div className="podglad-nazwa">
            <h2 id="podglad-tytul">{nazwaPliku(zrodlo.sciezka)}</h2>
            <small>{zrodlo.sciezka}</small>
          </div>
          <span className="zr-meta"><i /><span>{zrodlo.obszar}</span></span>
          <button ref={zamknij} type="button" className="zamknij" aria-label="Zamknij podgląd" onClick={onZamknij}>
            <kbd>Esc</kbd> Zamknij
          </button>
        </header>
        <div className="podglad-tresc" tabIndex={0} aria-label="Treść źródła">
          {stan.rodzaj === 'laduje' && <p className="zr-pusto">Wczytuję źródło…</p>}
          {stan.rodzaj === 'blad' && <p className="podglad-blad" role="alert">{stan.komunikat}</p>}
          {stan.rodzaj === 'ok' && (
            <pre>
              {miejsce ? (
                <>
                  {stan.tekst.slice(0, miejsce[0])}
                  <mark ref={znacznik}>{stan.tekst.slice(miejsce[0], miejsce[1])}</mark>
                  {stan.tekst.slice(miejsce[1])}
                </>
              ) : (
                stan.tekst
              )}
            </pre>
          )}
        </div>
        <footer>
          <span>{zrodlo.naglowek ? `sekcja · ${zrodlo.naglowek}` : 'cały plik'}</span>
          {miejsce && <span className="podglad-legenda">podświetlony cytowany fragment</span>}
        </footer>
        <i className="rog r1" /><i className="rog r2" />
      </div>
    </div>,
    document.body,
  )
}
