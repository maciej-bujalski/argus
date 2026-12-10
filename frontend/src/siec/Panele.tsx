// Panele boczne widoku Sieć: „Filtry sieci” (lewa kolumna) i „Wybrany byt” (prawa kolumna).
import { useMemo, useState, type CSSProperties } from 'react'
import { Panel } from '../hud/elementy'
import { liczba } from '../format'
import type { Byt, GrafDane, RodzajBytu, Relacja } from '../typy'
import { kolorObszaru } from '../uklad'
import { RODZAJE, etykietaDokumentu, folderDokumentu, kolorBytu, sasiedzi, szukajBytow } from './graf'

const JEDEN = Object.fromEntries(RODZAJE.map((r) => [r.rodzaj, r.jeden])) as Record<RodzajBytu, string>

const RELACJE: Record<Relacja['rodzaj'], string> = {
  zawiera: 'zawiera',
  odwoluje_sie: 'odwołanie',
  uzywa: 'używa',
  wspomina: 'wspomina',
  podobny: 'podobny',
  wspolwystepuje: 'współwyst.',
}

// Znak rodzaju w legendzie: grupy i dokumenty mają kolor swojego obszaru, więc dostają znak ze wszystkimi
// trzema kolorami obszarów; pozostałe rodzaje mają jeden stały kolor
const OBSZARY = ['projekty', 'wiedza', 'kariera']

function znakRodzaju(rodzaj: RodzajBytu): CSSProperties {
  if (rodzaj === 'grupa' || rodzaj === 'dokument') {
    const [a, b, c] = OBSZARY.map(kolorObszaru)
    return { ['--k' as string]: b, background: `conic-gradient(${a} 0 33%, ${b} 33% 66%, ${c} 66% 100%)` }
  }
  return { ['--k' as string]: kolorBytu({ id: '', nazwa: '', rodzaj, obszar: 'projekty', waga: 0 }) }
}

/* ---------- Filtry sieci ---------- */
type PropsFiltrow = {
  dane: GrafDane | null
  rodzaje: ReadonlySet<string>
  onPrzelacz(rodzaj: RodzajBytu): void
  wybrany: string | null
  onWybierz(id: string): void
}

export function FiltrySieci({ dane, rodzaje, onPrzelacz, wybrany, onWybierz }: PropsFiltrow) {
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

  if (!byt) {
    return (
      <Panel kod="B·02" tytul="Wybrany byt" status="brak" className="fokus wybrany-byt">
        <p className="zr-pusto">Kliknij węzeł w sieci albo wyszukaj byt w filtrach</p>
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
