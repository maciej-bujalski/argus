import { useEffect, useRef } from 'react'
import { Panel } from '../hud/elementy'
import { liczba, liczbaDz, odmiana } from '../format'
import type { KrokZadania, ProsbaZgody, StatusKroku, Zadanie } from '../typy'

// Narzędzia agenta (backend: argus/agent/narzedzia.py) opisane dla człowieka
export const NARZEDZIA: { nazwa: string; etykieta: string; opis: string; zgoda: boolean }[] = [
  { nazwa: 'szukaj_w_dokumentach', etykieta: 'Dokumenty', opis: 'szuka w Twoich notatkach i projektach', zgoda: false },
  { nazwa: 'czytaj_dokument', etykieta: 'Czytanie', opis: 'czyta cały dokument z pamięci wiedzy', zgoda: false },
  { nazwa: 'szukaj_w_wikipedii', etykieta: 'Wikipedia', opis: 'szuka w polskiej Wikipedii (internet)', zgoda: false },
  { nazwa: 'pobierz_strone', etykieta: 'Strona WWW', opis: 'czyta publiczną stronę https (internet)', zgoda: false },
  { nazwa: 'zapisz_notatke', etykieta: 'Notatka', opis: 'zapisuje plik w ~/.argus/workspace', zgoda: true },
]

const ETYKIETA = Object.fromEntries(NARZEDZIA.map((n) => [n.nazwa, n.etykieta]))
const STATUS: Record<StatusKroku, string> = { trwa: 'w toku', czeka: 'czeka na zgodę', ok: 'gotowe', blad: 'błąd', odmowa: 'odmowa' }

const PRZYKLADY = [
  'Sprawdź w Wikipedii, czym jest MAPE, i porównaj z tym, co mam w notatkach',
  'Znajdź w moich dokumentach, gdzie używam DuckDB, i zrób z tego krótką notatkę',
]

function argumentyKrotko(argumenty: Record<string, unknown>): string {
  return Object.entries(argumenty)
    .map(([k, v]) => {
      const tekst = typeof v === 'string' ? v : JSON.stringify(v)
      return `${k}: ${tekst.length > 80 ? `${tekst.slice(0, 80)}…` : tekst}`
    })
    .join(' · ')
}

function Krok({ krok }: { krok: KrokZadania }) {
  const nazwa = krok.narzedzie ? ETYKIETA[krok.narzedzie] ?? krok.narzedzie : '—'
  return (
    <li className={`krok krok-${krok.status}`}>
      <span className="krok-nr">{String(krok.nr).padStart(2, '0')}</span>
      <div className="krok-tresc">
        <div className="krok-glowa">
          <b>{nazwa}</b>
          <span className="krok-status">{STATUS[krok.status]}</span>
        </div>
        {krok.mysl && <p className="krok-mysl">{krok.mysl}</p>}
        {Object.keys(krok.argumenty).length > 0 && <code>{argumentyKrotko(krok.argumenty)}</code>}
        {krok.wynik && (
          <details>
            <summary>wynik</summary>
            <pre>{krok.wynik}</pre>
          </details>
        )}
      </div>
    </li>
  )
}

function Zgoda({ prosba, onZgoda }: { prosba: ProsbaZgody; onZgoda(id: string, decyzja: boolean): void }) {
  const nazwa = ETYKIETA[prosba.narzedzie] ?? prosba.narzedzie
  return (
    <div className="zgoda" role="alertdialog" aria-labelledby="zgoda-tytul">
      <h3 id="zgoda-tytul">ARGUS prosi o zgodę: {nazwa}</h3>
      <p>{prosba.opis}</p>
      <dl>
        {Object.entries(prosba.argumenty).map(([k, v]) => (
          <div key={k}>
            <dt>{k}</dt>
            <dd>{typeof v === 'string' ? v : JSON.stringify(v)}</dd>
          </div>
        ))}
      </dl>
      <div className="zgoda-przyciski">
        <button type="button" className="wyslij" onClick={() => onZgoda(prosba.id, true)}>Zezwól</button>
        <button type="button" className="nasluch" onClick={() => onZgoda(prosba.id, false)}>Odmów</button>
      </div>
    </div>
  )
}

type Props = {
  zadanie: Zadanie | null
  prosba: ProsbaZgody | null
  onZgoda(id: string, decyzja: boolean): void
  onPrzyklad(tekst: string): void
}

export default function Live({ zadanie, prosba, onZgoda, onPrzyklad }: Props) {
  // Nowy krok, prośba o zgodę albo wynik: przewijamy na dół, żeby było widać, co się dzieje teraz
  const pole = useRef<HTMLDivElement>(null)
  const ileKrokow = zadanie?.kroki.length ?? 0
  useEffect(() => {
    const el = pole.current
    if (el) el.scrollTop = el.scrollHeight
  }, [ileKrokow, prosba, zadanie?.status])
  if (!zadanie) {
    return (
      <div className="live">
        <div className="live-wstep">
          <h2>Do czego służy Live</h2>
          <p>Tu zlecasz zadanie na kilka kroków. ARGUS sam wybiera narzędzia: szuka w Twoich dokumentach,
            w Wikipedii i na stronach WWW, a na koniec może zapisać notatkę. Każdy krok widać na żywo.</p>
          <p>Zapis pliku zawsze czeka na Twoje kliknięcie, a każde użycie narzędzia trafia do dziennika
            audytu (~/.argus/audyt.jsonl). Zadania wymagają modelu językowego: mózgu Darmowe, Bielik albo Claude.</p>
          <ul className="siec-przyklady">
            {PRZYKLADY.map((p) => (
              <li key={p}><button type="button" onClick={() => onPrzyklad(p)}>{p}</button></li>
            ))}
          </ul>
        </div>
      </div>
    )
  }
  return (
    <div className="live" ref={pole}>
      <header className="live-glowa">
        <span className={`live-stan live-${zadanie.status}`}>
          {zadanie.status === 'trwa' ? 'w toku' : zadanie.status === 'koniec' ? 'wykonane' : 'przerwane'}
        </span>
        <h2>{zadanie.tekst}</h2>
      </header>
      <ol className="kroki">
        {zadanie.kroki.map((k) => <Krok key={k.nr} krok={k} />)}
        {zadanie.status === 'trwa' && !prosba && <li className="krok krok-mysli"><span className="krok-nr">··</span><p>ARGUS planuje następny krok…</p></li>}
      </ol>
      {prosba && <Zgoda prosba={prosba} onZgoda={onZgoda} />}
      {zadanie.status === 'koniec' && (
        <div className="live-wynik">
          <p>{zadanie.odpowiedz}</p>
          <small>{liczba(ileKrokow)} {odmiana(ileKrokow, ['krok', 'kroki', 'kroków'])} · {liczbaDz(zadanie.czas_s ?? 0)} s</small>
        </div>
      )}
      {zadanie.status === 'blad' && <p className="live-blad">{zadanie.blad}</p>}
    </div>
  )
}

export function NarzedziaAgenta() {
  return (
    <Panel kod="B·02" tytul="Narzędzia agenta" status={`${NARZEDZIA.length}`} className="narzedzia-agenta">
      <ul>
        {NARZEDZIA.map((n) => (
          <li key={n.nazwa}>
            <b>{n.etykieta}</b>
            {n.zgoda && <em>wymaga zgody</em>}
            <small>{n.opis}</small>
          </li>
        ))}
      </ul>
    </Panel>
  )
}
