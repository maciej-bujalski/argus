// Dane grafu wiedzy z /api/graf (wspólne dla płótna Sieci, paneli i modułu „Graf wiedzy”)
import { useEffect, useState } from 'react'
import type { GrafDane } from '../typy'

// Graf pobieramy raz, dopiero gdy rdzeń jest online (offline zapytanie kończyłoby się błędem w konsoli)
export function useGrafDane(polaczony: boolean): GrafDane | null {
  const [dane, setDane] = useState<GrafDane | null>(null)
  useEffect(() => {
    if (!polaczony || dane) return
    let zywy = true
    fetch('/api/graf')
      .then((odp) => (odp.ok ? (odp.json() as Promise<GrafDane>) : null))
      .then((d) => {
        if (zywy && d) setDane(d)
      })
      .catch(() => {}) // spróbujemy ponownie po następnym połączeniu
    return () => {
      zywy = false
    }
  }, [polaczony, dane])
  return dane
}
