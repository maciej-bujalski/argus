"""Pojęcia (TF-IDF n-gramów), nazwy-skróty i współwystępowanie bytów w dokumentach."""
import itertools
import math
import re
from collections import Counter

from argus.graf.model import Relacja
from argus.graf.slownik import NARZEDZIA
from argus.wiedza.indeks import Dokument
from argus.wiedza.swiat_indeksu import _OGONKI, _slug
from argus.wiedza.szukaj import PREFIKS, STOP

FRAZY_NA_DOKUMENT = 5
MIN_DF = 2
MAKS_DF_UDZIAL = 0.4
MALY_KORPUS = 5  # poniżej tej liczby dokumentów df nie ma sensu jako filtr
MAKS_NGRAM = 3
MAKS_WSPOL = 400
WAGA_SCIEZKI = 3  # słowo z nazwy pliku lub folderu liczy się tyle razy, co trzy wystąpienia w tekście
STOP_NAZWY = frozenset({"PL", "OK", "ID", "PDF", "CSV", "TODO", "README"})

_SLOWO = re.compile(r"[a-ząćęłńóśźż0-9]+")
_NAZWA = re.compile(r"\b[A-ZĄĆĘŁŃÓŚŹŻ][A-ZĄĆĘŁŃÓŚŹŻ0-9]{1,7}\b")
# Granice zdań i nagłówków: n-gram nie przechodzi przez kropkę, przecinek, nawias ani koniec linii
_GRANICA = re.compile(r"[.,;:!?()\[\]{}\"“”„|#*>`\n\r]+")


def _stop(slowo: str) -> bool:
    return slowo in STOP or slowo.translate(_OGONKI) in STOP


def _klucz_slowa(slowo: str) -> str:
    return slowo.translate(_OGONKI)[:PREFIKS]


def _ciagi_slow(tekst: str):
    """Ciągi kolejnych słów (długość >= 3, nie liczby) bez granic zdań; krótkie słowa i liczby też je rozcinają."""
    for odcinek in _GRANICA.split(tekst.lower()):
        ciag: list[str] = []
        for slowo in _SLOWO.findall(odcinek):
            if len(slowo) >= 3 and not slowo.isdigit():
                ciag.append(slowo)
            else:
                if ciag:
                    yield ciag
                ciag = []
        if ciag:
            yield ciag


def _ngramy_dokumentu(tekst: str) -> Counter[tuple[str, ...]]:
    """Licznik ngramów jako krotki słów (formy powierzchniowe, małe litery)."""
    licznik: Counter[tuple[str, ...]] = Counter()
    for ciag in _ciagi_slow(tekst):
        for dlugosc in range(1, MAKS_NGRAM + 1):
            for i in range(len(ciag) - dlugosc + 1):
                ngram = tuple(ciag[i:i + dlugosc])
                if _stop(ngram[0]) or _stop(ngram[-1]):
                    continue
                licznik[ngram] += 1
    return licznik


def _tekst_sciezki(wzgledna: str) -> str:
    """Folder i nazwa pliku bez rozszerzenia jako osobne zdania (README pomijamy); myślniki to spacje."""
    czesci = wzgledna.rsplit(".", 1)[0].split("/")
    return ".\n".join(c.replace("-", " ").replace("_", " ") for c in czesci if c.lower() != "readme")


def _podfraza(krotsza: tuple[str, ...], dluzsza: tuple[str, ...]) -> bool:
    n = len(krotsza)
    return any(dluzsza[i:i + n] == krotsza for i in range(len(dluzsza) - n + 1))


def pojecia(dokumenty: list[Dokument],
            na_dokument: int = FRAZY_NA_DOKUMENT) -> dict[str, list[tuple[str, str, float]]]:
    """wzgledna -> [(klucz, nazwa wyświetlana, wynik TF-IDF)], najlepsze pierwsze.

    Klucz to prefiksy słów złączone `-`, więc odmiany ("prognoza", "prognozie") są jednym pojęciem."""
    n = len(dokumenty)
    tf_dok: dict[str, Counter[tuple[str, ...]]] = {}  # klucz (krotka kluczy słów) -> licznik
    formy: dict[tuple[str, ...], Counter[str]] = {}
    df: Counter[tuple[str, ...]] = Counter()
    for d in dokumenty:
        licznik: Counter[tuple[str, ...]] = Counter()
        ngramy = _ngramy_dokumentu(d.tekst)
        # Nazwa pliku i folderu mówi o dokumencie więcej niż pojedyncze zdanie z treści
        for ngram, ile in _ngramy_dokumentu(_tekst_sciezki(d.wzgledna)).items():
            ngramy[ngram] += WAGA_SCIEZKI * ile
        for ngram, ile in ngramy.items():
            klucz = tuple(_klucz_slowa(s) for s in ngram)
            licznik[klucz] += ile
            formy.setdefault(klucz, Counter())[" ".join(ngram)] += ile
        tf_dok[d.wzgledna] = licznik
        df.update(licznik.keys())

    maks_df = n if n < MALY_KORPUS else MAKS_DF_UDZIAL * n
    min_df = 1 if n < MALY_KORPUS else MIN_DF
    nazwa_klucza = {k: min(f.items(), key=lambda p: (-p[1], p[0]))[0] for k, f in formy.items()}

    wynik: dict[str, list[tuple[str, str, float]]] = {}
    for d in dokumenty:
        kandydaci = [k for k in tf_dok[d.wzgledna] if min_df <= df[k] <= maks_df]
        # Podfraza o tym samym df co zawierający ją dłuższy n-gram jest tym samym pojęciem
        kandydaci = [k for k in kandydaci if not any(
            len(inny) > len(k) and df[inny] == df[k] and _podfraza(k, inny) for inny in kandydaci)]
        oceny = sorted(((-tf_dok[d.wzgledna][k] * math.log(n / df[k]), "-".join(k), k)
                        for k in kandydaci))[:na_dokument]
        wynik[d.wzgledna] = [(klucz, nazwa_klucza[k], -minus) for minus, klucz, k in oceny]
    return wynik


def _nazwy_narzedzi() -> frozenset[str]:
    return frozenset(n.lower() for kanon, aliasy in NARZEDZIA.items() for n in (kanon, *aliasy))


def nazwy(dokumenty: list[Dokument]) -> dict[str, list[tuple[str, str]]]:
    """wzgledna -> [(slug, nazwa)] dla skrótów wielkimi literami (PSE, KPI) z >= 2 dokumentów."""
    narzedzia = _nazwy_narzedzi()
    w_dokumencie = {
        d.wzgledna: {t for t in _NAZWA.findall(d.tekst)
                     if t not in STOP_NAZWY and t.lower() not in narzedzia}
        for d in dokumenty}
    df = Counter(t for tokeny in w_dokumencie.values() for t in tokeny)
    return {wzgledna: sorted((_slug(t), t) for t in tokeny if df[t] >= 2)
            for wzgledna, tokeny in w_dokumencie.items()}


def wspolwystepowanie(przypisania: dict[str, set[str]], min_wspolnych: int = 2) -> list[Relacja]:
    """Pary bytów (id z prefiksem) występujące razem w >= `min_wspolnych` dokumentach."""
    pary: Counter[tuple[str, str]] = Counter()
    for ids in przypisania.values():
        pary.update(itertools.combinations(sorted(ids), 2))
    mocne = sorted(((-ile, od, do) for (od, do), ile in pary.items() if ile >= min_wspolnych))
    return [Relacja(od, do, "wspolwystepuje", float(-minus)) for minus, od, do in mocne[:MAKS_WSPOL]]
