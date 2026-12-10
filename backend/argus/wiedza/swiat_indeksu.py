"""Świat budowany z indeksu: węzły to foldery i pliki, liczby pochodzą z prawdziwych danych."""
import re
import time
from collections import defaultdict
from dataclasses import dataclass

import numpy as np

from argus.swiat import Obszar, Swiat, Wezel
from argus.wiedza.indeks import Indeks
from argus.wiedza.szukaj import STOP

MAKS_WEZLOW = 6
# Próg połączenia jest względny, bo skala kosinusów zależy od modelu (hash i e5 dają wyższe
# wartości, bge-m3 dla spokrewnionych fragmentów zwykle 0,5-0,8). Para jest "połączona", gdy
# jej podobieństwo należy do najwyższego 1% wśród wszystkich par (percentyl PERCENTYL_POLACZENIA),
# ale nie jest mniejsze niż PODLOGA_POLACZENIA (żeby zbiór bez prawdziwych powiązań nie
# udawał ich szumem). Percentyl liczymy na próbce wierszy, żeby pamięć nie rosła z n².
PERCENTYL_POLACZENIA = 99.0
PODLOGA_POLACZENIA = 0.5
PROBKA_WIERSZY = 512
MAKS_SASIADOW = 5
PORCJA = 512  # tyle wierszy macierzy podobieństw liczymy naraz (pamięć rośnie z n, nie z n²)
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


def _prog_polaczenia(macierz: np.ndarray) -> float:
    """Próg podobieństwa dla tego modelu i zbioru (patrz komentarz przy PERCENTYL_POLACZENIA)."""
    n = len(macierz)
    wiersze = np.unique(np.linspace(0, n - 1, min(n, PROBKA_WIERSZY)).astype(int))
    blok = macierz[wiersze] @ macierz.T
    blok[np.arange(len(wiersze)), wiersze] = np.nan  # bez przekątnej
    prog = float(np.nanpercentile(blok, PERCENTYL_POLACZENIA))
    return max(prog, PODLOGA_POLACZENIA)


def _liczba_polaczen(indeks: Indeks) -> int:
    """Pary fragmentów o podobieństwie w górnym 1% (patrz `_prog_polaczenia`); każdy fragment
    łączy się z najwyżej 5 sąsiadami."""
    macierz, _ = indeks.wektory()
    n = len(macierz)
    if n < 2:
        return 0
    prog = _prog_polaczenia(macierz) - 1e-6  # tolerancja na błąd float32 (identyczne wektory)
    pary: set[tuple[int, int]] = set()
    k = min(MAKS_SASIADOW, n - 1)
    for start in range(0, n, PORCJA):
        blok = macierz[start:start + PORCJA] @ macierz.T
        blok[np.arange(len(blok)), np.arange(start, start + len(blok))] = -1.0  # bez przekątnej
        najlepsi = np.argpartition(-blok, k - 1, axis=1)[:, :k]
        for wiersz, sasiedzi in enumerate(najlepsi):
            i = start + wiersz
            for j in sasiedzi:
                if blok[wiersz, j] >= prog:
                    pary.add((min(i, int(j)), max(i, int(j))))
    return len(pary)


def _aktywnosc(pliki: list[tuple[str, str, int, float]], teraz: float | None) -> tuple[int, ...]:
    godziny = [0] * 24
    for _, _, _, mtime in pliki:
        if teraz is not None and not teraz - 86400 <= mtime <= teraz:
            continue
        godziny[time.localtime(mtime).tm_hour] += 1
    return tuple(godziny)


def swiat_z_indeksu(indeks: Indeks, wlasciciel: str, teraz: float | None = None) -> Swiat:
    """Świat z zawartości indeksu. `teraz` ogranicza aktywność do ostatniej doby (None: wszystkie pliki)."""
    pliki = indeks.pliki_statystyki()
    return Swiat(
        wlasciciel=wlasciciel,
        wezly=_wezly(_grupy(pliki)),
        liczba_wezlow=indeks.liczba_fragmentow(),
        liczba_polaczen=_liczba_polaczen(indeks),
        aktywnosc_24h=_aktywnosc(pliki, teraz),
    )
