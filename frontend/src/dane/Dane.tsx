import { useEffect, useState } from 'react'
import { Panel } from '../hud/elementy'
import { liczba, liczbaDz } from '../format'

// Odpowiada GET /api/metryki (backend: Metryki.podsumowanie + statystyki świata)
export type DaneMetryk = {
  kpi: {
    pytania_7d: number
    mediana_s: number | null
    p90_s: number | null
    trafienie: number | null
    bledy: number
    zadania_7d: number
    zadania_wykonane: number | null
  }
  pytania_dziennie: { data: string; liczba: number }[]
  mozgi: { mozg: string; liczba: number; mediana_s: number | null; p90_s: number | null }[]
  narzedzia: { narzedzie: string; liczba: number; odmowy: number; bledy: number }[]
  swiat: { obszary: { obszar: string; pliki: number; fragmenty: number }[]; typy: { typ: string; pliki: number }[] }
}

const MOZGI: Record<string, string> = { lokalny: 'Lokalny', router: 'Darmowe', ollama: 'Bielik', claude: 'Claude', atrapa: 'Atrapa' }
const NARZEDZIA: Record<string, string> = {
  szukaj_w_dokumentach: 'Dokumenty', czytaj_dokument: 'Czytanie', szukaj_w_wikipedii: 'Wikipedia',
  pobierz_strone: 'Strona WWW', zapisz_notatke: 'Notatka',
}
const BRAK = '—'
const procent = (x: number | null) => (x === null ? BRAK : `${liczba(Math.round(x * 100))}%`)
const sekundy = (x: number | null) => (x === null ? BRAK : `${liczbaDz(x)} s`)

export function useMetryki(polaczony: boolean, odswiezMs = 30000) {
  const [dane, setDane] = useState<DaneMetryk | null>(null)
  const [blad, setBlad] = useState(false)
  useEffect(() => {
    if (!polaczony) return
    let zywy = true
    const pobierz = async () => {
      try {
        const odp = await fetch('/api/metryki')
        if (!odp.ok) throw new Error('metryki')
        const json = (await odp.json()) as DaneMetryk
        if (zywy) { setDane(json); setBlad(false) }
      } catch {
        if (zywy) setBlad(true)
      }
    }
    void pobierz()
    const id = setInterval(pobierz, odswiezMs)
    return () => { zywy = false; clearInterval(id) }
  }, [polaczony, odswiezMs])
  return { dane, blad }
}

function Kafel({ etykieta, wartosc, opis }: { etykieta: string; wartosc: string; opis: string }) {
  return (
    <div className="kafel">
      <small>{etykieta}</small>
      <b>{wartosc}</b>
      <span>{opis}</span>
    </div>
  )
}

/* Słupki pionowe: jedna seria, jedna oś Y, podpowiedź po najechaniu */
function PytaniaDziennie({ dni }: { dni: DaneMetryk['pytania_dziennie'] }) {
  const [najechany, setNajechany] = useState<number | null>(null)
  const max = Math.max(1, ...dni.map((d) => d.liczba))
  const szer = 600, wys = 120, gora = 8
  const krok = szer / dni.length
  const skala = [...new Set([0, Math.ceil(max / 2), max])]
  return (
    <figure className="wykres">
      <figcaption>Pytania dziennie · ostatnie 30 dni</figcaption>
      <svg viewBox={`0 0 ${szer + 30} ${wys + 22}`} role="img" aria-label="Liczba pytań dziennie w ostatnich 30 dniach">
        {skala.map((v) => {
          const y = gora + wys - (v / max) * wys
          return (
            <g key={v} className="os">
              <line x1={30} x2={szer + 30} y1={y} y2={y} />
              <text x={24} y={y + 3} textAnchor="end">{liczba(v)}</text>
            </g>
          )
        })}
        {dni.map((d, i) => {
          const h = (d.liczba / max) * wys
          return (
            <g key={d.data} onMouseEnter={() => setNajechany(i)} onMouseLeave={() => setNajechany(null)}>
              <rect className="cel" x={30 + i * krok} y={gora} width={krok} height={wys} />
              <rect className={`slupek ${najechany === i ? 'akt' : ''}`} x={30 + i * krok + 1} y={gora + wys - h}
                width={Math.max(1, krok - 2)} height={h} rx={Math.min(2, h / 2)} />
            </g>
          )
        })}
        <text className="os-x" x={30} y={wys + gora + 14}>{dni[0] ? `${dni[0].data.slice(8, 10)}.${dni[0].data.slice(5, 7)}` : ''}</text>
        <text className="os-x" x={szer + 30} y={wys + gora + 14} textAnchor="end">dziś</text>
      </svg>
      {najechany !== null && dni[najechany] && (
        <div className="dymek" role="status">
          {new Date(`${dni[najechany].data}T12:00`).toLocaleDateString('pl-PL', { weekday: 'short', day: 'numeric', month: 'short' })}
          : <b>{liczba(dni[najechany].liczba)}</b>
        </div>
      )}
      <details><summary>Tabela</summary>
        <table><thead><tr><th>Dzień</th><th>Pytania</th></tr></thead>
          <tbody>{dni.map((d) => <tr key={d.data}><td>{d.data}</td><td>{liczba(d.liczba)}</td></tr>)}</tbody></table>
      </details>
    </figure>
  )
}

/* Słupki poziome z podpisami: nazwa po lewej, wartość po prawej (tożsamość niesie tekst, nie kolor) */
function Paski({ tytul, wiersze, opis }: { tytul: string; wiersze: { nazwa: string; wartosc: number; tekst: string; dopisek?: string }[]; opis?: string }) {
  const max = Math.max(1e-9, ...wiersze.map((w) => w.wartosc))
  return (
    <figure className="wykres paski">
      <figcaption>{tytul}</figcaption>
      {wiersze.length === 0 ? <p className="zr-pusto">Brak danych.</p> : (
        <ul>
          {wiersze.map((w) => (
            <li key={w.nazwa} title={w.dopisek ? `${w.nazwa}: ${w.tekst} · ${w.dopisek}` : `${w.nazwa}: ${w.tekst}`}>
              <span className="pasek-nazwa">{w.nazwa}</span>
              <span className="pasek-tor"><i style={{ width: `${(w.wartosc / max) * 100}%` }} /></span>
              <span className="pasek-wartosc">{w.tekst}{w.dopisek && <small> {w.dopisek}</small>}</span>
            </li>
          ))}
        </ul>
      )}
      {opis && <p className="wykres-opis">{opis}</p>}
    </figure>
  )
}

export default function Dane({ dane, blad }: { dane: DaneMetryk | null; blad: boolean }) {
  if (!dane) {
    return <div className="dane"><p className="siec-komunikat">{blad ? 'Nie udało się wczytać metryk.' : 'Wczytuję metryki…'}</p></div>
  }
  const { kpi } = dane
  const pusto = dane.pytania_dziennie.every((d) => d.liczba === 0) && kpi.zadania_7d === 0
  return (
    <div className="dane">
      <div className="kafle">
        <Kafel etykieta="Pytania · 7 dni" wartosc={liczba(kpi.pytania_7d)} opis={kpi.bledy ? `w tym ${liczba(kpi.bledy)} z błędem` : 'bez błędów'} />
        <Kafel etykieta="Czas odpowiedzi" wartosc={sekundy(kpi.mediana_s)} opis={`mediana · p90 ${sekundy(kpi.p90_s)}`} />
        <Kafel etykieta="Trafienie w świat" wartosc={procent(kpi.trafienie)} opis="pytania ze źródłami z Twoich dokumentów" />
        <Kafel etykieta="Zadania agenta · 7 dni" wartosc={liczba(kpi.zadania_7d)} opis={`wykonane ${procent(kpi.zadania_wykonane)}`} />
      </div>
      {pusto && <p className="zr-pusto">Na razie pusto: zadaj kilka pytań w Rdzeniu albo zleć zadanie w Live, a tu pojawią się liczby. ARGUS zapisuje tylko liczby (czas, źródła, długości), nie treść rozmów.</p>}
      <PytaniaDziennie dni={dane.pytania_dziennie} />
      <div className="dane-siatka">
        <Paski tytul="Czas odpowiedzi wg mózgu · mediana, 30 dni"
          wiersze={dane.mozgi.map((m) => ({ nazwa: MOZGI[m.mozg] ?? m.mozg, wartosc: m.mediana_s ?? 0, tekst: sekundy(m.mediana_s), dopisek: `${liczba(m.liczba)} pyt.` }))} />
        <Paski tytul="Narzędzia agenta · użycia, 30 dni"
          wiersze={dane.narzedzia.map((n) => ({ nazwa: NARZEDZIA[n.narzedzie] ?? n.narzedzie, wartosc: n.liczba, tekst: liczba(n.liczba),
            dopisek: [n.odmowy ? `odmowy ${liczba(n.odmowy)}` : '', n.bledy ? `błędy ${liczba(n.bledy)}` : ''].filter(Boolean).join(' · ') || undefined }))} />
        <Paski tytul="Świat wiedzy · dokumenty wg obszaru"
          wiersze={dane.swiat.obszary.map((o) => ({ nazwa: o.obszar, wartosc: o.pliki, tekst: liczba(o.pliki), dopisek: `${liczba(o.fragmenty)} fragm.` }))} />
        <Paski tytul="Świat wiedzy · typy plików"
          wiersze={dane.swiat.typy.slice(0, 6).map((t) => ({ nazwa: t.typ, wartosc: t.pliki, tekst: liczba(t.pliki) }))} />
      </div>
    </div>
  )
}

export function EksportPowerBI() {
  return (
    <Panel kod="B·02" tytul="Eksport do Power BI" className="eksport">
      <p>Te same liczby jako model gwiazdy (fakty pytań, zadań, kroków i plików plus wymiary) do Power BI:</p>
      <code>uv run python -m argus.eksport</code>
      <p>Pliki trafiają do <code>~/.argus/eksport</code> i zawierają Twoje użycie, więc nie idą do repo. Dane
        demonstracyjne (syntetyczne) są w <code>powerbi/dane</code>.</p>
    </Panel>
  )
}
