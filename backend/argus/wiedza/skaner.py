"""Skaner folderów: lista plików do zaindeksowania (bez sekretów i śmieci)."""
import os
import re
from dataclasses import dataclass
from fnmatch import fnmatchcase
from functools import lru_cache
from pathlib import Path
from stat import S_ISLNK
from typing import Iterator

from argus.swiat import Obszar
from argus.wiedza.ustawienia import WYKLUCZENIA_DOMYSLNE, FolderSwiata, Ustawienia

ROZSZERZENIA = {
    ".md", ".txt", ".pdf", ".docx", ".py", ".sql", ".ts", ".tsx",
    ".js", ".toml", ".yaml", ".yml", ".json", ".ipynb",
}
MAKS_ROZMIAR = 5 * 1024 * 1024  # 5 MB


@dataclass
class Pominiete:
    """Pliki o znanym rozszerzeniu, których skaner nie wziął z powodów innych niż wykluczenia.

    Dowiązania symboliczne pomijamy po cichu (to świadoma decyzja o prywatności).
    """
    duze: int = 0         # powyżej MAKS_ROZMIAR
    bez_dostepu: int = 0  # brak uprawnień (plik albo katalog) lub plik zniknął w trakcie skanu


@dataclass(frozen=True)
class Plik:
    sciezka: Path
    wzgledna: str  # z prefiksem nazwy folderu, separator "/"
    obszar: Obszar
    rozmiar: int
    mtime: float


@lru_cache(maxsize=None)
def _regex_wzorca(wzorzec: str) -> re.Pattern[str]:
    """Zamienia glob ze znakami `**`, `*`, `?` na wyrażenie regularne (całej ścieżki)."""
    wynik = []
    i = 0
    while i < len(wzorzec):
        if wzorzec.startswith("**/", i):
            wynik.append("(?:.*/)?")  # zero lub więcej katalogów
            i += 3
        elif wzorzec.startswith("**", i):
            wynik.append(".*")
            i += 2
        elif wzorzec[i] == "*":
            wynik.append("[^/]*")
            i += 1
        elif wzorzec[i] == "?":
            wynik.append("[^/]")
            i += 1
        else:
            wynik.append(re.escape(wzorzec[i]))
            i += 1
    return re.compile("".join(wynik) + r"\Z")


def _wykluczony(wzgledna: str, wzorce: tuple[str, ...], prefiks: str = "") -> bool:
    """Dopasowanie bez rozróżniania wielkości liter.

    Wzorzec bez "/" pasuje do dowolnego składnika ścieżki; zakończony "/" oznacza katalog
    (jak bez niego). Wzorzec ze "/" pasuje do ścieżki względem folderu albo z jego nazwą.
    Wzorzec zaczynający się od "/" jest zakotwiczony w korzeniu folderu (pasuje do ścieżki
    od początku, albo do jej katalogu nadrzędnego), więc "/praca" nie dotyczy "x/praca".
    """
    pelna = f"{prefiks}/{wzgledna}".lower() if prefiks else wzgledna.lower()
    rel = wzgledna.lower()
    skladniki = rel.split("/")
    for wzorzec in wzorce:
        w = wzorzec.lower().rstrip("/")
        if w.startswith("/"):
            rx = _regex_wzorca(w.lstrip("/"))
            if any(rx.match("/".join(skladniki[:i])) for i in range(1, len(skladniki) + 1)):
                return True
        elif "/" in w:
            rx = _regex_wzorca(w)
            if rx.match(rel) or rx.match(pelna):
                return True
        elif any(fnmatchcase(s, w) for s in skladniki):
            return True
    return False


def _pliki_folderu(folder: FolderSwiata, wzorce: tuple[str, ...], pominiete: Pominiete) -> Iterator[Plik]:
    korzen = folder.sciezka.resolve()
    if not korzen.is_dir():
        return

    def blad_katalogu(_: OSError) -> None:
        pominiete.bez_dostepu += 1

    for katalog, podkatalogi, nazwy in os.walk(korzen, onerror=blad_katalogu):
        # Dowiązania symboliczne (pliki i katalogi) pomijamy w całości: mogłyby
        # obejść wykluczenia (notatka.md -> .env). Przycinamy też wykluczone katalogi.
        podkatalogi[:] = sorted(
            d for d in podkatalogi
            if not (Path(katalog) / d).is_symlink()
            and not _wykluczony(
                (Path(katalog) / d).relative_to(korzen).as_posix(), wzorce, korzen.name)
        )
        for nazwa in sorted(nazwy):
            sciezka = Path(katalog) / nazwa
            rel = sciezka.relative_to(korzen).as_posix()
            if sciezka.suffix.lower() not in ROZSZERZENIA or _wykluczony(rel, wzorce, korzen.name):
                continue
            try:
                stat = os.lstat(sciezka)  # lstat: nie podążamy za dowiązaniem
            except OSError:
                pominiete.bez_dostepu += 1  # plik zniknął lub brak dostępu
                continue
            if S_ISLNK(stat.st_mode):
                continue
            if stat.st_size > MAKS_ROZMIAR:
                pominiete.duze += 1
                continue
            yield Plik(
                sciezka=sciezka,
                wzgledna=f"{korzen.name}/{rel}",
                obszar=folder.obszar,
                rozmiar=stat.st_size,
                mtime=stat.st_mtime,
            )


def skanuj(ustawienia: Ustawienia, pominiete: Pominiete | None = None) -> Iterator[Plik]:
    """Pliki ze wszystkich folderów świata, posortowane po ścieżce względnej.

    Opcjonalny `pominiete` dostaje liczniki plików pominiętych z powodu rozmiaru lub braku dostępu
    (pełne po wyczerpaniu iteratora).
    """
    wzorce = WYKLUCZENIA_DOMYSLNE + ustawienia.wykluczenia
    pominiete = pominiete if pominiete is not None else Pominiete()
    pliki = [p for f in ustawienia.foldery for p in _pliki_folderu(f, wzorce, pominiete)]
    yield from sorted(pliki, key=lambda p: p.wzgledna)
