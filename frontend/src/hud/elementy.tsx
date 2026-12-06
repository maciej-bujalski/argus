import { useEffect, useRef, useState } from 'react'
import type { Stan } from '../typy'

/* ---------- drobne elementy HUD ---------- */
export function Panel({ kod, tytul, status, children, className = '' }: {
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

export function Luk({ wartosc, etykieta, tekst, kolor = 'var(--cyjan)' }: { wartosc: number; etykieta: string; tekst: string; kolor?: string }) {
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

export function Oscyloskop({ stan }: { stan: Stan }) {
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

export function Widmo({ stan }: { stan: Stan }) {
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

export function useFps() {
  const [fps, setFps] = useState(0) // 0 = jeszcze nie zmierzono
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
