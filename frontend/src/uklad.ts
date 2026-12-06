// Układ węzłów świata na scenie 3D.
// Kąt 0..π to przód sceny (niżej), π..2π tył (wyżej), żeby etykiety nie wchodziły na rdzeń.

export function pozycjaWezla(indeks: number, ile: number): [number, number, number] {
  const kat = ((indeks + 0.5) / ile) * Math.PI * 2
  const promien = 4.0 + (indeks % 3) * 0.1 // 4.0–4.2
  const t = ile > 1 ? indeks / (ile - 1) : 0
  const y = -1.9 + t * 4.4 // od przodu (nisko) do tyłu (wysoko)
  return [Math.cos(kat) * promien * 0.72, y, Math.sin(kat) * promien * 0.62]
}

const KOLORY: Record<string, string> = {
  projekty: '#5fd8ff',
  wiedza: '#9fe8ff',
  kariera: '#b99bff',
  internet: '#ffb347',
}

export function kolorObszaru(obszar: string): string {
  return KOLORY[obszar] ?? KOLORY.projekty
}
