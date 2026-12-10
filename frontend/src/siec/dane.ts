// Dane grafu wiedzy z /api/graf (wspólne dla płótna Sieci, paneli i modułu „Graf wiedzy”)
import { useCallback, useEffect, useState } from 'react'
import type { GrafDane } from '../typy'

export type StanGrafu = 'offline' | 'wczytuje' | 'blad' | 'ok'

export type DaneGrafu = { stan: StanGrafu; dane: GrafDane | null; ponow(): void }

// Graf pobieramy raz, dopiero gdy rdzeń jest online (offline zapytanie kończyłoby się błędem w konsoli).
// Błąd pobrania zostaje widoczny (stan „blad”) do ręcznego ponowienia albo do następnego połączenia.
export function useGrafDane(polaczony: boolean): DaneGrafu {
  const [dane, setDane] = useState<GrafDane | null>(null)
  const [blad, setBlad] = useState(false)
  const [proba, setProba] = useState(0)
  useEffect(() => {
    if (!polaczony || dane) return
    let zywy = true
    setBlad(false)
    fetch('/api/graf')
      .then((odp) => {
        if (!odp.ok) throw new Error(`HTTP ${odp.status}`)
        return odp.json() as Promise<GrafDane>
      })
      .then((d) => {
        if (zywy) setDane(d)
      })
      .catch(() => {
        if (zywy) setBlad(true)
      })
    return () => {
      zywy = false
    }
  }, [polaczony, dane, proba])
  const ponow = useCallback(() => setProba((n) => n + 1), [])
  const stan: StanGrafu = dane ? 'ok' : !polaczony ? 'offline' : blad ? 'blad' : 'wczytuje'
  return { stan, dane, ponow }
}
