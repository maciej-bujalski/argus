import { describe, expect, it } from 'vitest'
import { DetektorMowy, przeprobkuj, rms, decyzjaPoTekscie, rozpoznawanieNaSerwerze } from '../src/glosLokalny'

describe('przeprobkuj', () => {
  it('48 kHz -> 16 kHz skraca trzykrotnie i zachowuje wartości', () => {
    const wej = new Float32Array(48000).fill(0.5)
    const wyj = przeprobkuj(wej, 48000)
    expect(wyj.length).toBe(16000)
    expect(wyj[100]).toBeCloseTo(0.5)
  })
  it('16 kHz zostaje bez zmian', () => {
    const wej = new Float32Array([0.1, 0.2])
    expect(Array.from(przeprobkuj(wej, 16000))).toEqual(Array.from(wej))
  })
})

describe('rms', () => {
  it('liczy średnią kwadratową', () => {
    expect(rms(new Float32Array([0.5, -0.5]))).toBeCloseTo(0.5)
    expect(rms(new Float32Array([]))).toBe(0)
  })
})

describe('DetektorMowy', () => {
  // ramki co 100 ms: głośność -> zdarzenie
  const przebieg = (d: DetektorMowy, glosnosci: number[]) => glosnosci.map((g, i) => d.ramka(g, i * 100))

  it('wypowiedź: start po głośnych ramkach, koniec po ciszy', () => {
    const d = new DetektorMowy()
    const z = przebieg(d, [0.002, 0.002, 0.05, 0.06, 0.05, 0.05, 0.002, 0.002, 0.002, 0.002, 0.002, 0.002, 0.002, 0.002, 0.002])
    expect(z.indexOf('start')).toBe(2)
    expect(z.filter((x) => x === 'koniec')).toHaveLength(1)
    expect(z.lastIndexOf('koniec')).toBeGreaterThan(z.indexOf('start') + 4)
  })

  it('krótki trzask nie jest wypowiedzią', () => {
    const d = new DetektorMowy()
    const z = przebieg(d, [0.002, 0.2, 0.002, 0.002, 0.002, 0.002, 0.002, 0.002, 0.002, 0.002, 0.002])
    expect(z).toContain('start')
    expect(z).toContain('odrzuc')
    expect(z).not.toContain('koniec')
  })

  it('za długa wypowiedź kończy się po limicie', () => {
    const d = new DetektorMowy({ maksMs: 1000 })
    const z = przebieg(d, Array(20).fill(0.05))
    expect(z).toContain('koniec')
  })

  it('próg rośnie z cichym szumem tła', () => {
    const d = new DetektorMowy()
    przebieg(d, Array(60).fill(0.01)) // cichy wentylator
    expect(d.prog).toBeGreaterThan(0.025)
  })

  it('głośny stały szum po limicie staje się tłem, a nie kolejną wypowiedzią', () => {
    const d = new DetektorMowy({ maksMs: 1000 })
    const z = przebieg(d, Array(40).fill(0.05))
    expect(z.filter((x) => x === 'start')).toHaveLength(1)
    expect(d.prog).toBeGreaterThan(0.05)
  })
})

describe('decyzjaPoTekscie', () => {
  it('nasłuch: tylko ze słowem Argus', () => {
    expect(decyzjaPoTekscie('która godzina', { raz: false, czeka: false })).toEqual({ polecenie: null, czeka: false })
    expect(decyzjaPoTekscie('Argus, która godzina?', { raz: false, czeka: false })).toEqual({ polecenie: 'która godzina?', czeka: false })
  })
  it('samo „Argus” czeka na następną wypowiedź', () => {
    expect(decyzjaPoTekscie('Argus.', { raz: false, czeka: false })).toEqual({ polecenie: null, czeka: true })
    expect(decyzjaPoTekscie('która godzina', { raz: false, czeka: true })).toEqual({ polecenie: 'która godzina', czeka: false })
  })
  it('jednorazowo słowo nie jest potrzebne', () => {
    expect(decyzjaPoTekscie('która godzina', { raz: true, czeka: false })).toEqual({ polecenie: 'która godzina', czeka: false })
  })
  it('pusty tekst nic nie robi', () => {
    expect(decyzjaPoTekscie('', { raz: true, czeka: true })).toEqual({ polecenie: null, czeka: true })
  })
})

describe('DetektorMowy.przerwij', () => {
  it('porzuca zaczętą wypowiedź bez zdarzenia końca', () => {
    const d = new DetektorMowy()
    expect(d.ramka(0.1, 0)).toBe('start')
    d.przerwij()
    expect(d.ramka(0.001, 2000)).toBeNull()
  })
})

describe('rozpoznawanieNaSerwerze', () => {
  it('każdy silnik serwera nagrywa przez /api/rozpoznaj, przeglądarka nie', () => {
    expect(rozpoznawanieNaSerwerze('whisper')).toBe(true)
    expect(rozpoznawanieNaSerwerze('faster-whisper')).toBe(true)
    expect(rozpoznawanieNaSerwerze('groq')).toBe(true)
    expect(rozpoznawanieNaSerwerze('przegladarka')).toBe(false)
  })
})
