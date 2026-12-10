"""Model świata: węzły wiedzy właściciela i dobór fokusu do wypowiedzi."""
import re
from dataclasses import dataclass
from typing import Literal

Obszar = Literal["projekty", "wiedza", "kariera", "internet"]

# ł nie rozkłada się w NFKD, więc obsługujemy polskie litery tablicą.
_OGONKI = str.maketrans("ąćęłńóśźż", "acelnoszz")

# Rdzenie słów wskazujące cały obszar ("Co mam w projektach?"). Bez "prac": pasowałoby do
# "Nad czym pracuję?", które nie jest pytaniem o karierę.
SLOWA_OBSZARU: dict[str, tuple[str, ...]] = {
    "projekty": ("projekt",),
    "wiedza": ("wiedz", "notat"),
    "kariera": ("karier", "rekrut", "praca", "pracy", "prace"),
    "internet": ("internet", "internec"),
}


@dataclass(frozen=True)
class Wezel:
    id: str
    nazwa: str
    opis: str
    obszar: Obszar
    slowa: tuple[str, ...] = ()
    prefiks: str = ""  # początek ścieżek plików węzła (szczegół backendu, nie idzie do HUD-a)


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


def wezel_zrodla(wzgledna: str, swiat: Swiat) -> str | None:
    """Id węzła o najdłuższym niepustym prefiksie ścieżki pasującym do pliku (źródła).
    Najdłuższy, bo węzeł folderu ("Notatki/") obejmuje też ścieżki węzłów podfolderów."""
    pasujace = [w for w in swiat.wezly if w.prefiks and wzgledna.startswith(w.prefiks)]
    return max(pasujace, key=lambda w: len(w.prefiks)).id if pasujace else None


def dobierz_fokus(tekst: str, swiat: Swiat) -> str | None:
    """Id węzła, którego dotyczy tekst, albo None, gdy nic nie pasuje.

    Kolejność rozstrzygania:
    1. nazwa lub słowo kluczowe węzła (pierwszy pasujący węzeł w kolejności świata);
    2. rdzeń nazwy obszaru (SLOWA_OBSZARU, np. "projekt" -> projekty): pierwszy węzeł
       tego obszaru, obszary sprawdzane w kolejności tablicy;
    3. brak dopasowania: None (rozmowa ogólna, bez fokusu).
    """
    znormalizowany = _normalizuj(tekst)
    for wezel in swiat.wezly:
        frazy = (wezel.nazwa, *wezel.slowa)
        if any(_wystepuje(_normalizuj(f), znormalizowany) for f in frazy):
            return wezel.id
    for obszar, rdzenie in SLOWA_OBSZARU.items():
        if any(_wystepuje(r, znormalizowany) for r in rdzenie):
            return next((w.id for w in swiat.wezly if w.obszar == obszar), None)
    return None
