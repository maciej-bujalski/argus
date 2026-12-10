// Wspólne formaty liczb: polski zapis, spacja jako separator tysięcy także dla 4 cyfr ("1 131")
const f0 = new Intl.NumberFormat('pl-PL', { useGrouping: 'always' })
const f1 = new Intl.NumberFormat('pl-PL', { useGrouping: 'always', minimumFractionDigits: 1, maximumFractionDigits: 1 })

export const liczba = (n: number): string => f0.format(n)
export const liczbaDz = (n: number): string => f1.format(n)

// Polska odmiana rzeczownika po liczbie: [1 fragment, 2-4 fragmenty, 5+ fragmentów]
export function odmiana(n: number, [jeden, kilka, wiele]: readonly [string, string, string]): string {
  if (n === 1) return jeden
  const j = n % 10
  const d = n % 100
  return j >= 2 && j <= 4 && (d < 12 || d > 14) ? kilka : wiele
}

// Odnośniki do źródeł w odpowiedzi: "MAE [1] i [2][3]." -> ["MAE ", 1, " i ", 2, 3, "."]
export function podzielOdnosniki(tekst: string): (string | number)[] {
  return tekst
    .split(/\[(\d{1,3})\]/)
    .map((czesc, i) => (i % 2 === 1 ? Number(czesc) : czesc))
    .filter((czesc) => czesc !== '')
}

/** Powyżej tylu znaków odpowiedź nie mieści się jako napis pod rdzeniem: przechodzi w tryb
 * czytania (mniejsza czcionka, tło, przewijanie), żeby nie nachodziła na scenę. */
export const DLUGA_ODPOWIEDZ = 180

export const dlugaOdpowiedz = (tekst: string): boolean => tekst.length > DLUGA_ODPOWIEDZ
