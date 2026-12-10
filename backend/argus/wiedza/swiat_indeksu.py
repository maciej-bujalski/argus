"""Świat budowany z indeksu: węzły to foldery i pliki, liczby pochodzą z prawdziwych danych."""
import re
import time
from collections import defaultdict
from dataclasses import dataclass

from argus.swiat import Obszar, Swiat, Wezel
from argus.wiedza.indeks import Indeks
from argus.wiedza.szukaj import STOP

MAKS_WEZLOW = 6
KOLEJNOSC_OBSZAROW: tuple[Obszar, ...] = ("projekty", "wiedza", "kariera")

_OGONKI = str.maketrans("ąćęłńóśźż", "acelnoszz")
INTERNET = Wezel("internet", "Internet", "wiedza spoza Twojego świata", "internet",
                 ("internet", "wiadomosci", "szukaj"))


def _liczebnik(n: int, jeden: str, kilka: str, wiele: str) -> str:
    if n == 1:
        return f"{n} {jeden}"
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return f"{n} {kilka}"
    return f"{n} {wiele}"


def odmiana_dokumentow(n: int) -> str:
    return _liczebnik(n, "dokument", "dokumenty", "dokumentów")


def _odmiana_fragmentow(n: int) -> str:
    return _liczebnik(n, "fragment", "fragmenty", "fragmentów")


def _slug(nazwa: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", nazwa.lower().translate(_OGONKI)).strip("-") or "wezel"


def _rdzenie(nazwa: str) -> tuple[str, ...]:
    slowa = re.findall(r"[a-z0-9]+", nazwa.lower().translate(_OGONKI))
    # Krótkie rdzenie ("na", "cv") pasowałyby przez prefiks do połowy pytań; słowa pomocnicze też
    return tuple(dict.fromkeys(s[:5] for s in slowa if len(s) >= 3 and s not in STOP))


@dataclass
class _Grupa:
    nazwa: str
    obszar: Obszar
    prefiks: str
    dokumenty: int = 0
    fragmenty: int = 0


def _grupy(pliki: list[tuple[str, str, int, float]]) -> list[_Grupa]:
    """Podfolder drugiego poziomu; pliki leżące luzem w folderze tworzą jedną grupę folderu
    (płaski folder notatek byłby inaczej rozbity na węzeł na plik)."""
    grupy: dict[str, _Grupa] = {}
    for wzgledna, obszar, n_frag, _ in pliki:
        czesci = wzgledna.split("/")
        if len(czesci) >= 3:
            klucz, nazwa, prefiks = "/".join(czesci[:2]), czesci[1], "/".join(czesci[:2]) + "/"
        else:
            klucz, nazwa, prefiks = czesci[0] + "/", czesci[0], czesci[0] + "/"
        g = grupy.setdefault(klucz, _Grupa(nazwa, obszar, prefiks))
        g.dokumenty += 1
        g.fragmenty += n_frag
    return list(grupy.values())


def grupy_swiata(indeks: Indeks) -> list[tuple[str, str, str]]:
    """Wszystkie grupy (prefiks, nazwa, obszar), po prefiksie; nie tylko te wybrane do sceny."""
    return sorted((g.prefiks, g.nazwa, g.obszar) for g in _grupy(indeks.pliki_statystyki()))


def _wybierz(grupy: list[_Grupa]) -> list[_Grupa]:
    """Maks. MAKS_WEZLOW grup wg liczby fragmentów, ale każdy obszar ma swojego przedstawiciela."""
    wedlug_liczby = sorted(grupy, key=lambda g: (-g.fragmenty, g.prefiks))
    wybrane: list[_Grupa] = []
    for obszar in KOLEJNOSC_OBSZAROW:
        najlepsza = next((g for g in wedlug_liczby if g.obszar == obszar), None)
        if najlepsza:
            wybrane.append(najlepsza)
    for g in wedlug_liczby:
        if len(wybrane) >= MAKS_WEZLOW:
            break
        if g not in wybrane:
            wybrane.append(g)
    kolejnosc = {o: i for i, o in enumerate(KOLEJNOSC_OBSZAROW)}
    return sorted(wybrane, key=lambda g: (kolejnosc[g.obszar], -g.fragmenty, g.prefiks))


def _wezly(grupy: list[_Grupa]) -> tuple[Wezel, ...]:
    uzyte = {"internet"}
    wynik = []
    for g in _wybierz(grupy):
        baza = _slug(g.nazwa)
        id_, i = baza, 2
        while id_ in uzyte:
            id_, i = f"{baza}-{i}", i + 1
        uzyte.add(id_)
        opis = f"{odmiana_dokumentow(g.dokumenty)} · {_odmiana_fragmentow(g.fragmenty)}"
        wynik.append(Wezel(id_, g.nazwa, opis, g.obszar, _rdzenie(g.nazwa), g.prefiks))
    return (*wynik, INTERNET)


def _aktywnosc(pliki: list[tuple[str, str, int, float]], teraz: float | None) -> tuple[int, ...]:
    godziny = [0] * 24
    for _, _, _, mtime in pliki:
        if teraz is not None and not teraz - 86400 <= mtime <= teraz:
            continue
        godziny[time.localtime(mtime).tm_hour] += 1
    return tuple(godziny)


def swiat_z_indeksu(indeks: Indeks, wlasciciel: str, teraz: float | None = None,
                    liczba_polaczen: int = 0) -> Swiat:
    """Świat z zawartości indeksu. `teraz` ogranicza aktywność do ostatniej doby (None: wszystkie pliki);
    `liczba_polaczen` to liczba relacji grafu wiedzy (liczy ją budowa grafu, nie ten moduł)."""
    pliki = indeks.pliki_statystyki()
    return Swiat(
        wlasciciel=wlasciciel,
        wezly=_wezly(_grupy(pliki)),
        liczba_wezlow=indeks.liczba_fragmentow(),
        liczba_polaczen=liczba_polaczen,
        aktywnosc_24h=_aktywnosc(pliki, teraz),
    )
