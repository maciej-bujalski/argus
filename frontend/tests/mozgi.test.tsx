// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Mozgi } from '../src/hud/Mozgi'
import { reduktor, stanPoczatkowy } from '../src/polaczenie'
import type { OpcjaMozgu } from '../src/typy'

const OPCJE: OpcjaMozgu[] = [
  { nazwa: 'lokalny', etykieta: 'Lokalny', opis: 'cytuje Twoje dokumenty', dostepny: true, powod: null },
  { nazwa: 'ollama', etykieta: 'Bielik', opis: 'model na tym komputerze', dostepny: true, powod: null },
  { nazwa: 'claude', etykieta: 'Claude', opis: 'zużywa limit', dostepny: false, powod: 'Brak programu claude' },
]

afterEach(cleanup)

describe('Mozgi', () => {
  it('zaznacza aktualny mózg i pokazuje, czym jest', () => {
    render(<Mozgi mozg={{ aktualny: 'ollama', opcje: OPCJE }} wolny onZmien={() => {}} />)
    expect(screen.getByRole('button', { name: 'Bielik' }).getAttribute('aria-pressed')).toBe('true')
    expect(screen.getByRole('button', { name: 'Lokalny' }).getAttribute('aria-pressed')).toBe('false')
    expect(screen.getByText('model na tym komputerze')).toBeTruthy()
  })

  it('klik w inny dostępny mózg prosi o zmianę', () => {
    const onZmien = vi.fn()
    render(<Mozgi mozg={{ aktualny: 'lokalny', opcje: OPCJE }} wolny onZmien={onZmien} />)
    fireEvent.click(screen.getByRole('button', { name: 'Bielik' }))
    expect(onZmien).toHaveBeenCalledWith('ollama')
  })

  it('niedostępny mózg jest wyłączony i mówi dlaczego', () => {
    render(<Mozgi mozg={{ aktualny: 'lokalny', opcje: OPCJE }} wolny onZmien={() => {}} />)
    const claude = screen.getByRole('button', { name: 'Claude' }) as HTMLButtonElement
    expect(claude.disabled).toBe(true)
    expect(claude.title).toBe('Brak programu claude')
  })

  it('w trakcie odpowiedzi nie da się zmienić mózgu', () => {
    const onZmien = vi.fn()
    render(<Mozgi mozg={{ aktualny: 'lokalny', opcje: OPCJE }} wolny={false} onZmien={onZmien} />)
    fireEvent.click(screen.getByRole('button', { name: 'Bielik' }))
    expect(onZmien).not.toHaveBeenCalled()
  })

  it('bez informacji o mózgach nic nie rysuje', () => {
    const { container } = render(<Mozgi mozg={null} wolny onZmien={() => {}} />)
    expect(container.innerHTML).toBe('')
  })
})

describe('reduktor: mozg', () => {
  it('zapisuje aktualny mózg i opcje, a po rozłączeniu je czyści', () => {
    let s = reduktor(stanPoczatkowy, { typ: 'mozg', aktualny: 'ollama', opcje: OPCJE })
    expect(s.mozg).toEqual({ aktualny: 'ollama', opcje: OPCJE })
    s = reduktor(s, { typ: 'rozlaczono' })
    expect(s.mozg).toBeNull()
  })

  it('uszkodzone opcje nie psują stanu', () => {
    const s = reduktor(stanPoczatkowy, { typ: 'mozg', aktualny: 'x', opcje: 'zle' as unknown as OpcjaMozgu[] })
    expect(s.mozg).toEqual({ aktualny: 'x', opcje: [] })
  })
})
