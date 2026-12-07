"""Skaner folderów: lista plików do zaindeksowania (bez sekretów i śmieci)."""
import os
import re
from dataclasses import dataclass
from fnmatch import fnmatch
from functools import lru_cache
from pathlib import Path
from typing import Iterator

from argus.swiat import Obszar
from argus.wiedza.ustawienia import WYKLUCZENIA_DOMYSLNE, FolderSwiata, Ustawienia

ROZSZERZENIA = {
    ".md", ".txt", ".pdf", ".docx", ".py", ".sql", ".ts", ".tsx",
    ".js", ".toml", ".yaml", ".yml", ".json", ".ipynb",
}
MAKS_ROZMIAR = 5 * 1024 * 1024  # 5 MB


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


def _wykluczony(wzgledna: str, wzorce: tuple[str, ...]) -> bool:
    """Wzorzec bez "/" pasuje do dowolnego składnika ścieżki, ze "/" do całej ścieżki."""
    skladniki = wzgledna.split("/")
    for wzorzec in wzorce:
        if "/" in wzorzec:
            if _regex_wzorca(wzorzec).match(wzgledna):
                return True
        elif any(fnmatch(s, wzorzec) for s in skladniki):
            return True
    return False


def _pliki_folderu(folder: FolderSwiata, wzorce: tuple[str, ...]) -> Iterator[Plik]:
    korzen = folder.sciezka.resolve()
    if not korzen.is_dir():
        return
    for katalog, podkatalogi, nazwy in os.walk(korzen):
        # Rzeczywiste wejście do podkatalogów przycinamy od razu (szybciej, bez sekretów).
        podkatalogi[:] = sorted(
            d for d in podkatalogi
            if not _wykluczony(
                (Path(katalog) / d).relative_to(korzen).as_posix(), wzorce)
        )
        for nazwa in sorted(nazwy):
            sciezka = Path(katalog) / nazwa
            rel = sciezka.relative_to(korzen).as_posix()
            if sciezka.suffix.lower() not in ROZSZERZENIA or _wykluczony(rel, wzorce):
                continue
            rozwiazana = sciezka.resolve()
            if not rozwiazana.is_relative_to(korzen) or not rozwiazana.is_file():
                continue  # dowiązanie wychodzące poza folder
            stat = rozwiazana.stat()
            if stat.st_size > MAKS_ROZMIAR:
                continue
            yield Plik(
                sciezka=sciezka,
                wzgledna=f"{korzen.name}/{rel}",
                obszar=folder.obszar,
                rozmiar=stat.st_size,
                mtime=stat.st_mtime,
            )


def skanuj(ustawienia: Ustawienia) -> Iterator[Plik]:
    """Pliki ze wszystkich folderów świata, posortowane po ścieżce względnej."""
    wzorce = WYKLUCZENIA_DOMYSLNE + ustawienia.wykluczenia
    pliki = [p for f in ustawienia.foldery for p in _pliki_folderu(f, wzorce)]
    yield from sorted(pliki, key=lambda p: p.wzgledna)
