// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from 'vitest'
import { powiedz, wyodrebnijPolecenie } from '../src/glos'

describe('wyodrebnijPolecenie', () => {
  it('zwraca polecenie po słowie budzącym', () => {
    expect(wyodrebnijPolecenie('Argus, jaka pogoda')).toBe('jaka pogoda')
  })
  it('obsługuje formę "argusie"', () => {
    expect(wyodrebnijPolecenie('argusie pokaż projekty')).toBe('pokaż projekty')
  })
  it('samo słowo budzące daje pusty tekst', () => {
    expect(wyodrebnijPolecenie('Argus')).toBe('')
  })
  it('brak słowa budzącego daje null', () => {
    expect(wyodrebnijPolecenie('dzień dobry')).toBeNull()
  })
})

describe('powiedz', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
    window.history.replaceState({}, '', '/')
  })

  it('kończy się od razu przy ?bezglosu=1', async () => {
    window.history.replaceState({}, '', '/?bezglosu=1')
    await expect(powiedz('test')).resolves.toBeUndefined()
  })

  it('kończy się, gdy brak speechSynthesis (jsdom)', async () => {
    await expect(powiedz('test')).resolves.toBeUndefined()
  })
})
