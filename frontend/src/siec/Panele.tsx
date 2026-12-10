// Panele boczne widoku Sieć: „Filtry sieci” (lewa kolumna) i „Wybrany byt” (prawa kolumna).
import { useMemo, useState } from 'react'
import { Panel } from '../hud/elementy'
import { liczba } from '../format'
import type { Byt, GrafDane, RodzajBytu, Relacja } from '../typy'
import { RODZAJE, etykietaDokumentu, folderDokumentu, kolorBytu, przykladySieci, sasiedzi, szukajBytow, znakRodzaju } from './graf'

const JEDEN = Object.fromEntries(RODZAJE.map((r) => [r.rodzaj, r.jeden])) as Record<RodzajBytu, string>

const RELACJE: Record<Relacja['rodzaj'], string> = {
  zawiera: 'zawiera',
  odwoluje_sie: 'odwołanie',
  uzywa: 'używa',
  wspomina: 'wspomina',
  podobny: 'podobny',
  wspolwystepuje: 'współwyst.',
}

/* ---------- Filtry sieci ---------- */
type PropsFiltrow = {
  dane: GrafDane | null
  rodzaje: ReadonlySet<string>
  onPrzelacz(rodzaj: RodzajBytu): void
  wszystkiePowiazania: boolean
  onWszystkiePowiazania(wlaczone: boolean): void
  wybrany: string | null
  onWybierz(id: string): void
}

export function FiltrySieci({ dane, rodzaje, onPrzelacz, wszystkiePowiazania, onWszystkiePowiazania, wybrany, onWybierz }: PropsFiltrow) {
  const [fraza, setFraza] = useState('')
  const liczby = useMemo(() => {
    const m = new Map<string, number>()
    for (const b of dane?.byty ?? []) m.set(b.rodzaj, (m.get(b.rodzaj) ?? 0) + 1)
    return m
  }, [dane])
  const wyniki = useMemo(() => (dane ? szukajBytow(dane, fraza) : []), [dane, fraza])
  const widocznych = dane ? dane.byty.filter((b) => rodzaje.has(b.rodzaj)).length : 0

  return (
    <Panel kod="A·01" tytul="Filtry sieci" status={dane ? `${liczba(widocznych)} / ${liczba(dane.byty.length)}` : '—'} className="filtry-sieci">
      <ul className="rodzaje">
        {RODZAJE.map(({ rodzaj, nazwa }) => (
          <li key={rodzaj} data-rodzaj={rodzaj}>
            <label>
              <input type="checkbox" checked={rodzaje.has(rodzaj)} onChange={() => onPrzelacz(rodzaj)} />
              <i className="znak" style={znakRodzaju(rodzaj)} />
              <span>{nazwa}</span>
              <em className="ile">{liczba(liczby.get(rodzaj) ?? 0)}</em>
            </label>
          </li>
        ))}
      </ul>
      {/* z oddali płótno pokazuje tylko krawędzie strukturalne; tu można włączyć resztę */}
      <label className="wszystkie-powiazania" title="Pokaż też powiązania z pojęciami, narzędziami i nazwami">
        <input type="checkbox" checked={wszystkiePowiazania} onChange={(e) => onWszystkiePowiazania(e.target.checked)} />
        <span>Wszystkie powiązania</span>
      </label>
      <div className="szukaj-sieci">
        <input
          type="search"
          aria-label="Szukaj w sieci"
          placeholder="Szukaj w sieci…"
          value={fraza}
          onChange={(e) => setFraza(e.target.value)}
          disabled={!dane || dane.byty.length === 0}
        />
      </div>
      {fraza.trim() !== '' && (
        wyniki.length > 0 ? (
          <ul className="wyniki-sieci">
            {wyniki.map((b) => (
              <li key={b.id}>
                <button type="button" className={b.id === wybrany ? 'akt' : undefined} onClick={() => onWybierz(b.id)} title={b.id.slice(2)}>
                  <i style={{ ['--k' as string]: kolorBytu(b) }} />
                  <b>{b.nazwa}</b>
                  <small>{b.rodzaj === 'dokument' ? folderDokumentu(b) || JEDEN[b.rodzaj] : JEDEN[b.rodzaj]}</small>
                </button>
              </li>
            ))}
          </ul>
        ) : (
          <p className="zr-pusto">Brak bytów pasujących do frazy</p>
        )
      )}
    </Panel>
  )
}

/* ---------- Wybrany byt ---------- */
type PropsWybranego = {
  dane: GrafDane | null
  wybrany: string | null
  onWybierz(id: string): void
  onPodglad(byt: Byt): void
}

export function WybranyByt({ dane, wybrany, onWybierz, onPodglad }: PropsWybranego) {
  const byt = dane?.byty.find((b) => b.id === wybrany) ?? null
  const lista = useMemo(() => (dane && byt ? sasiedzi(dane, byt.id) : []), [dane, byt])
  const przyklady = useMemo(() => (dane ? przykladySieci(dane) : []), [dane])

  if (!byt) {
    return (
      <Panel kod="B·02" tytul="Wybrany byt" status="brak" className="fokus wybrany-byt">
        <div className="siec-wstep">
          <h3>Do czego służy Sieć</h3>
          <p>Sieć pokazuje, jak Twoje dokumenty łączą się przez narzędzia, pojęcia i nazwy.</p>
          <p>Zobaczysz, gdzie używasz danego narzędzia i które notatki dotyczą tego samego tematu.</p>
          <p>Dokumenty, na których ARGUS oparł ostatnią odpowiedź, świecą na czerwono.</p>
          {przyklady.length > 0 && (
            <ul className="siec-przyklady" aria-label="Przykłady">
              {przyklady.map((p) => (
                <li key={p.id}>
                  <button type="button" onClick={() => onWybierz(p.id)}>{p.tekst}</button>
                </li>
              ))}
            </ul>
          )}
          <p className="siec-linia">Linia to powiązanie: dokument używa narzędzia, wspomina pojęcie albo jest podobny do innego dokumentu.</p>
          <p className="zr-pusto">Kliknij węzeł w sieci albo wyszukaj byt w filtrach.</p>
        </div>
      </Panel>
    )
  }
  const dokument = byt.rodzaj === 'dokument'
  return (
    <Panel kod="B·02" tytul="Wybrany byt" status={JEDEN[byt.rodzaj]} className="fokus wybrany-byt">
      <div className="fokus-glowa" style={{ ['--k' as string]: kolorBytu(byt) }}>
        <span className="romb" />
        <div>
          <b>{byt.nazwa}</b>
          <small>{dokument ? byt.id.slice(2) : JEDEN[byt.rodzaj]}</small>
        </div>
      </div>
      <dl>
        <dt>Rodzaj</dt><dd>{JEDEN[byt.rodzaj]}</dd>
        <dt>Obszar</dt><dd>{byt.obszar}</dd>
        <dt>{dokument ? 'Fragmenty' : 'Dokumenty'}</dt><dd>{liczba(byt.waga)}</dd>
        <dt>Powiązania</dt><dd>{liczba(lista.length)}</dd>
      </dl>
      {dokument && (
        <button type="button" className="nasluch podglad-bytu" onClick={() => onPodglad(byt)}>
          Podgląd
        </button>
      )}
      {lista.length > 0 && (
        <ol className="sasiedzi" aria-label="Sąsiedzi">
          {lista.map(({ byt: s, rodzaj }) => (
            <li key={`${s.id}:${rodzaj}`}>
              <button type="button" onClick={() => onWybierz(s.id)} title={s.id.slice(2)}>
                <i style={{ ['--k' as string]: kolorBytu(s) }} />
                <b>{dane ? etykietaDokumentu(s, dane) : s.nazwa}</b>
                <small>{RELACJE[rodzaj as Relacja['rodzaj']] ?? rodzaj}</small>
              </button>
            </li>
          ))}
        </ol>
      )}
    </Panel>
  )
}
