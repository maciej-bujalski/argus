import type { StanAplikacji } from '../polaczenie'

type Props = {
  mozg: StanAplikacji['mozg']
  wolny: boolean // zmiana nie w trakcie myślenia (w czasie czytania na głos można)
  onZmien: (nazwa: string) => void
}

// Przełącznik mózgu nad polem polecenia: który model odpowiada i co to znaczy (np. limit, prywatność)
export function Mozgi({ mozg, wolny, onZmien }: Props) {
  if (!mozg || mozg.opcje.length === 0) return null
  const aktualny = mozg.opcje.find((o) => o.nazwa === mozg.aktualny)
  return (
    <div className="mozgi" role="group" aria-label="Mózg ARGUS-a">
      <span className="mozgi-etykieta">Mózg</span>
      {mozg.opcje.map((o) => {
        const wybrany = o.nazwa === mozg.aktualny
        return (
          <button
            key={o.nazwa}
            type="button"
            className={wybrany ? 'akt' : ''}
            aria-pressed={wybrany}
            disabled={!o.dostepny || !wolny}
            title={o.dostepny ? o.opis : (o.powod ?? 'niedostępny')}
            onClick={() => { if (!wybrany && o.dostepny && wolny) onZmien(o.nazwa) }}
          >
            {o.etykieta}
          </button>
        )
      })}
      {aktualny && <small className="mozgi-opis">{aktualny.opis}</small>}
    </div>
  )
}
