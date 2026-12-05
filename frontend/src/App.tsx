import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import Scena from './Scena'
import { WEZLY, type Stan } from './stan'

const liczba1 = new Intl.NumberFormat('pl-PL', { minimumFractionDigits: 1, maximumFractionDigits: 1 })
const liczba0 = new Intl.NumberFormat('pl-PL')
const godzina = () => new Date().toLocaleTimeString('pl-PL')
const hex = () => Math.floor(Math.random() * 0xffff).toString(16).toUpperCase().padStart(4, '0')

type Wpis = { czas: string; tekst: string; typ?: 'akcent' | 'ok' }

/* ---------- drobne elementy HUD ---------- */
function Panel({ kod, tytul, status, children, className = '' }: {
  kod: string; tytul: string; status?: string; children: React.ReactNode; className?: string
}) {
  return (
    <section className={`panel ${className}`}>
      <header>
        <span className="kod">{kod}</span>
        <h3>{tytul}</h3>
        {status && <span className="pstatus">{status}</span>}
      </header>
      <div className="panel-tresc">{children}</div>
      <i className="rog r1" /><i className="rog r2" />
    </section>
  )
}

function Luk({ wartosc, etykieta, tekst, kolor = 'var(--cyjan)' }: { wartosc: number; etykieta: string; tekst: string; kolor?: string }) {
  const r = 26, obw = 2 * Math.PI * r * 0.75
  return (
    <div className="luk">
      <svg viewBox="0 0 64 64">
        <circle cx="32" cy="32" r={r} className="luk-tlo" strokeDasharray={`${obw} 999`} />
        <circle cx="32" cy="32" r={r} className="luk-wart" stroke={kolor} strokeDasharray={`${obw * Math.min(wartosc, 1)} 999`} />
        <circle cx="32" cy="32" r="19" className="luk-wew" />
      </svg>
      <b>{tekst}</b>
      <small>{etykieta}</small>
    </div>
  )
}

function Oscyloskop({ stan }: { stan: Stan }) {
  const ref = useRef<HTMLCanvasElement>(null)
  const stanRef = useRef(stan)
  stanRef.current = stan
  useEffect(() => {
    const c = ref.current!, ctx = c.getContext('2d')!
    let raf = 0
    const rysuj = (t: number) => {
      const w = (c.width = c.clientWidth * devicePixelRatio), h = (c.height = c.clientHeight * devicePixelRatio)
      ctx.clearRect(0, 0, w, h)
      ctx.strokeStyle = 'rgba(79,214,255,.12)'
      ctx.lineWidth = 1
      for (let x = 0; x < w; x += w / 12) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, h); ctx.stroke() }
      ctx.beginPath(); ctx.moveTo(0, h / 2); ctx.lineTo(w, h / 2); ctx.stroke()
      const s = stanRef.current
      const amp = s === 'mowie' ? 0.38 : s === 'mysle' ? 0.22 : 0.08
      const kol = s === 'mysle' ? '255,41,68' : '120,225,255'
      for (const [przes, alfa] of [[0, 1], [0.6, 0.35]] as const) {
        ctx.beginPath()
        for (let x = 0; x <= w; x += 2) {
          const k = x / w
          const y = h / 2 + Math.sin(k * 22 + t / 180 + przes) * h * amp * Math.sin(k * Math.PI) *
            (0.6 + 0.4 * Math.sin(k * 61 + t / 90)) + (Math.random() - 0.5) * h * 0.03
          if (x === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y)
        }
        ctx.strokeStyle = `rgba(${kol},${alfa})`
        ctx.lineWidth = 1.4 * devicePixelRatio
        ctx.shadowColor = `rgba(${kol},.9)`; ctx.shadowBlur = 8
        ctx.stroke()
      }
      raf = requestAnimationFrame(rysuj)
    }
    raf = requestAnimationFrame(rysuj)
    return () => cancelAnimationFrame(raf)
  }, [])
  return <canvas ref={ref} className="oscyloskop" />
}

function Widmo({ stan }: { stan: Stan }) {
  const [poziomy, setPoziomy] = useState<number[]>(Array(32).fill(0))
  useEffect(() => {
    const id = setInterval(() => {
      setPoziomy((p) => p.map((_, i) => {
        const srodek = 1 - Math.abs(i - 15.5) / 16
        const baza = stan === 'mowie' ? 0.35 + Math.random() * 0.65 : stan === 'mysle' ? 0.15 + Math.random() * 0.3 : Math.random() * 0.12
        return Math.min(1, baza * (0.4 + srodek * 0.8))
      }))
    }, 90)
    return () => clearInterval(id)
  }, [stan])
  return (
    <div className="widmo">
      {poziomy.map((p, i) => <i key={i} style={{ transform: `scaleY(${0.08 + p})` }} className={p > 0.7 ? 'szczyt' : ''} />)}
    </div>
  )
}

function useFps() {
  const [fps, setFps] = useState(60)
  useEffect(() => {
    let n = 0, t0 = performance.now(), raf = 0
    const petla = (t: number) => {
      n++
      if (t - t0 > 1000) { setFps(Math.round((n * 1000) / (t - t0))); n = 0; t0 = t }
      raf = requestAnimationFrame(petla)
    }
    raf = requestAnimationFrame(petla)
    return () => cancelAnimationFrame(raf)
  }, [])
  return fps
}

/* ---------- aplikacja ---------- */
export default function App() {
  const [stan, setStan] = useState<Stan>('czuwanie')
  const [aktywny, setAktywny] = useState('paczkomaty')
  const [zegar, setZegar] = useState(godzina())
  const [dziennik, setDziennik] = useState<Wpis[]>([])
  const [pytanie, setPytanie] = useState('')
  const [odpowiedz, setOdpowiedz] = useState('Dobry wieczór, sir. Wszystkie systemy pracują w normie. Twój świat jest zsynchronizowany.')
  const [pokazane, setPokazane] = useState(0)
  const [pole, setPole] = useState('')
  const [opoznienie, setOpoznienie] = useState<number | null>(null)
  const [wymiany, setWymiany] = useState(0)
  const fps = useFps()

  const loguj = useCallback((tekst: string, typ?: Wpis['typ']) =>
    setDziennik((d) => [{ czas: godzina(), tekst, typ }, ...d].slice(0, 9)), [])

  useEffect(() => {
    const id = setInterval(() => setZegar(godzina()), 1000)
    loguj('Rdzeń zainicjalizowany', 'ok')
    loguj(`Wczytano świat: ${WEZLY.length} obszarów, 1 284 węzły`)
    loguj('Synteza mowy: pl-PL')
    return () => clearInterval(id)
  }, [loguj])

  // W spoczynku rdzeń "rozgląda się" po świecie
  useEffect(() => {
    if (stan !== 'czuwanie') return
    const id = setInterval(() => {
      setAktywny((a) => {
        const i = WEZLY.findIndex((w) => w.id === a)
        const n = WEZLY[(i + 1) % WEZLY.length]
        loguj(`Skan obszaru: ${n.nazwa} · 0x${hex()}`)
        return n.id
      })
    }, 4200)
    return () => clearInterval(id)
  }, [stan, loguj])

  // efekt maszyny do pisania
  useEffect(() => {
    setPokazane(0)
    const id = setInterval(() => setPokazane((p) => (p >= odpowiedz.length ? p : p + 2)), 18)
    return () => clearInterval(id)
  }, [odpowiedz])

  const powiedz = (tekst: string) => new Promise<void>((gotowe) => {
    if (!('speechSynthesis' in window)) return gotowe()
    speechSynthesis.cancel()
    const u = new SpeechSynthesisUtterance(tekst)
    u.lang = 'pl-PL'; u.rate = 1.02; u.pitch = 0.8
    const pl = speechSynthesis.getVoices().filter((g) => g.lang.startsWith('pl'))
    u.voice = pl.find((g) => /krzysztof|jacek|marek/i.test(g.name)) ?? pl[0] ?? null
    u.onend = u.onerror = () => gotowe()
    speechSynthesis.speak(u)
    setTimeout(gotowe, 30000)
  })

  const zapytaj = async (e: FormEvent) => {
    e.preventDefault()
    const tekst = pole.trim()
    if (!tekst || stan !== 'czuwanie') return
    setPole('')
    setPytanie(tekst)
    setOdpowiedz('…')
    setStan('mysle')
    const cel = WEZLY.find((w) => tekst.toLowerCase().includes(w.nazwa.toLowerCase().split(' ')[0])) ?? WEZLY.find((w) => w.id === 'internet')!
    setAktywny(cel.id)
    loguj(`Zapytanie → ${cel.nazwa}`, 'akcent')
    const t0 = performance.now()
    let wynik: string
    try {
      const r = await fetch('/api/rozmowa', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ tekst }) })
      const d = await r.json()
      if (!r.ok) throw new Error(d.detail)
      wynik = d.odpowiedz
      const s = (performance.now() - t0) / 1000
      setOpoznienie(s)
      setWymiany((w) => w + 1)
      loguj(`Odpowiedź w ${liczba1.format(s)} s`, 'ok')
    } catch {
      wynik = 'Rdzeń językowy jest offline, sir. Uruchom serwer na porcie 8765.'
      loguj('Brak połączenia z mózgiem', 'akcent')
    }
    setOdpowiedz(wynik)
    setStan('mowie')
    await powiedz(wynik)
    setStan('czuwanie')
  }

  const wezel = WEZLY.find((w) => w.id === aktywny)!
  const etykietaStanu = { czuwanie: 'Czuwanie', mysle: 'Analiza', mowie: 'Transmisja' }[stan]

  return (
    <div className={`app stan-${stan}`}>
      <div className="scena"><Scena stan={stan} aktywny={aktywny} /></div>
      <div className="siatka-hud" />
      <i className="naroznik n-lg" /><i className="naroznik n-pg" /><i className="naroznik n-ld" /><i className="naroznik n-pd" />

      {/* górny pasek */}
      <header className="pasek">
        <div className="logo">
          <svg viewBox="0 0 40 40"><circle cx="20" cy="20" r="17" /><circle cx="20" cy="20" r="11" className="l2" /><path d="M12 15h16l-8 14z" /></svg>
          <div>
            <h1>A.R.G.U.S</h1>
            <p>Ultra core · v0.1 · <span className="mig">●</span> online</p>
          </div>
        </div>
        <nav>
          {['Rdzeń', 'Sieć', 'Live', 'Miasto', 'Dane'].map((n, i) => (
            <button key={n} className={i === 0 ? 'akt' : ''}><span>0{i + 1}</span>{n}</button>
          ))}
        </nav>
        <div className="pasek-prawo">
          <div className="chip"><span className="kropka ok" />Mózg · Claude</div>
          <div className="chip"><span className="kropka ok" />Pamięć · lokalna</div>
          <div className="zegar">{zegar}<small>{new Date().toLocaleDateString('pl-PL', { weekday: 'short', day: 'numeric', month: 'short' })}</small></div>
        </div>
      </header>

      {/* lewa kolumna */}
      <aside className="kolumna lewa">
        <Panel kod="A·01" tytul="Moduły systemu" status="6/8">
          <ul className="moduly">
            {[['Rdzeń językowy', 1, 'ok'], ['Rozpoznawanie mowy', 0.92, 'ok'], ['Synteza mowy', 0.88, 'ok'], ['Pamięć wektorowa', 0.74, 'ok'],
              ['Graf wiedzy', 0.81, 'ok'], ['Internet', 0.66, 'ok'], ['Agent zadań', 0.0, 'off'], ['Miasto 3D', 0.0, 'off']].map(([n, v, s]) => (
              <li key={n as string} className={s as string}>
                <span>{n}</span>
                <i><b style={{ width: `${(v as number) * 100}%` }} /></i>
                <em>{s === 'ok' ? `${Math.round((v as number) * 100)}%` : 'etap 3'}</em>
              </li>
            ))}
          </ul>
        </Panel>
        <Panel kod="A·02" tytul="Sygnał głosowy" status={etykietaStanu}>
          <Oscyloskop stan={stan} />
          <div className="podpis-osc"><span>16 kHz</span><span>pl-PL</span><span>VAD {stan === 'czuwanie' ? 'cisza' : 'aktywny'}</span></div>
        </Panel>
        <Panel kod="A·03" tytul="Dziennik zdarzeń" className="dziennik">
          <ol>
            {dziennik.map((w, i) => (
              <li key={`${w.czas}-${i}`} className={w.typ}><time>{w.czas}</time>{w.tekst}</li>
            ))}
          </ol>
        </Panel>
      </aside>

      {/* prawa kolumna */}
      <aside className="kolumna prawa">
        <Panel kod="B·01" tytul="Diagnostyka" status="nominalnie">
          <div className="luki">
            <Luk wartosc={fps / 120} tekst={String(fps)} etykieta="kl./s" />
            <Luk wartosc={opoznienie ? Math.min(opoznienie / 10, 1) : 0} tekst={opoznienie ? liczba1.format(opoznienie) : '–'} etykieta="odp. s" kolor="var(--szkarlat)" />
            <Luk wartosc={Math.min(wymiany / 20, 1)} tekst={String(wymiany)} etykieta="wymiany" />
          </div>
        </Panel>
        <Panel kod="B·02" tytul="Fokus rdzenia" status={stan === 'mysle' ? 'analiza' : 'skan'} className="fokus">
          <div className="fokus-glowa" style={{ ['--k' as string]: stan === 'mysle' ? 'var(--szkarlat)' : wezel.kolor }}>
            <span className="romb" />
            <div><b>{wezel.nazwa}</b><small>{wezel.opis}</small></div>
            <code>0x{wezel.id.length.toString(16).toUpperCase()}A{wezel.kat.toFixed(2).replace('.', '')}</code>
          </div>
          <dl>
            <dt>Węzły</dt><dd>{liczba0.format(Math.round(wezel.promien * 61))}</dd>
            <dt>Połączenia</dt><dd>{liczba0.format(Math.round(wezel.promien * 287))}</dd>
            <dt>Ostatnia zmiana</dt><dd>{['2 h temu', 'wczoraj', '3 dni temu'][wezel.nazwa.length % 3]}</dd>
            <dt>Źródła</dt><dd>repo · notatki · pdf</dd>
          </dl>
        </Panel>
        <Panel kod="B·03" tytul="Aktywność · 24 h">
          <div className="slupki">
            {Array.from({ length: 24 }, (_, i) => {
              const v = 0.15 + Math.abs(Math.sin(i * 0.7 + 1)) * 0.6 * (i > 7 && i < 23 ? 1 : 0.25)
              return <i key={i} style={{ height: `${v * 100}%` }} className={i === new Date().getHours() ? 'teraz' : ''} />
            })}
          </div>
          <div className="podpis-osc"><span>00</span><span>06</span><span>12</span><span>18</span><span>24</span></div>
        </Panel>
      </aside>

      {/* środek: podpis rdzenia */}
      <div className="podpis-rdzenia">
        <span className="linia" />
        <div><b>{etykietaStanu}</b><small>rdzeń · {wezel.nazwa.toLowerCase()}</small></div>
        <span className="linia" />
      </div>

      {/* dół: rozmowa */}
      <section className="rozmowa">
        {pytanie && <p className="ty"><span>Ty ›</span> {pytanie}</p>}
        <p className="odp">{odpowiedz.slice(0, pokazane)}<span className="kursor">▍</span></p>
        <form onSubmit={zapytaj} className="wejscie">
          <button type="button" className="mik" aria-label="Mów">
            <svg viewBox="0 0 24 24"><rect x="9" y="3" width="6" height="11" rx="3" /><path d="M5 11a7 7 0 0 0 14 0M12 18v3" /></svg>
          </button>
          <input value={pole} onChange={(e) => setPole(e.target.value)} placeholder="Wydaj polecenie albo powiedz „Argus”…" />
          <span className="skrot">⏎</span>
          <button type="submit" className="wyslij">Wykonaj</button>
        </form>
        <Widmo stan={stan} />
      </section>
    </div>
  )
}
