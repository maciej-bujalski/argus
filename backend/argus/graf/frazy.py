"""Pojęcia (TF-IDF n-gramów), nazwy-skróty i współwystępowanie bytów w dokumentach."""
import itertools
import math
import re
from collections import Counter
from functools import lru_cache

from argus.graf.model import Relacja
from argus.graf.slownik import NARZEDZIA
from argus.wiedza.indeks import Dokument
from argus.wiedza.filtr import ZNACZNIKI_MASKI
from argus.wiedza.szukaj import STOP
from argus.wiedza.tekst import OGONKI, SLOWO, klucz_slowa, slug

FRAZY_NA_DOKUMENT = 5
MIN_DF = 2
MAKS_DF_UDZIAL = 0.4
MALY_KORPUS = 5  # poniżej tej liczby dokumentów df nie ma sensu jako filtr
MAKS_NGRAM = 3
MAKS_WSPOL = 400
# Nazwa folderu i pliku mówi o dokumencie więcej niż pojedyncze zdanie: bez tego "rowery" w README projektu
# o rowerach lądowały dopiero na 10. miejscu. Słowo ze ścieżki liczy się jak tyle wystąpień w tekście.
WAGA_SCIEZKI = 3
STOP_NAZWY = frozenset({"PL", "OK", "ID", "PDF", "CSV", "TODO", "README", "BI"} | set("""
SELECT FROM WHERE JOIN AND OR NOT NULL GROUP ORDER BY AS ON IN IS LEFT RIGHT INNER OUTER CASE WHEN
THEN ELSE END WITH UNION INSERT UPDATE DELETE CREATE TABLE VIEW HAVING LIMIT DISTINCT COUNT SUM AVG
MIN MAX TRUE FALSE
""".split()))
# Pojęciami liczymy tylko dokumenty tekstowe; pliki kodu zostają przy narzędziach i linkach
ROZSZERZENIA_TEKSTU = (".md", ".txt", ".pdf", ".docx")
# Słowa bez treści, które nie są w STOP wyszukiwarki, a wpadały do czołówki w demo (podane z odmianą;
# porównujemy po kluczu, więc "kazde", "kazda" i "kazdy" to osobne wpisy, a "lipca" łapie też "lipcu")
STOP_POJECIA_SLOWA = """
każdy każda każde każdego wszystko wszystkie rzecz rzeczy sposób sposoby przykład przykłady powyżej
poniżej zostaje zostały również także tylko kilka wiele można trzeba jeszcze dlatego bardzo
styczeń stycznia luty lutego marzec marca kwiecień kwietnia maj maja czerwiec czerwca lipiec lipca
lipcu sierpień sierpnia wrzesień września październik października listopad listopada grudzień grudnia
""".split()

_NAZWA = re.compile(r"\b[A-ZĄĆĘŁŃÓŚŹŻ][A-ZĄĆĘŁŃÓŚŹŻ0-9]{1,7}\b")
# Granice zdań i nagłówków: n-gram nie przechodzi przez kropkę, przecinek, nawias ani koniec linii
# Angielskie słowa funkcyjne z dokumentów technicznych ("data from the", "commit this"); liczą się jak STOP
ANGIELSKIE_STOP = frozenset("""
the an of to and or for with from this that is are be in on at by it as contains commit
""".split())
_GRANICA = re.compile(r"[.,;:!?()\[\]{}\"“”„|#*>`\n\r]+")


@lru_cache(maxsize=None)
def _stop(slowo: str) -> bool:
    return slowo in STOP or slowo in ANGIELSKIE_STOP or slowo.translate(OGONKI) in STOP


STOP_POJECIA = frozenset(klucz_slowa(s) for s in STOP_POJECIA_SLOWA)


def _klucze_narzedzi() -> frozenset[str]:
    """Klucze nazw i aliasów narzędzi w tej samej postaci co klucze pojęć."""
    return frozenset("-".join(klucz_slowa(s) for s in SLOWO.findall(n.lower()))
                     for kanon, aliasy in NARZEDZIA.items() for n in (kanon, *aliasy))


_KLUCZE_NARZEDZI = _klucze_narzedzi()


def _tekstowy(d: Dokument) -> bool:
    return d.wzgledna.lower().endswith(ROZSZERZENIA_TEKSTU)


def _ciagi_slow(tekst: str):
    """Ciągi kolejnych słów (długość >= 3, nie liczby) bez granic zdań; krótkie słowa i liczby też je rozcinają."""
    for odcinek in _GRANICA.split(tekst.lower()):
        ciag: list[str] = []
        for slowo in SLOWO.findall(odcinek):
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
    for ciag in _ciagi_slow(ZNACZNIKI_MASKI.sub(" ", tekst)):
        for dlugosc in range(1, MAKS_NGRAM + 1):
            for i in range(len(ciag) - dlugosc + 1):
                ngram = tuple(ciag[i:i + dlugosc])
                if _stop(ngram[0]) or _stop(ngram[-1]) or \
                        klucz_slowa(ngram[0]) in STOP_POJECIA or klucz_slowa(ngram[-1]) in STOP_POJECIA:
                    continue
                licznik[ngram] += 1
    return licznik


def _tekst_sciezki(wzgledna: str) -> str:
    """Podfoldery i nazwa pliku bez rozszerzenia jako osobne zdania (README pomijamy); myślniki to spacje.

    Folder najwyższego poziomu pomijamy: jest już bytem-grupą, więc jako pojęcie byłby duplikatem."""
    czesci = wzgledna.rsplit(".", 1)[0].split("/")
    if len(czesci) > 1:
        czesci = czesci[1:]
    return ".\n".join(c.replace("-", " ").replace("_", " ") for c in czesci if c.lower() != "readme")


def _klucz_nazwy_pliku(wzgledna: str) -> tuple[str, ...]:
    """Klucz n-gramu z całej nazwy pliku (bez rozszerzenia); README nie ma własnej nazwy."""
    nazwa = wzgledna.rsplit(".", 1)[0].rsplit("/", 1)[-1]
    if nazwa.lower() == "readme":
        return ()
    slowa = SLOWO.findall(nazwa.lower().replace("-", " ").replace("_", " "))
    return tuple(klucz_slowa(s) for s in slowa)


def _podfraza(krotsza: tuple[str, ...], dluzsza: tuple[str, ...]) -> bool:
    n = len(krotsza)
    return any(dluzsza[i:i + n] == krotsza for i in range(len(dluzsza) - n + 1))


def pojecia(dokumenty: list[Dokument],
            na_dokument: int = FRAZY_NA_DOKUMENT) -> dict[str, list[tuple[str, str, float]]]:
    """wzgledna -> [(klucz, nazwa wyświetlana, wynik TF-IDF)], najlepsze pierwsze.

    Klucz to prefiksy słów złączone `-`, więc odmiany ("prognoza", "prognozie") są jednym pojęciem."""
    wynik: dict[str, list[tuple[str, str, float]]] = {
        d.wzgledna: [] for d in dokumenty if not _tekstowy(d)}
    dokumenty = [d for d in dokumenty if _tekstowy(d)]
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
            klucz = tuple(klucz_slowa(s) for s in ngram)
            licznik[klucz] += ile
            formy.setdefault(klucz, Counter())[" ".join(ngram)] += ile
        tf_dok[d.wzgledna] = licznik
        df.update(licznik.keys())

    maks_df = n if n < MALY_KORPUS else MAKS_DF_UDZIAL * n
    min_df = 1 if n < MALY_KORPUS else MIN_DF
    nazwa_klucza = {k: min(f.items(), key=lambda p: (-p[1], p[0]))[0] for k, f in formy.items()}

    for d in dokumenty:
        wlasna = _klucz_nazwy_pliku(d.wzgledna)  # nazwa pliku jest już bytem-dokumentem
        kandydaci = [k for k in tf_dok[d.wzgledna] if min_df <= df[k] <= maks_df and k != wlasna
                     and "-".join(k) not in _KLUCZE_NARZEDZI]  # narzędzie ma własny byt
        # Podfraza o tym samym df co zawierający ją dłuższy n-gram jest tym samym pojęciem
        kandydaci = [k for k in kandydaci if not any(
            len(inny) > len(k) and df[inny] == df[k] and _podfraza(k, inny) for inny in kandydaci)]
        oceny = sorted(((-tf_dok[d.wzgledna][k] * math.log(n / df[k]), "-".join(k), k)
                        for k in kandydaci))
        oceny = [o for o in oceny if o[0] < 0][:na_dokument]  # wynik 0 (df = n) nic nie mówi o dokumencie
        wynik[d.wzgledna] = [(klucz, nazwa_klucza[k], -minus) for minus, klucz, k in oceny]
    return wynik


def _nazwy_narzedzi() -> frozenset[str]:
    return frozenset(n.lower() for kanon, aliasy in NARZEDZIA.items() for n in (kanon, *aliasy))


def nazwy(dokumenty: list[Dokument]) -> dict[str, list[tuple[str, str]]]:
    """wzgledna -> [(slug, nazwa)] dla skrótów wielkimi literami (PSE, KPI) z >= 2 dokumentów."""
    narzedzia = _nazwy_narzedzi()
    w_dokumencie = {
        d.wzgledna: {t for t in _NAZWA.findall(ZNACZNIKI_MASKI.sub(" ", d.tekst))
                     if t not in STOP_NAZWY and t.lower() not in narzedzia} if _tekstowy(d) else set()
        for d in dokumenty}
    df = Counter(t for tokeny in w_dokumencie.values() for t in tokeny)
    return {wzgledna: sorted((slug(t), t) for t in tokeny if df[t] >= 2)
            for wzgledna, tokeny in w_dokumencie.items()}


def wspolwystepowanie(przypisania: dict[str, set[str]], min_wspolnych: int = 2) -> list[Relacja]:
    """Pary bytów (id z prefiksem) występujące razem w >= `min_wspolnych` dokumentach."""
    pary: Counter[tuple[str, str]] = Counter()
    for ids in przypisania.values():
        pary.update(itertools.combinations(sorted(ids), 2))
    mocne = sorted(((-ile, od, do) for (od, do), ile in pary.items() if ile >= min_wspolnych))
    return [Relacja(od, do, "wspolwystepuje", float(-minus)) for minus, od, do in mocne[:MAKS_WSPOL]]
