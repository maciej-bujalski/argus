"""Byty i relacje wynikające ze struktury plików: grupy, dokumenty, linki i narzędzia."""
import posixpath
import re
from collections import Counter

from argus.graf.model import Byt, Relacja
from argus.graf.slownik import NARZEDZIA
from argus.wiedza.indeks import Dokument
from argus.wiedza.swiat_indeksu import KOLEJNOSC_OBSZAROW
from argus.wiedza.tekst import slug


def _wzorzec_narzedzi() -> tuple[re.Pattern[str], dict[str, str]]:
    """Jedno wyrażenie na wszystkie nazwy; dłuższe pierwsze, a granice słów wykluczają
    dopasowania w środku (SQL w PostgreSQL, Git w GitHub)."""
    alias_na_kanon = {}
    for kanon, aliasy in NARZEDZIA.items():
        for nazwa in (kanon, *aliasy):
            alias_na_kanon[nazwa.lower()] = kanon
    nazwy = sorted(alias_na_kanon, key=lambda n: (-len(n), n))
    wzor = r"(?<!\w)(?:" + "|".join(re.escape(n) for n in nazwy) + r")(?!\w)"
    return re.compile(wzor, re.IGNORECASE), alias_na_kanon


_NARZEDZIA_RE, _ALIAS = _wzorzec_narzedzi()


def znajdz_narzedzia(tekst: str) -> dict[str, int]:
    """Nazwa kanoniczna -> liczba wystąpień (z aliasami) w tekście."""
    licznik = Counter(_ALIAS[m.group(0).lower()] for m in _NARZEDZIA_RE.finditer(tekst))
    return dict(licznik)


_LINK_MD = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
_LINK_WIKI = re.compile(r"\[\[([^\]|#]+)(?:[|#][^\]]*)?\]\]")


def _cele_linkow(tekst: str) -> list[str]:
    cele = [m.group(1) for m in _LINK_MD.finditer(tekst)]
    cele += [m.group(1) for m in _LINK_WIKI.finditer(tekst)]
    return cele


def _klucz(sciezka: str) -> str:
    return posixpath.splitext(sciezka)[0].lower()


def _linki(dokumenty: list[Dokument]) -> set[tuple[str, str]]:
    """Pary (od, do) wzglednych ścieżek. Cel dopasowujemy po nazwie pliku bez rozszerzenia,
    w obrębie folderu dokumentu; linki do nieistniejących plików i do samego siebie pomijamy."""
    po_folderze: dict[str, dict[str, str]] = {}
    for d in dokumenty:
        folder, nazwa = posixpath.split(d.wzgledna)
        po_folderze.setdefault(folder, {}).setdefault(_klucz(nazwa), d.wzgledna)
    pary = set()
    for d in dokumenty:
        folder = posixpath.dirname(d.wzgledna)
        for cel in _cele_linkow(d.tekst):
            if re.match(r"[a-z][a-z0-9+.-]*:", cel, re.IGNORECASE) or cel.startswith("#"):
                continue  # adres zewnętrzny (http:, mailto:) albo kotwica w tym samym pliku
            cel = cel.split("#")[0].replace("\\", "/")
            sciezka = posixpath.normpath(posixpath.join(folder, cel))
            znaleziony = po_folderze.get(posixpath.dirname(sciezka), {}).get(
                _klucz(posixpath.basename(sciezka)))
            if znaleziony and znaleziony != d.wzgledna:
                pary.add((d.wzgledna, znaleziony))
    return pary


def najczestszy_obszar(obszary: list[str]) -> str:
    licznik = Counter(obszary)
    return max(KOLEJNOSC_OBSZAROW[::-1], key=lambda o: (licznik.get(o, 0), -KOLEJNOSC_OBSZAROW.index(o)))


def byty_struktury(dokumenty: list[Dokument],
                   grupy: list[tuple[str, str, str]]) -> tuple[list[Byt], list[Relacja]]:
    """Grupy, dokumenty i narzędzia wraz z relacjami zawiera, odwoluje_sie i uzywa.

    `grupy` to (prefiks, nazwa, obszar); dokument trafia do grupy o najdłuższym pasującym prefiksie.
    """
    prefiksy = sorted(grupy, key=lambda g: -len(g[0]))
    liczba_w_grupie: Counter[str] = Counter()
    relacje: list[Relacja] = []
    byty_dok: list[Byt] = []
    for d in dokumenty:
        byty_dok.append(Byt(f"d:{d.wzgledna}", posixpath.basename(d.wzgledna), "dokument",
                            d.obszar, d.fragmenty))
        grupa = next((g for g in prefiksy if d.wzgledna.startswith(g[0])), None)
        if grupa:
            liczba_w_grupie[grupa[0]] += 1
            relacje.append(Relacja(f"g:{grupa[0]}", f"d:{d.wzgledna}", "zawiera"))
    byty = [Byt(f"g:{p}", nazwa, "grupa", obszar, liczba_w_grupie[p]) for p, nazwa, obszar in grupy]
    byty += byty_dok

    uzycia: dict[str, list[tuple[Dokument, int]]] = {}
    for d in dokumenty:
        for nazwa, n in znajdz_narzedzia(d.tekst).items():
            uzycia.setdefault(nazwa, []).append((d, n))
    uzyte_id: set[str] = set()
    for nazwa in sorted(uzycia):
        id_ = f"n:{slug(nazwa)}"
        if id_ in uzyte_id:
            continue
        uzyte_id.add(id_)
        trafienia = uzycia[nazwa]
        byty.append(Byt(id_, nazwa, "narzedzie",
                        najczestszy_obszar([d.obszar for d, _ in trafienia]), len(trafienia)))
        relacje += [Relacja(f"d:{d.wzgledna}", id_, "uzywa", float(n)) for d, n in trafienia]

    relacje += [Relacja(f"d:{od}", f"d:{do}", "odwoluje_sie") for od, do in sorted(_linki(dokumenty))]
    return byty, relacje
