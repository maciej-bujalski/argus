// Widok Sieć: graf wiedzy narysowany przez Sigmę (WebGL) na środku HUD.
// Z oddali widać strukturę (skupiska grup z podpisami), szczegóły pojawiają się po przybliżeniu,
// najechaniu i kliknięciu.
import { useEffect, useMemo, useRef, useState } from 'react'
import Sigma from 'sigma'
import type { NodeHoverDrawingFunction } from 'sigma/rendering'
import type { GrafDane, Zrodlo } from '../typy'
import { liczba, odmiana } from '../format'
import { kolorObszaru } from '../uklad'
import type { StanGrafu } from './dane'
import {
  etykietaWidoczna,
  idDokumentowZrodel,
  jasnoscSkupisk,
  kadrSasiadow,
  krawedzWidoczna,
  liczWidoczneKrawedzie,
  najwazniejsze,
  poziomPrzyblizenia,
  rozsunPodpisy,
  miejscePodpisu,
  przemnozAlfe,
  przygasKolor,
  sasiedzi,
  srodkiSkupisk,
  widoczne,
  zbudujGraf,
  znakRodzaju,
} from './graf'

// Krawędzie strukturalne z oddali bardzo delikatne; pozostałe (po włączeniu „Wszystkie powiązania”) jeszcze słabsze
const MARGINES_DOLU_PODPISU = 56 // px wolne u dołu płótna na legendę i podpowiedź
const SZEROKOSC_PELNYCH_KROPEK = 900 // px płótna, od których kropki mają pełny rozmiar
const SKALA_KROPEK_MIN = 0.45
const KOLOR_KRAWEDZI: Record<string, string> = {
  zawiera: przemnozAlfe('rgba(120,200,255,0.13)'),
  odwoluje_sie: przemnozAlfe('rgba(150,220,255,0.2)'),
  podobny: przemnozAlfe('rgba(120,200,255,0.1)'),
}
const KRAWEDZ_INNA = przemnozAlfe('rgba(120,200,255,0.06)')
const KRAWEDZ_WYBR = przemnozAlfe('rgba(180,240,255,0.7)')
const KRAWEDZ_NAJECH = przemnozAlfe('rgba(180,240,255,0.5)')
const KRAWEDZ_PRZYG = przemnozAlfe('rgba(120,200,255,0.03)')
const PRZYGASZONY = '#112430'
const UDZIAL_PRZY_NAJECHANIU = 0.4 // najechanie przygasza resztę lżej niż wybór
const MAKS_WYMUSZONYCH_SASIADOW = 8 // przy większej liczbie sąsiadów ich podpisy rozkłada siatka Sigmy (bez nakładania)
const CZOLOWE = 8 // tyle bytów (poza dokumentami) podpisanych już z oddali

const LEGENDA = [
  { nazwa: 'Grupy i dokumenty', styl: znakRodzaju('grupa') },
  { nazwa: 'Narzędzia', styl: znakRodzaju('narzedzie') },
  { nazwa: 'Pojęcia', styl: znakRodzaju('pojecie') },
  { nazwa: 'Nazwy własne', styl: znakRodzaju('nazwa') },
  { nazwa: 'Źródła odpowiedzi', styl: { ['--k' as string]: 'var(--szkarlat)' } },
]

// Etykieta po najechaniu i wybranego węzła: ciemna plakietka zamiast domyślnej białej
const rysujWyroznienie: NodeHoverDrawingFunction = (ctx, dane, ustawienia) => {
  const rozmiar = ustawienia.labelSize
  ctx.font = `${ustawienia.labelWeight} ${rozmiar}px ${ustawienia.labelFont}`
  const tekst = dane.label ?? ''
  const szer = ctx.measureText(tekst).width
  const x = dane.x + dane.size + 4
  const y = dane.y
  ctx.beginPath()
  ctx.arc(dane.x, dane.y, dane.size + 3, 0, Math.PI * 2)
  ctx.strokeStyle = dane.color
  ctx.lineWidth = 1.5
  ctx.stroke()
  if (!tekst) return
  ctx.fillStyle = 'rgba(3, 10, 18, 0.92)'
  ctx.fillRect(x, y - rozmiar / 2 - 5, szer + 14, rozmiar + 10)
  ctx.fillStyle = dane.color
  ctx.fillRect(x, y - rozmiar / 2 - 5, 2, rozmiar + 10)
  ctx.fillStyle = '#ffffff'
  ctx.textBaseline = 'middle'
  ctx.fillText(tekst, x + 8, y + 1)
}

// Kamera obejmuje podane węzły (współrzędne Sigmy: cały graf mieści się w 0..1, a ratio 1 pokazuje go w całości)
function kadruj(sigma: Sigma, ids: string[], minRatio: number) {
  const punkty = ids.map((id) => sigma.getNodeDisplayData(id)).filter((d): d is NonNullable<typeof d> => d !== undefined)
  if (punkty.length === 0) return
  const xs = punkty.map((d) => d.x)
  const ys = punkty.map((d) => d.y)
  const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)]
  const ratio = Math.min(1, Math.max(minRatio, 1.6 * Math.max(x1 - x0, y1 - y0)))
  void sigma.getCamera().animate({ x: (x0 + x1) / 2, y: (y0 + y1) / 2, ratio }, { duration: 450 })
}

type Kamera = { ratio: number; skupiska: { x: number; y: number }[] }

// Przybliżony rozmiar podpisu skupiska w pikselach (nazwa wielkimi literami z rozstrzeleniem + liczba dokumentów)
function rozmiarPodpisu(nazwa: string): { szer: number; wys: number } {
  const duzy = window.innerWidth > 1366
  return { szer: 20 + nazwa.length * (duzy ? 19 : 16) * 1.05 + 0, wys: duzy ? 40 : 36 }
}
const MARGINES_PODPISU = 8 // odstęp podpisu od najwyższego węzła skupiska

type Props = {
  dane: GrafDane | null
  stanGrafu: StanGrafu
  onPonow(): void
  rodzaje: ReadonlySet<string>
  wszystkiePowiazania: boolean
  wybrany: string | null
  onWybierz(id: string | null): void
  zrodla: Zrodlo[]
}

export default function Siec({ dane, stanGrafu, onPonow, rodzaje, wszystkiePowiazania, wybrany, onWybierz, zrodla }: Props) {
  const kontener = useRef<HTMLDivElement>(null)
  const sigmaRef = useRef<Sigma | null>(null)
  const wybierzRef = useRef(onWybierz)
  useEffect(() => {
    wybierzRef.current = onWybierz
  }, [onWybierz])
  const [najechany, setNajechany] = useState<string | null>(null)
  const [kamera, setKamera] = useState<Kamera>({ ratio: 1, skupiska: [] })

  const graf = useMemo(() => (dane && dane.byty.length > 0 ? zbudujGraf(dane) : null), [dane])
  const skupiska = useMemo(() => (graf && dane ? srodkiSkupisk(graf, dane) : []), [graf, dane])
  const czolowe = useMemo(() => (dane ? najwazniejsze(dane, CZOLOWE) : new Set<string>()), [dane])
  const widoczneId = useMemo(() => (dane ? widoczne(dane, rodzaje) : new Set<string>()), [dane, rodzaje])
  // idDokumentowZrodel może zwrócić ten sam dokument kilka razy (kilka fragmentów z jednego pliku)
  const zrodlaId = useMemo(() => (dane ? new Set(idDokumentowZrodel(zrodla, dane)) : new Set<string>()), [zrodla, dane])
  const sasiedziId = useMemo(
    () => new Set(dane && wybrany ? sasiedzi(dane, wybrany).map((s) => s.byt.id) : []),
    [dane, wybrany],
  )
  const sasiedziNajechanego = useMemo(
    () => new Set(graf && najechany && graf.hasNode(najechany) ? graf.neighbors(najechany) : []),
    [graf, najechany],
  )
  const aktywne = useMemo(() => new Set([wybrany, najechany].filter((x): x is string => x !== null)), [wybrany, najechany])
  const krawedzieWidoczne = useMemo(
    () => (graf ? liczWidoczneKrawedzie(graf, widoczneId, aktywne, wszystkiePowiazania) : 0),
    [graf, widoczneId, aktywne, wszystkiePowiazania],
  )

  // Reduktory Sigmy czytają bieżący stan z refa: zmiana filtra czy wyboru to tylko refresh(), bez nowej Sigmy
  const stan = useRef({ widoczneId, zrodlaId, sasiedziId, wybrany, najechany, sasiedziNajechanego, aktywne, wszystkiePowiazania })
  const ratioRef = useRef(1) // ratio kamery z ostatniego przeliczenia etykiet

  // Sigma powstaje raz na dane grafu; przy odmontowaniu kill() zwalnia kontekst WebGL i nasłuch zdarzeń
  useEffect(() => {
    const el = kontener.current
    if (!el || !dane || !graf) return
    const poId = new Map(dane.byty.map((b) => [b.id, b]))
    const szkarlat = getComputedStyle(document.documentElement).getPropertyValue('--szkarlat').trim() || '#ff2944'
    ratioRef.current = 1
    // Rozmiary kropek są w pikselach ekranu: na wąskim płótnie (telefon) zmniejszamy je, żeby skupiska się nie zlewały
    const skalaKropek = Math.max(SKALA_KROPEK_MIN, Math.min(1, el.clientWidth / SZEROKOSC_PELNYCH_KROPEK))

    const sigma = new Sigma(graf, el, {
      labelFont: 'Rajdhani, system-ui, sans-serif',
      labelSize: 13,
      labelWeight: '600',
      labelColor: { color: '#cbe9f5' },
      labelRenderedSizeThreshold: 1, // które etykiety mają szansę, decyduje nodeReducer, a nakładanie siatka
      labelDensity: 0.6,
      labelGridCellSize: 110,
      defaultDrawNodeHover: rysujWyroznienie,
      stagePadding: Math.round(60 * skalaKropek),
      zIndex: true,
      minCameraRatio: 0.08,
      maxCameraRatio: 3,
      nodeReducer: (id, atr) => {
        const s = stan.current
        if (!s.widoczneId.has(id)) return { ...atr, hidden: true }
        const byt = poId.get(id)
        const wynik: typeof atr = { ...atr, size: (atr.size as number) * skalaKropek }
        const jestZrodlem = s.zrodlaId.has(id)
        const jestAktywny = s.aktywne.has(id)
        const sasiadW = s.sasiedziId.has(id)
        const sasiadN = s.sasiedziNajechanego.has(id)
        const wKontekscie = jestAktywny || sasiadW || sasiadN
        const ileSasiadow = Math.max(s.sasiedziId.size, s.sasiedziNajechanego.size)
        const wymuszona = jestZrodlem || jestAktywny || ((sasiadW || sasiadN) && ileSasiadow <= MAKS_WYMUSZONYCH_SASIADOW)
        if (!byt || !etykietaWidoczna(byt, ratioRef.current, { wymuszona: wymuszona || sasiadW || sasiadN, czolowe })) {
          wynik.label = null
        } else if (wymuszona || czolowe.has(id)) wynik.forceLabel = true
        if (jestZrodlem) Object.assign(wynik, { color: szkarlat, forceLabel: true, zIndex: 2 })
        if (s.wybrany) {
          if (id === s.wybrany) Object.assign(wynik, { highlighted: true, forceLabel: true, zIndex: 3 })
          else if (wKontekscie) wynik.zIndex = Math.max(wynik.zIndex ?? 0, 1)
          else if (!jestZrodlem) Object.assign(wynik, { color: PRZYGASZONY, label: null, zIndex: 0 })
        } else if (s.najechany) {
          if (wKontekscie) wynik.zIndex = Math.max(wynik.zIndex ?? 0, jestAktywny ? 3 : 1)
          else if (!jestZrodlem) Object.assign(wynik, { color: przygasKolor(atr.color as string, UDZIAL_PRZY_NAJECHANIU), label: null, zIndex: 0 })
        }
        return wynik
      },
      edgeReducer: (krawedz, atr) => {
        const s = stan.current
        const [a, b] = graf.extremities(krawedz)
        if (!s.widoczneId.has(a) || !s.widoczneId.has(b)) return { ...atr, hidden: true }
        const rodzaj = atr.rodzaj as string
        const aktywna = s.aktywne.has(a) || s.aktywne.has(b)
        if (!krawedzWidoczna(rodzaj, { wszystkie: s.wszystkiePowiazania, aktywna })) return { ...atr, hidden: true }
        if (s.wybrany && (a === s.wybrany || b === s.wybrany)) return { ...atr, color: KRAWEDZ_WYBR, size: 1.4, zIndex: 2 }
        if (aktywna) return { ...atr, color: KRAWEDZ_NAJECH, size: 1.2, zIndex: 1 }
        if (s.wybrany || s.najechany) return { ...atr, color: KRAWEDZ_PRZYG }
        return { ...atr, color: KOLOR_KRAWEDZI[rodzaj] ?? KRAWEDZ_INNA }
      },
    })
    sigma.on('clickNode', ({ node }) => wybierzRef.current(node))
    sigma.on('clickStage', () => wybierzRef.current(null))
    sigma.on('enterNode', ({ node }) => {
      el.style.cursor = 'pointer'
      setNajechany(node)
    })
    sigma.on('leaveNode', () => {
      el.style.cursor = ''
      setNajechany(null)
    })
    // Po każdej klatce: pozycje podpisów skupisk w pikselach płótna i ratio kamery; etykiety węzłów
    // przeliczamy (refresh) tylko po przekroczeniu progu przybliżenia
    sigma.on('afterRender', () => {
      const ratio = sigma.getCamera().ratio
      if (poziomPrzyblizenia(ratio) !== poziomPrzyblizenia(ratioRef.current)) {
        ratioRef.current = ratio
        sigma.refresh({ schedule: true })
      }
      // Podpis stoi nad skupiskiem (albo pod nim, gdy nad nim są obce węzły): w poziomie na jego środku
      const g = sigma.getGraph()
      const naEkranie = new Map<string, { x: number; y: number }>()
      g.forEachNode((id, atr) => {
        if (stan.current.widoczneId.has(id)) naEkranie.set(id, sigma.graphToViewport({ x: atr.x as number, y: atr.y as number }))
      })
      const surowe = skupiska.map((sk) => {
        const swoi = new Set(sk.czlonkowie)
        const punkty = sk.czlonkowie.map((id) => naEkranie.get(id) ?? sigma.graphToViewport({ x: g.getNodeAttribute(id, 'x'), y: g.getNodeAttribute(id, 'y') }))
        const obce = [...naEkranie].filter(([id]) => !swoi.has(id)).map(([, p]) => p)
        const srodek = sigma.graphToViewport(sk)
        const rozmiar = rozmiarPodpisu(sk.nazwa)
        const y = miejscePodpisu({
          x: srodek.x, ...rozmiar, margines: MARGINES_PODPISU, obce,
          gora: Math.min(...punkty.map((p) => p.y)), dol: Math.max(...punkty.map((p) => p.y)),
          srodek: srodek.y, maksY: el.clientHeight - MARGINES_DOLU_PODPISU,
        })
        return { x: srodek.x, y: Math.max(y, 44), ...rozmiar }
      })
      const pozycje = rozsunPodpisy(surowe).map(({ x, y }) => ({ x, y }))
      setKamera((stara) => {
        const takieSame =
          Math.abs(stara.ratio - ratio) < 1e-4 &&
          stara.skupiska.length === pozycje.length &&
          stara.skupiska.every((p, i) => Math.abs(p.x - pozycje[i].x) < 0.5 && Math.abs(p.y - pozycje[i].y) < 0.5)
        return takieSame ? stara : { ratio, skupiska: pozycje }
      })
    })
    sigmaRef.current = sigma
    return () => {
      sigma.kill()
      sigmaRef.current = null
      setNajechany(null)
    }
  }, [dane, graf, skupiska, czolowe])

  // Efekt stoi po efekcie tworzącym Sigmę, więc przy nowych danych odświeża już nową instancję
  useEffect(() => {
    stan.current = { widoczneId, zrodlaId, sasiedziId, wybrany, najechany, sasiedziNajechanego, aktywne, wszystkiePowiazania }
    sigmaRef.current?.refresh()
  }, [widoczneId, zrodlaId, sasiedziId, wybrany, najechany, sasiedziNajechanego, aktywne, wszystkiePowiazania])

  // Po wyborze kamera obejmuje wybrany byt z bliskimi sąsiadami, więc ich etykiety nie uciekają za krawędź
  // płótna ani nie zlewają się przy pełnym oddaleniu (dalecy sąsiedzi: patrz kadrSasiadow)
  useEffect(() => {
    const sigma = sigmaRef.current
    if (!sigma || !wybrany || !sigma.getGraph().hasNode(wybrany)) return
    const srodek = sigma.getNodeDisplayData(wybrany)
    if (!srodek) return
    // Sąsiedzi ukryci filtrem nie mają być w kadrze (zostawiliby pustą przestrzeń)
    const punkty = [...sasiedziId]
      .filter((id) => widoczneId.has(id))
      .map((id) => ({ id, d: sigma.getNodeDisplayData(id) }))
      .flatMap(({ id, d }) => (d ? [{ id, x: d.x, y: d.y }] : []))
    kadruj(sigma, [wybrany, ...kadrSasiadow(srodek, punkty)], 0.3)
  }, [wybrany, sasiedziId, widoczneId])

  // Esc odznacza byt; w fazie przechwytywania, żeby zamknięcie podglądu (dialog) nie odznaczało przy okazji
  useEffect(() => {
    if (!wybrany) return
    const klawisz = (e: KeyboardEvent) => {
      if (e.key !== 'Escape' || document.querySelector('[role="dialog"]')) return
      // Esc w polu tekstowym należy do pola (np. czyszczenie wyszukiwania), nie do sieci
      const cel = e.target as HTMLElement | null
      if (cel && ['INPUT', 'TEXTAREA', 'SELECT'].includes(cel.tagName)) return
      wybierzRef.current(null)
    }
    addEventListener('keydown', klawisz, true)
    return () => removeEventListener('keydown', klawisz, true)
  }, [wybrany])

  const kameraSigmy = () => sigmaRef.current?.getCamera()
  const jasnosc = jasnoscSkupisk(kamera.ratio) * (wybrany ? 0.35 : 1)
  const pusty = dane !== null && dane.byty.length === 0
  return (
    <div
      className="siec"
      data-widoczne={widoczneId.size}
      data-podswietlone={zrodlaId.size}
      data-ratio={kamera.ratio.toFixed(3)}
      data-krawedzie-widoczne={krawedzieWidoczne}
    >
      {dane === null && stanGrafu === 'offline' && (
        <p className="siec-komunikat">Rdzeń offline: sieć pojawi się po połączeniu</p>
      )}
      {dane === null && stanGrafu === 'wczytuje' && <p className="siec-komunikat">Wczytuję sieć wiedzy…</p>}
      {dane === null && stanGrafu === 'blad' && (
        <div className="siec-komunikat">
          <p>Nie udało się wczytać sieci wiedzy</p>
          <button type="button" className="nasluch" onClick={onPonow}>Spróbuj ponownie</button>
        </div>
      )}
      {pusty && <p className="siec-komunikat">Sieć jest pusta: dodaj foldery w ustawieniach</p>}
      {dane !== null && !pusty && (
        <>
          <div ref={kontener} className="siec-plotno" />
          <div className="siec-skupiska">
            {skupiska.map((s, i) => {
              const poz = kamera.skupiska[i]
              if (!poz || !s.czlonkowie.some((id) => widoczneId.has(id))) return null
              const dokumenty = s.czlonkowie.length - 1
              return (
                <button
                  key={s.id}
                  type="button"
                  className="siec-skupisko"
                  title={`Przybliż skupisko ${s.nazwa}`}
                  tabIndex={jasnosc < 0.3 ? -1 : undefined}
                  aria-hidden={jasnosc < 0.3 ? true : undefined}
                  style={{
                    left: poz.x,
                    top: poz.y,
                    opacity: jasnosc,
                    pointerEvents: jasnosc < 0.3 ? 'none' : undefined,
                    ['--k' as string]: kolorObszaru(s.obszar),
                  }}
                  onClick={() => sigmaRef.current && kadruj(sigmaRef.current, s.czlonkowie, 0.2)}
                >
                  <b>{s.nazwa}</b>
                  <small>{liczba(dokumenty)} {odmiana(dokumenty, ['dokument', 'dokumenty', 'dokumentów'])}</small>
                </button>
              )
            })}
          </div>
          <div className="siec-podpis">
            <span>{liczba(widoczneId.size)} / {liczba(dane.byty.length)} {odmiana(dane.byty.length, ['byt', 'byty', 'bytów'])}</span>
            <span>{liczba(dane.relacje.length)} {odmiana(dane.relacje.length, ['relacja', 'relacje', 'relacji'])}</span>
            {zrodlaId.size > 0 && <span className="siec-zrodla">{liczba(zrodlaId.size)} {odmiana(zrodlaId.size, ['źródło', 'źródła', 'źródeł'])} odpowiedzi</span>}
          </div>
          <div className="siec-nawigacja">
            <button type="button" aria-label="Przybliż" title="Przybliż" onClick={() => void kameraSigmy()?.animatedZoom({ duration: 250 })}>+</button>
            <button type="button" aria-label="Oddal" title="Oddal" onClick={() => void kameraSigmy()?.animatedUnzoom({ duration: 250 })}>−</button>
            <button type="button" aria-label="Dopasuj widok" title="Pokaż całą sieć" className="dopasuj" onClick={() => void kameraSigmy()?.animatedReset({ duration: 400 })}>
              Dopasuj
            </button>
          </div>
          <ul className="siec-legenda" aria-label="Legenda kolorów">
            {LEGENDA.map((l) => (
              <li key={l.nazwa}>
                <i style={l.styl} />
                {l.nazwa}
              </li>
            ))}
          </ul>
          <div className="siec-pomoc">Przeciągnij, by przesunąć · kółko lub +/− przybliża · kliknij byt, by zobaczyć powiązania · Esc odznacza</div>
        </>
      )}
    </div>
  )
}
