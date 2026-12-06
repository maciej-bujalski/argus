// Wspólne formaty liczb: polski zapis, spacja jako separator tysięcy także dla 4 cyfr ("1 131")
const f0 = new Intl.NumberFormat('pl-PL', { useGrouping: 'always' })
const f1 = new Intl.NumberFormat('pl-PL', { useGrouping: 'always', minimumFractionDigits: 1, maximumFractionDigits: 1 })

export const liczba = (n: number): string => f0.format(n)
export const liczbaDz = (n: number): string => f1.format(n)
