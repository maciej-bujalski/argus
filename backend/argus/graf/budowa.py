"""Budowa grafu wiedzy z indeksu: struktura, pojęcia, nazwy, podobne dokumenty i limit rozmiaru."""
from collections import Counter

import numpy as np

from argus.graf.frazy import nazwy, pojecia, wspolwystepowanie
from argus.graf.model import Byt, Graf, Relacja
from argus.graf.struktura import najczestszy_obszar, byty_struktury
from argus.wiedza.indeks import Indeks
from argus.wiedza.swiat_indeksu import grupy_swiata

MAKS_BYTOW = 300
# Podobieństwo dokumentów liczymy ze średnich wektorów fragmentów. Próg jest względny, bo skala
# kosinusów zależy od modelu: para musi być w górnych 10% wszystkich par, ale nie poniżej podłogi
# (zbiór bez prawdziwych powiązań nie powinien udawać ich szumem).
SASIEDZI_DOK = 3
PERCENTYL_DOK = 90.0
PODLOGA_DOK = 0.5
TOLERANCJA = 1e-6  # tylko dla percentyla: identyczne wektory w float32 dają kosinus 1 - 1e-7


def podobne_dokumenty(nazwy: list[str], macierz: np.ndarray) -> list[Relacja]:
    """Relacje `podobny` między dokumentami o znormalizowanych wektorach (wiersze `macierz`).

    Każdy dokument dostaje maks. SASIEDZI_DOK najbliższych sąsiadów z kosinusem co najmniej
    max(percentyl PERCENTYL_DOK wszystkich par, PODLOGA_DOK); para występuje raz, `od` < `do`."""
    n = len(nazwy)
    if n < 2:
        return []
    kosinusy = macierz @ macierz.T
    gora = np.triu_indices(n, k=1)
    prog = max(float(np.percentile(kosinusy[gora], PERCENTYL_DOK)) - TOLERANCJA, PODLOGA_DOK)
    pary: dict[tuple[str, str], float] = {}
    for i in range(n):
        # remisy rozstrzyga nazwa, żeby wynik nie zależał od kolejności w pamięci
        kandydaci = sorted((j for j in range(n) if j != i and kosinusy[i, j] >= prog),
                           key=lambda j: (-kosinusy[i, j], nazwy[j]))[:SASIEDZI_DOK]
        for j in kandydaci:
            para = (min(nazwy[i], nazwy[j]), max(nazwy[i], nazwy[j]))
            pary[para] = round(float(kosinusy[i, j]), 3)
    return [Relacja(od, do, "podobny", waga) for (od, do), waga in sorted(pary.items())]


def _przytnij(byty: list[Byt], relacje: list[Relacja], maks_bytow: int) -> Graf:
    """Zostawia grupy, potem najlepiej połączone dokumenty, potem najczęstsze pojęcia, nazwy i narzędzia.

    Grupy są zawsze (to szkielet widoku), dokumenty wg stopnia, bo bez nich nie ma po co rysować
    sieci, a reszta wg liczby dokumentów, w których byt występuje. Remisy rozstrzyga id."""
    stopien: Counter[str] = Counter()
    for r in relacje:
        stopien[r.od] += 1
        stopien[r.do] += 1
    grupy = [b for b in byty if b.rodzaj == "grupa"]
    dokumenty = sorted((b for b in byty if b.rodzaj == "dokument"), key=lambda b: (-stopien[b.id], b.id))
    reszta = sorted((b for b in byty if b.rodzaj not in ("grupa", "dokument")),
                    key=lambda b: (-b.waga, b.id))
    zachowane = (grupy + dokumenty + reszta)[:max(maks_bytow, len(grupy))]
    ids = {b.id for b in zachowane}
    return Graf(tuple(zachowane),
                tuple(r for r in relacje if r.od in ids and r.do in ids),
                len(byty) - len(zachowane))


def zbuduj_graf(indeks: Indeks, maks_bytow: int = MAKS_BYTOW) -> Graf:
    """Graf wiedzy z samego indeksu (bez sieci i modeli): deterministyczny dla tego samego indeksu."""
    dokumenty = indeks.dokumenty()
    byty, relacje = byty_struktury(dokumenty, grupy_swiata(indeks))
    obszar_dok = {d.wzgledna: d.obszar for d in dokumenty}
    przypisania: dict[str, set[str]] = {d.wzgledna: set() for d in dokumenty}
    for r in relacje:
        if r.rodzaj == "uzywa":
            przypisania[r.od[2:]].add(r.do)

    # byt -> dokumenty, które go wspominają; nazwa wyświetlana pojęcia jest wspólna dla całego korpusu
    wspominajacy: dict[str, list[str]] = {}
    etykiety: dict[str, tuple[str, str]] = {}
    for wzgledna, lista in pojecia(dokumenty).items():
        for klucz, nazwa, wynik in lista:
            id_ = f"p:{klucz}"
            etykiety[id_] = (nazwa, "pojecie")
            wspominajacy.setdefault(id_, []).append(wzgledna)
            przypisania[wzgledna].add(id_)
            relacje.append(Relacja(f"d:{wzgledna}", id_, "wspomina", round(wynik, 3)))
    for wzgledna, lista in nazwy(dokumenty).items():
        for slug, nazwa in lista:
            id_ = f"a:{slug}"
            etykiety[id_] = (nazwa, "nazwa")
            wspominajacy.setdefault(id_, []).append(wzgledna)
            przypisania[wzgledna].add(id_)
            relacje.append(Relacja(f"d:{wzgledna}", id_, "wspomina", 1.0))
    for id_ in sorted(etykiety):
        nazwa, rodzaj = etykiety[id_]
        dok = wspominajacy[id_]
        byty.append(Byt(id_, nazwa, rodzaj, najczestszy_obszar([obszar_dok[w] for w in dok]), len(dok)))

    relacje += wspolwystepowanie(przypisania)
    wzgledne, macierz = indeks.wektory_plikow()
    relacje += podobne_dokumenty([f"d:{w}" for w in wzgledne], macierz)
    return _przytnij(byty, relacje, maks_bytow)
