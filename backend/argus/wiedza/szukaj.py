"""Wyszukiwanie: BM25 (FTS5), wektorowe i hybrydowe (RRF)."""
import re
from dataclasses import dataclass
from typing import Literal

import numpy as np

from argus.wiedza.embeddingi import Embedder, EmbedderST
from argus.wiedza.indeks import Indeks

Tryb = Literal["bm25", "wektor", "hybryda"]

TOP = 50          # długość list wejściowych do RRF
RRF_K = 60        # stała RRF: tłumi przewagę pierwszych pozycji
PREFIKS = 5       # "rowerach" i "rowery" dają ten sam prefiks "rower"
# Progi podobieństwa dla modeli. Model z progiem jest bramkowany wyłącznie podobieństwem, bo OR po
# prefiksach w BM25 wpuszcza prawie każde pytanie ("ile", "dzial").
# Uwaga o kalibracji: 0.47 dla bge-m3 wybrano na tych samych 40 pytaniach, na których liczona jest
# główna ocena (5 pytań spoza), z marginesem 0.46 (najwyższe pytanie spoza) vs 0.47. Wynik "spoza"
# z głównej tabeli jest więc w próbie; uczciwą miarą jest zbiór kontrolny w docs/ocena.md.
PROG_WEKTOR = {"intfloat/multilingual-e5-small": 0.80, "BAAI/bge-m3": 0.47}
PROG_DOMYSLNY = 0.25

_OGONKI = str.maketrans("ąćęłńóśźż", "acelnoszz")
_SLOWO = re.compile(r"[a-z0-9]+")
STOP = frozenset("""
i a w z o u na do od po za ze to jest sa był była było byc nie tak jak co czy ale lub oraz
dla przy pod nad przez bez ten ta te tym tej tego ich jego jej sie mi mnie mam ma jaki jaka
jakie gdzie kiedy ktory ktora ktore
""".split())


@dataclass(frozen=True)
class Trafienie:
    fragment_id: int
    wzgledna: str
    obszar: str
    naglowek: str
    tekst: str
    wynik: float


def zapytanie_fts(pytanie: str) -> str:
    """Bezpieczne zapytanie FTS5: tokeny [a-z0-9] w cudzysłowach, długie z gwiazdką (prefiks)."""
    wynik = []
    for token in _SLOWO.findall(pytanie.lower().translate(_OGONKI)):
        if token in STOP:
            continue
        wynik.append(f'"{token[:PREFIKS]}"*' if len(token) >= 4 else f'"{token}"')
    return " OR ".join(wynik)


def tryb_dla_embeddera(embedder: Embedder) -> Tryb:
    """Model ze skalibrowanym progiem (prawdziwy ST) rankujemy samym podobieństwem, resztę hybrydą."""
    if isinstance(embedder, EmbedderST) and embedder.nazwa in PROG_WEKTOR:
        return "wektor"
    return "hybryda"


class Wyszukiwarka:
    def __init__(self, indeks: Indeks, embedder: Embedder, tryb: Tryb = "hybryda") -> None:
        self._indeks = indeks
        self._embedder = embedder
        self._tryb = tryb

    @property
    def tryb(self) -> Tryb:
        """Tryb rankingu używany przez `trafne`."""
        return self._tryb

    @property
    def indeks(self) -> Indeks:
        return self._indeks

    def _bm25(self, pytanie: str, limit: int) -> list[tuple[int, float]]:
        return self._indeks.szukaj_fts(zapytanie_fts(pytanie), limit)

    def _wszystkie_podobienstwa(self, pytanie: str) -> list[tuple[int, float]]:
        macierz, ids = self._indeks.wektory()
        if not ids:
            return []
        q = self._embedder.zakoduj([pytanie], "zapytanie")[0]
        podobienstwa = macierz @ q
        kolejnosc = np.argsort(-podobienstwa, kind="stable")
        return [(ids[i], float(podobienstwa[i])) for i in kolejnosc]

    def _wektor(self, pytanie: str, limit: int) -> list[tuple[int, float]]:
        macierz, ids = self._indeks.wektory()
        if not ids:
            return []
        q = self._embedder.zakoduj([pytanie], "zapytanie")[0]
        podobienstwa = macierz @ q
        n = min(limit, len(ids))
        top = np.argpartition(-podobienstwa, n - 1)[:n]
        top = top[np.argsort(-podobienstwa[top], kind="stable")]
        return [(ids[i], float(podobienstwa[i])) for i in top]

    @staticmethod
    def _rrf(*listy: list[tuple[int, float]]) -> list[tuple[int, float]]:
        suma: dict[int, float] = {}
        for lista in listy:
            for pozycja, (fid, _) in enumerate(lista, start=1):
                suma[fid] = suma.get(fid, 0.0) + 1.0 / (RRF_K + pozycja)
        return sorted(suma.items(), key=lambda p: (-p[1], p[0]))

    def _trafienia(self, pary: list[tuple[int, float]]) -> list[Trafienie]:
        wynik = []
        for fid, ocena in pary:
            f = self._indeks.fragment(fid)
            wynik.append(Trafienie(fid, f["wzgledna"], f["obszar"], f["naglowek"], f["tekst"], ocena))
        return wynik

    def szukaj(self, pytanie: str, k: int = 5, tryb: Tryb = "hybryda") -> list[Trafienie]:
        if tryb == "bm25":
            pary = self._bm25(pytanie, k)
        elif tryb == "wektor":
            pary = self._wektor(pytanie, k)
        else:
            pary = self._rrf(self._bm25(pytanie, TOP), self._wektor(pytanie, TOP))[:k]
        return self._trafienia(pary)

    def trafne(self, pytanie: str, k: int = 5) -> list[Trafienie]:
        """Ranking wg `tryb` (domyślnie hybryda), ale tylko fragmenty wystarczająco trafne.

        Model ze skalibrowanym progiem (PROG_WEKTOR): tylko fragmenty o podobieństwie >= próg.
        Pozostałe: trafione słowami (BM25) albo podobne ponad PROG_DOMYSLNY.
        """
        bm25 = self._bm25(pytanie, TOP)
        nazwa = self._embedder.nazwa
        prog = PROG_WEKTOR.get(nazwa, PROG_DOMYSLNY)
        podobne = self._wszystkie_podobienstwa(pytanie)
        dobre = {fid for fid, p in podobne if p >= prog}
        if nazwa not in PROG_WEKTOR:
            dobre |= {fid for fid, _ in bm25}
        if self._tryb == "wektor":
            ranking = podobne
        elif self._tryb == "bm25":
            ranking = bm25
        else:
            ranking = self._rrf(bm25, podobne[:TOP])
        return self._trafienia([p for p in ranking if p[0] in dobre][:k])
