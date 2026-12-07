"""Filtr danych wrażliwych: maskuje PESEL, IBAN, karty, e-maile i telefony."""
import re
from typing import Callable

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_IBAN = re.compile(r"(?<!\w)PL ?\d{2}(?: ?\d{4}){6}(?!\d)", re.I)
_IBAN_BEZ_PREFIKSU = re.compile(r"(?<!\d)\d{2}(?: ?\d{4}){6}(?!\d)")
_KARTA = re.compile(r"(?<!\d)\d(?:[ -]?\d){12,18}(?!\d)")
_PESEL = re.compile(r"(?<!\d)\d{11}(?!\d)")
_TELEFON = re.compile(
    r"(?<![\d+])(?<!\d[ -])(?:(?:\(\+48\)|\+48|0048)[ -]?\d{3}[ -]?\d{3}[ -]?\d{3}"
    r"|\d{3}[ -]\d{3}[ -]\d{3})(?![ -]?\d)"
)

_WAGI_PESEL = (1, 3, 7, 9, 1, 3, 7, 9, 1, 3)


def _pesel_poprawny(cyfry: str) -> bool:
    suma = sum(int(c) * w for c, w in zip(cyfry, _WAGI_PESEL))
    return (10 - suma % 10) % 10 == int(cyfry[10])


def _luhn_poprawny(cyfry: str) -> bool:
    suma = 0
    for i, c in enumerate(reversed(cyfry)):
        n = int(c)
        if i % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        suma += n
    return suma % 10 == 0


def _iban_pl_poprawny(cyfry: str) -> bool:
    """Suma mod 97 dla polskiego IBAN-u zapisanego bez prefiksu PL (26 cyfr)."""
    return int(cyfry[2:] + "2521" + cyfry[:2]) % 97 == 1


def _tylko_cyfry(tekst: str) -> str:
    return re.sub(r"\D", "", tekst)


def maskuj_wrazliwe(tekst: str) -> tuple[str, dict[str, int]]:
    """Zwraca tekst z maskami i licznik masek per rodzaj (tylko te, które wystąpiły).

    Kolejność ma znaczenie: najpierw dłuższe wzorce (e-mail, IBAN, karta),
    żeby krótsze (PESEL, telefon) nie rozcięły ich w połowie.
    """
    licznik: dict[str, int] = {}

    def podmien(wzor: re.Pattern, nazwa: str, maska: str,
                warunek: Callable[[str], bool] | None = None) -> None:
        nonlocal tekst

        def zamien(m: re.Match) -> str:
            if warunek and not warunek(_tylko_cyfry(m.group())):
                return m.group()
            licznik[nazwa] = licznik.get(nazwa, 0) + 1
            return maska

        tekst = wzor.sub(zamien, tekst)

    podmien(_EMAIL, "email", "[EMAIL]")
    podmien(_IBAN, "iban", "[IBAN]")
    podmien(_IBAN_BEZ_PREFIKSU, "iban", "[IBAN]", _iban_pl_poprawny)
    podmien(_KARTA, "karta", "[KARTA]", _luhn_poprawny)
    podmien(_PESEL, "pesel", "[PESEL]", _pesel_poprawny)
    podmien(_TELEFON, "telefon", "[TELEFON]")
    return tekst, licznik
