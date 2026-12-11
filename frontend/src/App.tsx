import { useCallback, useEffect, useMemo, useRef, useState, type FormEvent } from 'react'
import Scena from './Scena'
import { Luk, Oscyloskop, Panel, Widmo, useFps } from './hud/elementy'
import { powiedz, syntezaDostepna, useRozpoznawanie } from './glos'
import { rozpoznawanieNaSerwerze, useRozpoznawanieLokalne, useTrybGlosu } from './glosLokalny'
import { dlugaOdpowiedz, liczba, liczbaDz, odmiana } from './format'
import { komunikatOffline, usePolaczenie } from './polaczenie'
import { kolorObszaru } from './uklad'
import { PodgladZrodla, TekstZOdnosnikami, Zrodla } from './hud/Zrodla'
import { Mozgi } from './hud/Mozgi'
import type { Byt, RodzajBytu, Zrodlo } from './typy'
import Siec from './siec/Siec'
import { useGrafDane } from './siec/dane'
import { FiltrySieci, WybranyByt } from './siec/Panele'
import { RODZAJE } from './siec/graf'
import Live, { NARZEDZIA, NarzedziaAgenta } from './live/Live'
import Dane, { EksportPowerBI, useMetryki } from './dane/Dane'
import Miasto, { OpisMiasta } from './miasto/Miasto'

const godzina = () => new Date().toLocaleTimeString('pl-PL')
const BRAK = '—'
const MAX_WPISOW = 9

type Widok = 'rdzen' | 'siec' | 'live' | 'dane' | 'miasto'

// Zakładki z dalszych etapów: nieaktywne, podpis pokazuje się po najechaniu
const ZAKLADKI: { nazwa: string; etap: number | null; widok?: Widok }[] = [
  { nazwa: 'Rdzeń', etap: null, widok: 'rdzen' },
  { nazwa: 'Sieć', etap: null, widok: 'siec' },
  { nazwa: 'Live', etap: null, widok: 'live' },
  { nazwa: 'Miasto', etap: null, widok: 'miasto' },
  { nazwa: 'Dane', etap: null, widok: 'dane' },
]
const WSZYSTKIE_RODZAJE: ReadonlySet<string> = new Set(RODZAJE.map((r) => r.rodzaj))

// Dokument z grafu jako „źródło” dla istniejącego podglądu pliku (nr 0 = bez odnośnika [n])
const zrodloDokumentu = (b: Byt): Zrodlo => ({ nr: 0, sciezka: b.id.slice(2), obszar: b.obszar, naglowek: '', cytat: '', wynik: 0 })

// Ozdobny kod z id węzła (stały dla danego węzła)
function kodWezla(id: string): string {
  let h = 0
  for (const c of id) h = (h * 31 + c.charCodeAt(0)) & 0xffff
  return `0x${h.toString(16).toUpperCase().padStart(4, '0')}`
}

export default function App() {
  const p = usePolaczenie()
  const { stan, swiat, fokus, polaczony, pytanie, odpowiedz, blad, wymiany, czasOdpowiedzi, zrodla, zadanoPytanie } = p
  const [zegar, setZegar] = useState(godzina())
  const [pole, setPole] = useState('')
  const [pokazane, setPokazane] = useState(0)
  const [skanId, setSkanId] = useState<string | null>(null)
  const [podswietlone, setPodswietlone] = useState<number | null>(null) // nr źródła wskazany w panelu albo w odpowiedzi
  const [otwarte, setOtwarte] = useState<Zrodlo | null>(null) // źródło w podglądzie
  const zamknijPodglad = useCallback(() => setOtwarte(null), [])
  const fps = useFps()
  const [widok, setWidok] = useState<Widok>('rdzen')
  const { stan: stanGrafu, dane: graf, ponow: ponowGraf } = useGrafDane(polaczony)
  const metryki = useMetryki(polaczony && widok === 'dane')
  const [rodzaje, setRodzaje] = useState<ReadonlySet<string>>(WSZYSTKIE_RODZAJE)
  const [wybranyByt, setWybranyByt] = useState<string | null>(null)
  const [wybranyBudynek, setWybranyBudynek] = useState<string | null>(null)
  const [wszystkiePowiazania, setWszystkiePowiazania] = useState(false)
  const przelaczRodzaj = useCallback((r: RodzajBytu) => {
    setRodzaje((stare) => {
      const nowe = new Set(stare)
      if (nowe.has(r)) nowe.delete(r)
      else nowe.add(r)
      return nowe
    })
  }, [])

  const wezly = useMemo(() => swiat?.wezly ?? [], [swiat])
  const wolny = polaczony && stan === 'czuwanie'

  /* ---------- mowa ---------- */
  const { zapytaj } = p
  const naTekst = useCallback((t: string) => { if (wolny) zapytaj(t) }, [wolny, zapytaj])
  const trybGlosu = useTrybGlosu(polaczony)
  const whisper = rozpoznawanieNaSerwerze(trybGlosu.rozpoznawanie)
  const glosPrzegladarki = useRozpoznawanie({ naTekst, slowoBudzace: 'argus' })
  const glosLokalny = useRozpoznawanieLokalne({ naTekst, wlaczone: whisper })
  // Rozpoznawanie na serwerze ARGUS-a, gdy je ma (Whisper, faster-whisper, Groq); inaczej w Chrome (chmura Google)
  const glos = whisper && glosLokalny.dostepne ? glosLokalny : glosPrzegladarki
  // Do odpowiedzi /api/glos nie wiemy, czy będzie Whisper: mikrofon czeka, żeby nie zacząć przez chmurę Google
  const glosGotowy = trybGlosu.gotowy
  const sluchajRaz = glosGotowy ? glos.sluchajRaz : () => {}
  const syntezaOk = syntezaDostepna()
  const czasBladu = useMemo(() => godzina(), [glos.blad]) // eslint-disable-line react-hooks/exhaustive-deps
  const lokalne = [
    ...(glos.blad ? [{ czas: czasBladu, tekst: glos.blad, rodzaj: 'akcent' as const }] : []),
    ...(glos.dostepne || !glosGotowy ? [] : [{ czas: czasBladu, tekst: 'Rozpoznawanie mowy niedostępne, użyj Chrome', rodzaj: 'akcent' as const }]),
  ]
  // wpisy lokalne na początku, żeby nie wypadały z listy, gdy serwer ma już komplet wpisów
  const dziennik = [...lokalne, ...p.dziennik].slice(0, MAX_WPISOW)

  // Po odpowiedzi: mówimy ją na głos, potem dajemy znać backendowi (mowienie_koniec)
  const odpRef = useRef(odpowiedz)
  odpRef.current = odpowiedz
  const koniecRef = useRef(p.mowienieKoniec)
  koniecRef.current = p.mowienieKoniec
  // Długa odpowiedź przewija się w polu; podczas pisania trzymamy widok na ostatniej linii
  const odpPoleRef = useRef<HTMLParagraphElement>(null)
  useEffect(() => {
    const pole = odpPoleRef.current
    if (pole) pole.scrollTop = pole.scrollHeight
  }, [pokazane])
  useEffect(() => {
    if (wymiany === 0) return
    void powiedz(odpRef.current).then(() => koniecRef.current())
  }, [wymiany])

  // Spacja = jednorazowe nasłuchiwanie (poza polami tekstowymi i przyciskami)
  const razRef = useRef(sluchajRaz)
  razRef.current = sluchajRaz
  useEffect(() => {
    const klawisz = (e: KeyboardEvent) => {
      if (e.code !== 'Space' || e.repeat) return
      const t = e.target as HTMLElement | null
      if (t && ['INPUT', 'TEXTAREA', 'BUTTON', 'SELECT'].includes(t.tagName)) return
      if (t?.closest('[role="dialog"]')) return // w podglądzie źródła spacja przewija tekst
      e.preventDefault()
      razRef.current()
    }
    addEventListener('keydown', klawisz)
    return () => removeEventListener('keydown', klawisz)
  }, [])

  useEffect(() => {
    const id = setInterval(() => setZegar(godzina()), 1000)
    return () => clearInterval(id)
  }, [])

  // Spoczynek, zanim padnie pierwsze pytanie: rdzeń "rozgląda się" po świecie (tylko wizualnie)
  useEffect(() => {
    if (stan !== 'czuwanie' || fokus !== null || wezly.length < 2) return
    const id = setInterval(() => {
      setSkanId((a) => {
        const i = wezly.findIndex((w) => w.id === a)
        return wezly[(i + 1) % wezly.length].id
      })
    }, 4200)
    return () => clearInterval(id)
  }, [stan, fokus, wezly])

  const aktywnyId = fokus ?? skanId
  const wezel = wezly.find((w) => w.id === aktywnyId) ?? wezly[0] ?? null
  const indeksWezla = wezel ? wezly.indexOf(wezel) : -1

  /* ---------- odpowiedź: efekt maszyny do pisania ---------- */
  const powitanie = polaczony ? 'Systemy pracują, sir. Czekam na polecenie.' : komunikatOffline(window.location.hostname)
  const tekstOdp = blad ?? (odpowiedz || (stan === 'mysle' ? '…' : powitanie))
  const poprzedni = useRef('')
  useEffect(() => {
    // nowy tekst, który nie jest ciągiem dalszym poprzedniego, pisze się od początku
    if (!tekstOdp.startsWith(poprzedni.current)) setPokazane(0)
    poprzedni.current = tekstOdp
  }, [tekstOdp])
  const dlugoscRef = useRef(0)
  dlugoscRef.current = tekstOdp.length
  useEffect(() => {
    const id = setInterval(() => setPokazane((n) => (n >= dlugoscRef.current ? n : n + 2)), 18)
    return () => clearInterval(id)
  }, [])

  // Prośba o zgodę jest tylko w widoku Live: przełączamy tam, żeby nie przepadła po cichu
  const idProsby = p.prosba?.id
  useEffect(() => {
    if (idProsby) setWidok('live')
  }, [idProsby])
  const zadanieTrwa = p.zadanie?.status === 'trwa'
  const wolnePole = widok === 'live' ? polaczony && !zadanieTrwa : wolny
  const wyslij = (e: FormEvent) => {
    e.preventDefault()
    const tekst = pole.trim()
    if (!tekst || !wolnePole) return
    setPole('')
    if (widok === 'live') p.zlecZadanie(tekst)
    else zapytaj(tekst)
  }

  const etykietaStanu = { czuwanie: 'Czuwanie', mysle: 'Analiza', mowie: 'Transmisja' }[stan]

  const moduly: [string, 'ok' | 'off', string][] = [
    ['Rdzeń językowy', polaczony ? 'ok' : 'off', polaczony ? (p.mozg?.opcje.find((o) => o.nazwa === p.mozg?.aktualny)?.etykieta ?? 'online') : 'offline'],
    ['Rozpoznawanie mowy', glos.dostepne ? 'ok' : 'off', !glos.dostepne ? 'brak' : glos === glosLokalny ? 'Whisper' : 'Chrome'],
    ['Synteza mowy', syntezaOk ? 'ok' : 'off', syntezaOk ? 'pl-PL' : 'brak'],
    ['Świat wiedzy', swiat ? 'ok' : 'off', swiat ? `${liczba(new Set(swiat.wezly.map((w) => w.obszar)).size)} obsz.` : BRAK],
    ['Graf wiedzy', graf ? 'ok' : 'off', graf ? `${liczba(graf.byty.length)} ${odmiana(graf.byty.length, ['byt', 'byty', 'bytów'])}` : BRAK],
    ['Internet', 'ok', 'wiki, www'],
    ['Agent zadań', 'ok', `${NARZEDZIA.length} narz.`],
    ['Miasto 3D', graf ? 'ok' : 'off', graf ? 'z grafu' : BRAK],
  ]
  const aktywneModuly = moduly.filter((m) => m[1] === 'ok').length

  const aktywnosc = swiat?.aktywnosc_24h ?? []
  const maxAkt = Math.max(1, ...aktywnosc)

  return (
    <div className={`app stan-${stan} widok-${widok}`}>
      {widok === 'rdzen' && <div className="scena"><Scena stan={stan} wezly={wezly} fokus={wezel?.id ?? null} /></div>}
      {widok === 'miasto' && <Miasto dane={graf} stanGrafu={stanGrafu} zrodla={zrodla} zadanie={p.zadanie} wybrany={wybranyBudynek} onWybierz={setWybranyBudynek} />}
      {widok === 'dane' && <Dane dane={metryki.dane} blad={metryki.blad} />}
      {widok === 'live' && <Live zadanie={p.zadanie} prosba={p.prosba} onZgoda={p.zgoda} onPrzyklad={setPole} />}
      {widok === 'siec' && <Siec dane={graf} stanGrafu={stanGrafu} onPonow={ponowGraf} rodzaje={rodzaje} wszystkiePowiazania={wszystkiePowiazania} wybrany={wybranyByt} onWybierz={setWybranyByt} zrodla={zrodla} />}
      <div className="siatka-hud" />
      <i className="naroznik n-lg" /><i className="naroznik n-pg" /><i className="naroznik n-ld" /><i className="naroznik n-pd" />

      {/* górny pasek */}
      <header className="pasek">
        <div className="logo">
          <svg viewBox="0 0 40 40"><circle cx="20" cy="20" r="17" /><circle cx="20" cy="20" r="11" className="l2" /><path d="M12 15h16l-8 14z" /></svg>
          <div>
            <h1>A.R.G.U.S</h1>
            <p>Lokalny rdzeń · etap 7 · <span className="mig">●</span> {polaczony ? 'online' : 'offline'}</p>
          </div>
        </div>
        <nav>
          {ZAKLADKI.map((z, i) => (
            <button
              key={z.nazwa}
              type="button"
              className={z.widok === widok ? 'akt' : ''}
              onClick={z.widok ? () => setWidok(z.widok!) : undefined}
              aria-pressed={z.widok ? z.widok === widok : undefined}
              disabled={z.etap !== null}
              aria-disabled={z.etap !== null}
              title={z.etap !== null ? `etap ${z.etap}` : undefined}
              data-etap={z.etap !== null ? `etap ${z.etap}` : undefined}
            >
              <span>0{i + 1}</span>{z.nazwa}
            </button>
          ))}
        </nav>
        <div className="pasek-prawo">
          <div className="chip"><span className={`kropka ${polaczony ? 'ok' : ''}`} />Rdzeń · {polaczony ? 'online' : 'offline'}</div>
          <div className="chip"><span className={`kropka ${swiat ? 'ok' : ''}`} />Świat · {swiat ? `${liczba(swiat.liczba_wezlow)} ${odmiana(swiat.liczba_wezlow, ['fragment', 'fragmenty', 'fragmentów'])}` : BRAK}</div>
          <div className="zegar">{zegar}<small>{new Date().toLocaleDateString('pl-PL', { weekday: 'short', day: 'numeric', month: 'short' })}</small></div>
        </div>
      </header>

      {/* lewa kolumna */}
      <aside className="kolumna lewa">
        {widok === 'siec' ? (
          <FiltrySieci dane={graf} rodzaje={rodzaje} onPrzelacz={przelaczRodzaj} wszystkiePowiazania={wszystkiePowiazania} onWszystkiePowiazania={setWszystkiePowiazania} wybrany={wybranyByt} onWybierz={setWybranyByt} />
        ) : (
        <Panel kod="A·01" tytul="Moduły systemu" status={`${aktywneModuly}/${moduly.length}`}>
          <ul className="moduly">
            {moduly.map(([n, s, opis]) => (
              <li key={n} className={s}>
                <span>{n}</span>
                <i><b style={{ width: s === 'ok' ? '100%' : '0%' }} /></i>
                <em>{opis}</em>
              </li>
            ))}
          </ul>
        </Panel>
        )}
        <Panel kod="A·02" tytul="Sygnał głosowy" status={etykietaStanu}>
          <Oscyloskop stan={stan} />
          <div className="podpis-osc"><span>pl-PL</span><span>mikrofon {glos.slucha ? 'słucha' : 'cisza'}</span><span>nasłuch {glos.nasluch ? 'wł.' : 'wył.'}</span></div>
          <button
            type="button"
            className={`nasluch ${glos.nasluch ? 'wl' : ''}`}
            onClick={glos.przelaczNasluch}
            disabled={!glos.dostepne || !glosGotowy}
            title={glos.dostepne ? undefined : 'Użyj Chrome'}
            aria-pressed={glos.nasluch}
          >
            Nasłuch: Argus · {glos.nasluch ? 'wł.' : 'wył.'}
          </button>
        </Panel>
        <Panel kod="A·03" tytul="Dziennik zdarzeń" className="dziennik">
          <ol>
            {dziennik.map((w, i) => (
              <li key={`${w.czas}-${i}`} className={w.rodzaj === 'info' ? undefined : w.rodzaj}><time>{w.czas}</time>{w.tekst}</li>
            ))}
          </ol>
        </Panel>
      </aside>

      {/* prawa kolumna */}
      <aside className="kolumna prawa">
        <Panel kod="B·01" tytul="Diagnostyka" status={polaczony ? 'nominalnie' : 'offline'}>
          <div className="luki">
            <Luk wartosc={fps / 120} tekst={fps > 0 ? liczba(fps) : BRAK} etykieta="kl./s" />
            <Luk wartosc={czasOdpowiedzi ? Math.min(czasOdpowiedzi / 10, 1) : 0} tekst={czasOdpowiedzi !== null ? liczbaDz(czasOdpowiedzi) : BRAK} etykieta="odp. s" kolor="var(--szkarlat)" />
            <Luk wartosc={Math.min(wymiany / 20, 1)} tekst={liczba(wymiany)} etykieta="wymiany" />
          </div>
        </Panel>
        {widok === 'miasto' ? (
          <OpisMiasta dane={graf} wybrany={wybranyBudynek} onPodglad={(id) => {
            const byt = graf?.byty.find((b) => b.id === id)
            if (byt) setOtwarte(zrodloDokumentu(byt))
          }} />
        ) : widok === 'dane' ? (
          <EksportPowerBI />
        ) : widok === 'live' ? (
          <NarzedziaAgenta />
        ) : widok === 'siec' ? (
          <WybranyByt dane={graf} wybrany={wybranyByt} onWybierz={setWybranyByt} onPodglad={(b) => setOtwarte(zrodloDokumentu(b))} />
        ) : (
        <Panel kod="B·02" tytul="Fokus rdzenia" status={stan === 'mysle' ? 'analiza' : 'skan'} className="fokus">
          <div className="fokus-glowa" style={{ ['--k' as string]: stan === 'mysle' ? 'var(--szkarlat)' : wezel ? kolorObszaru(wezel.obszar) : 'var(--cyjan)' }}>
            <span className="romb" />
            <div><b>{wezel?.nazwa ?? BRAK}</b><small>{wezel?.opis ?? 'brak danych świata'}</small></div>
            <code>{wezel ? kodWezla(wezel.id) : BRAK}</code>
          </div>
          <dl>
            <dt>Obszar</dt><dd>{wezel?.obszar ?? BRAK}</dd>
            <dt>Pozycja</dt><dd>{wezel ? `${liczba(indeksWezla + 1)} / ${liczba(wezly.length)}` : BRAK}</dd>
            <dt>Fragmenty wiedzy</dt><dd>{swiat ? liczba(swiat.liczba_wezlow) : BRAK}</dd>
            <dt>Powiązania</dt><dd>{swiat ? liczba(swiat.liczba_polaczen) : BRAK}</dd>
          </dl>
        </Panel>
        )}
        <Zrodla
          zrodla={zrodla}
          zadanoPytanie={zadanoPytanie}
          liczbaFragmentow={swiat ? swiat.liczba_wezlow : null}
          podswietlone={podswietlone}
          onPodswietl={setPodswietlone}
          onOtworz={setOtwarte}
        />
        {/* aktywnosc_24h: pliki świata wg godziny modyfikacji (z całego okresu, nie z ostatniej doby) */}
        {/* w widoku Sieć miejsce po wykresie aktywności dostają źródła (podświetlone też w sieci) */}
        {widok === 'rdzen' && <Panel kod="B·04" tytul="Aktywność plików" status="wg godz.">
          <div className="slupki">
            {(aktywnosc.length ? aktywnosc : Array(24).fill(0)).map((x, i) => (
              <i key={i} style={{ height: `${(0.08 + 0.92 * (x / maxAkt)) * 100}%` }} className={i === new Date().getHours() ? 'teraz' : ''} />
            ))}
          </div>
          <div className="podpis-osc"><span>00</span><span>06</span><span>12</span><span>18</span><span>24</span></div>
        </Panel>}
      </aside>

      {/* środek: podpis rdzenia */}
      {widok === 'rdzen' && <div className="podpis-rdzenia">
        <span className="linia" />
        <div><b>{etykietaStanu}</b><small>rdzeń{wezel ? ` · ${wezel.nazwa.toLowerCase()}` : ''}</small></div>
        <span className="linia" />
      </div>}

      {/* dół: rozmowa */}
      <section className="rozmowa">
        {widok !== 'live' && widok !== 'dane' && pytanie && <p className="ty"><span>Ty ›</span> {pytanie}</p>}
        <p hidden={widok === 'live' || widok === 'dane'} ref={odpPoleRef} className={`odp ${blad ? 'blad' : ''} ${dlugaOdpowiedz(tekstOdp) ? 'dluga' : ''}`}>
          <TekstZOdnosnikami
            tekst={tekstOdp.slice(0, pokazane)}
            zrodla={zrodla}
            podswietlone={podswietlone}
            onPodswietl={setPodswietlone}
            onOtworz={setOtwarte}
          />
          <span className="kursor">▍</span>
        </p>
        <Mozgi mozg={p.mozg} wolny={polaczony && stan !== 'mysle'} onZmien={p.zmienMozg} />
        <form onSubmit={wyslij} className="wejscie">
          <button
            type="button"
            className={`mik ${glos.slucha ? 'slucha' : ''}`}
            aria-label="Mów"
            onClick={sluchajRaz}
            disabled={!glos.dostepne || !glosGotowy}
            title={glos.dostepne ? (glos === glosLokalny ? 'Mów (spacja) · Whisper na tym komputerze' : 'Mów (spacja)') : 'Użyj Chrome'}
          >
            <svg viewBox="0 0 24 24"><rect x="9" y="3" width="6" height="11" rx="3" /><path d="M5 11a7 7 0 0 0 14 0M12 18v3" /></svg>
          </button>
          <input
            value={pole}
            onChange={(e) => setPole(e.target.value)}
            readOnly={!wolnePole}
            placeholder={!polaczony ? 'Rdzeń offline…' : widok === 'live' ? 'Zleć zadanie na kilka kroków…' : 'Wydaj polecenie albo powiedz „Argus”…'}
          />
          <span className="skrot">⏎</span>
          {widok === 'live' && zadanieTrwa ? (
            <button type="button" className="wyslij" onClick={p.zatrzymajZadanie}>Zatrzymaj</button>
          ) : (
            <button type="submit" className="wyslij" disabled={!wolnePole}>{widok === 'live' ? 'Zleć' : 'Wykonaj'}</button>
          )}
        </form>
        <Widmo stan={stan} />
      </section>

      {otwarte && <PodgladZrodla key={`${otwarte.nr}:${otwarte.sciezka}`} zrodlo={otwarte} onZamknij={zamknijPodglad} />}
    </div>
  )
}
