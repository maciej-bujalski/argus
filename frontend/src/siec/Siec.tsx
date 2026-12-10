// Widok Sieć: graf wiedzy narysowany przez Sigmę (WebGL) na środku HUD.
import { useEffect, useMemo, useRef } from 'react'
import Sigma from 'sigma'
import type { NodeHoverDrawingFunction } from 'sigma/rendering'
import type { GrafDane, Zrodlo } from '../typy'
import { liczba, odmiana } from '../format'
import type { StanGrafu } from './dane'
import { idDokumentowZrodel, przemnozAlfe, sasiedzi, widoczne, zbudujGraf } from './graf'

const KOLOR_KRAWEDZI = 'rgba(120,200,255,0.18)'
const KRAWEDZ_WYBRANEGO = 'rgba(180,240,255,0.7)'
const KRAWEDZ_PRZYGASZONA = 'rgba(120,200,255,0.04)'
const PRZYGASZONY = '#112430'
const PROG_WAGI_ETYKIETY = 3

const KRAWEDZ = przemnozAlfe(KOLOR_KRAWEDZI)
const KRAWEDZ_WYBR = przemnozAlfe(KRAWEDZ_WYBRANEGO)
const KRAWEDZ_PRZYG = przemnozAlfe(KRAWEDZ_PRZYGASZONA)

// Etykieta po najechaniu i wybranego węzła: ciemna plakietka zamiast domyślnej białej
const rysujWyroznienie: NodeHoverDrawingFunction = (ctx, dane, ustawienia) => {
  const rozmiar = ustawienia.labelSize
  ctx.font = `${ustawienia.labelWeight} ${rozmiar}px ${ustawienia.labelFont}`
  const tekst = dane.label ?? ''
  const szer = ctx.measureText(tekst).width
  const x = dane.x + dane.size + 4
  const y = dane.y
  ctx.fillStyle = 'rgba(3, 10, 18, 0.92)'
  ctx.fillRect(x, y - rozmiar / 2 - 5, szer + 14, rozmiar + 10)
  ctx.fillStyle = dane.color
  ctx.fillRect(x, y - rozmiar / 2 - 5, 2, rozmiar + 10)
  ctx.beginPath()
  ctx.arc(dane.x, dane.y, dane.size + 3, 0, Math.PI * 2)
  ctx.strokeStyle = dane.color
  ctx.lineWidth = 1.5
  ctx.stroke()
  ctx.fillStyle = '#ffffff'
  ctx.textBaseline = 'middle'
  ctx.fillText(tekst, x + 8, y + 1)
}

type Props = {
  dane: GrafDane | null
  stanGrafu: StanGrafu
  onPonow(): void
  rodzaje: ReadonlySet<string>
  wybrany: string | null
  onWybierz(id: string | null): void
  zrodla: Zrodlo[]
}

export default function Siec({ dane, stanGrafu, onPonow, rodzaje, wybrany, onWybierz, zrodla }: Props) {
  const kontener = useRef<HTMLDivElement>(null)
  const sigmaRef = useRef<Sigma | null>(null)
  const wybierzRef = useRef(onWybierz)
  useEffect(() => {
    wybierzRef.current = onWybierz
  }, [onWybierz])

  const widoczneId = useMemo(() => (dane ? widoczne(dane, rodzaje) : new Set<string>()), [dane, rodzaje])
  // idDokumentowZrodel może zwrócić ten sam dokument kilka razy (kilka fragmentów z jednego pliku)
  const zrodlaId = useMemo(() => (dane ? new Set(idDokumentowZrodel(zrodla, dane)) : new Set<string>()), [zrodla, dane])
  const sasiedziId = useMemo(
    () => new Set(dane && wybrany ? sasiedzi(dane, wybrany).map((s) => s.byt.id) : []),
    [dane, wybrany],
  )

  // Reduktory Sigmy czytają bieżący stan z refa: zmiana filtra czy wyboru to tylko refresh(), bez nowej Sigmy
  const stan = useRef({ widoczneId, zrodlaId, sasiedziId, wybrany })

  // Sigma powstaje raz na dane grafu; przy odmontowaniu kill() zwalnia kontekst WebGL i nasłuch zdarzeń
  useEffect(() => {
    const el = kontener.current
    if (!el || !dane || dane.byty.length === 0) return
    const graf = zbudujGraf(dane)
    const poId = new Map(dane.byty.map((b) => [b.id, b]))
    const szkarlat = getComputedStyle(document.documentElement).getPropertyValue('--szkarlat').trim() || '#ff2944'

    const sigma = new Sigma(graf, el, {
      labelFont: 'Rajdhani, system-ui, sans-serif',
      labelSize: 13,
      labelWeight: '600',
      labelColor: { color: '#cbe9f5' },
      labelRenderedSizeThreshold: 6,
      labelDensity: 0.5,
      labelGridCellSize: 120,
      defaultEdgeColor: KRAWEDZ,
      defaultDrawNodeHover: rysujWyroznienie,
      stagePadding: 60,
      zIndex: true,
      minCameraRatio: 0.08,
      maxCameraRatio: 3,
      nodeReducer: (id, atr) => {
        const s = stan.current
        if (!s.widoczneId.has(id)) return { ...atr, hidden: true }
        const byt = poId.get(id)
        const wynik = { ...atr }
        const jestZrodlem = s.zrodlaId.has(id)
        const jestWybrany = s.wybrany === id
        const jestSasiadem = s.sasiedziId.has(id)
        const wazny = byt?.rodzaj === 'grupa' || (byt?.waga ?? 0) >= PROG_WAGI_ETYKIETY
        if (!wazny && !jestWybrany && !jestZrodlem && !jestSasiadem) wynik.label = null
        if (jestZrodlem) Object.assign(wynik, { color: szkarlat, forceLabel: true, zIndex: 2 })
        if (s.wybrany) {
          if (jestWybrany) Object.assign(wynik, { highlighted: true, forceLabel: true, zIndex: 3 })
          else if (jestSasiadem) wynik.zIndex = Math.max(wynik.zIndex ?? 0, 1)
          else if (!jestZrodlem) Object.assign(wynik, { color: PRZYGASZONY, label: null, zIndex: 0 })
        }
        return wynik
      },
      edgeReducer: (krawedz, atr) => {
        const s = stan.current
        const [a, b] = graf.extremities(krawedz)
        if (!s.widoczneId.has(a) || !s.widoczneId.has(b)) return { ...atr, hidden: true }
        if (!s.wybrany) return atr
        if (a === s.wybrany || b === s.wybrany) return { ...atr, color: KRAWEDZ_WYBR, size: 1.4, zIndex: 1 }
        return { ...atr, color: KRAWEDZ_PRZYG }
      },
    })
    sigma.on('clickNode', ({ node }) => wybierzRef.current(node))
    sigma.on('clickStage', () => wybierzRef.current(null))
    sigma.on('enterNode', () => (el.style.cursor = 'pointer'))
    sigma.on('leaveNode', () => (el.style.cursor = ''))
    sigmaRef.current = sigma
    return () => {
      sigma.kill()
      sigmaRef.current = null
    }
  }, [dane])

  // Efekt stoi po efekcie tworzącym Sigmę, więc przy nowych danych odświeża już nową instancję
  useEffect(() => {
    stan.current = { widoczneId, zrodlaId, sasiedziId, wybrany }
    sigmaRef.current?.refresh()
  }, [widoczneId, zrodlaId, sasiedziId, wybrany])

  // Po wyborze kamera obejmuje wybrany byt z sąsiadami (współrzędne Sigmy: cały graf mieści się w 0..1,
  // a ratio 1 pokazuje go w całości), więc etykiety sąsiadów nie uciekają za krawędź płótna
  useEffect(() => {
    const sigma = sigmaRef.current
    if (!sigma || !wybrany || !sigma.getGraph().hasNode(wybrany)) return
    // Sąsiedzi ukryci filtrem nie mają być w kadrze (zostawiliby pustą przestrzeń)
    const punkty = [wybrany, ...[...sasiedziId].filter((id) => widoczneId.has(id))]
      .map((id) => sigma.getNodeDisplayData(id))
      .filter((d): d is NonNullable<typeof d> => d !== undefined)
    if (punkty.length === 0) return
    const xs = punkty.map((d) => d.x)
    const ys = punkty.map((d) => d.y)
    const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)]
    const ratio = Math.min(1, Math.max(0.3, 1.6 * Math.max(x1 - x0, y1 - y0)))
    void sigma.getCamera().animate({ x: (x0 + x1) / 2, y: (y0 + y1) / 2, ratio }, { duration: 450 })
  }, [wybrany, sasiedziId, widoczneId])

  const pusty = dane !== null && dane.byty.length === 0
  return (
    <div className="siec" data-widoczne={widoczneId.size} data-podswietlone={zrodlaId.size}>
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
          <div className="siec-podpis">
            <span>{liczba(widoczneId.size)} / {liczba(dane.byty.length)} {odmiana(dane.byty.length, ['byt', 'byty', 'bytów'])}</span>
            <span>{liczba(dane.relacje.length)} {odmiana(dane.relacje.length, ['relacja', 'relacje', 'relacji'])}</span>
            {zrodlaId.size > 0 && <span className="siec-zrodla">{liczba(zrodlaId.size)} {odmiana(zrodlaId.size, ['źródło', 'źródła', 'źródeł'])} odpowiedzi</span>}
          </div>
          <div className="siec-pomoc">klik: wybór · kółko: zbliżenie · przeciągnij: przesuń</div>
        </>
      )}
    </div>
  )
}
