"""Model świata: węzły wiedzy właściciela i dobór fokusu do wypowiedzi."""
import re
from dataclasses import dataclass
from typing import Literal

Obszar = Literal["projekty", "wiedza", "kariera", "internet"]

# ł nie rozkłada się w NFKD, więc obsługujemy polskie litery tablicą.
_OGONKI = str.maketrans("ąćęłńóśźż", "acelnoszz")
DOMYSLNY_FOKUS = "internet"


@dataclass(frozen=True)
class Wezel:
    id: str
    nazwa: str
    opis: str
    obszar: Obszar
    slowa: tuple[str, ...] = ()


@dataclass(frozen=True)
class Swiat:
    wlasciciel: str
    wezly: tuple[Wezel, ...]
    liczba_wezlow: int
    liczba_polaczen: int
    aktywnosc_24h: tuple[int, ...]

    def do_json(self) -> dict:
        """Postać dla frontendu (bez `slowa`, to szczegół backendu)."""
        return {
            "wlasciciel": self.wlasciciel,
            "wezly": [
                {"id": w.id, "nazwa": w.nazwa, "opis": w.opis, "obszar": w.obszar}
                for w in self.wezly
            ],
            "liczba_wezlow": self.liczba_wezlow,
            "liczba_polaczen": self.liczba_polaczen,
            "aktywnosc_24h": list(self.aktywnosc_24h),
        }


def _normalizuj(tekst: str) -> str:
    return tekst.lower().translate(_OGONKI)


def _wystepuje(fraza: str, tekst: str) -> bool:
    """Fraza zaczyna się na początku słowa w tekście (prefiks słowa)."""
    return re.search(r"(?<!\w)" + re.escape(fraza), tekst) is not None


def dobierz_fokus(tekst: str, swiat: Swiat) -> str:
    """Id węzła, którego nazwa lub słowo kluczowe występuje w tekście."""
    znormalizowany = _normalizuj(tekst)
    for wezel in swiat.wezly:
        if wezel.id == DOMYSLNY_FOKUS:
            continue
        frazy = (wezel.nazwa, *wezel.slowa)
        if any(_wystepuje(_normalizuj(f), znormalizowany) for f in frazy):
            return wezel.id
    return DOMYSLNY_FOKUS
