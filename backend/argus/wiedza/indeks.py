"""Indeks wiedzy w SQLite: fragmenty, wektory (BLOB float32) i pełnotekstowy FTS5. Przyrostowy."""
import hashlib
import sqlite3
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

import numpy as np

from argus.wiedza.ekstrakcja import BladEkstrakcji, wyciagnij_tekst
from argus.wiedza.embeddingi import Embedder
from argus.wiedza.filtr import WERSJA_FILTRA, maskuj_wrazliwe
from argus.wiedza.fragmenty import podziel
from argus.wiedza.skaner import Plik

PARTIA = 64
_KOD = {".py", ".sql", ".ts", ".tsx", ".js", ".toml", ".yaml", ".yml", ".json"}

_L = str.maketrans("łŁ", "lL")


def _bez_l(tekst: str) -> str:
    """FTS5 (unicode61) nie sprowadza ł do l, a zapytania są pisane bez ogonków; indeksujemy wersję bez ł."""
    return tekst.translate(_L)


MAKS_ZAKLADKA = 200  # zakładka w indeksie to zwykle 100 znaków; zostawiamy zapas
MIN_ZAKLADKA = 4     # krótszego wspólnego kawałka nie uznajemy za zakładkę


def _sklej(poprzedni: str, nastepny: str) -> str:
    """Dokleja następny fragment jako nowy akapit (separator "\\n\\n").

    Fragment zaczyna się od zakładki (końcówka poprzedniego) i spacji; zakładkę wycinamy.
    Rozpoznajemy ją tylko, gdy jest końcówką poprzedniego fragmentu i kończy się granicą słowa
    w następnym, co przy MIN_ZAKLADKA znaków prawie wyklucza przypadkowe dopasowania. Krótsza
    zakładka zostaje w tekście (kilka powtórzonych znaków lepsze niż ucięte słowo).
    Oryginalnego separatora nie znamy, więc zawsze stawiamy przerwę akapitu.
    """
    for dl in range(min(MAKS_ZAKLADKA, len(poprzedni), len(nastepny)), MIN_ZAKLADKA - 1, -1):
        if (dl == len(nastepny) or nastepny[dl].isspace()) and poprzedni.endswith(nastepny[:dl]):
            nastepny = nastepny[dl:].lstrip()
            break
    return f"{poprzedni}\n\n{nastepny}" if nastepny else poprzedni


def _sklej_fragmenty(fragmenty: list[str]) -> str:
    wynik = ""
    for tekst in fragmenty:
        wynik = _sklej(wynik, tekst) if wynik else tekst
    return wynik


_SCHEMAT = """
CREATE TABLE IF NOT EXISTS pliki(
    id INTEGER PRIMARY KEY, wzgledna TEXT UNIQUE NOT NULL, obszar TEXT NOT NULL,
    sha256 TEXT NOT NULL, rozmiar INTEGER NOT NULL, mtime REAL NOT NULL);
CREATE TABLE IF NOT EXISTS fragmenty(
    id INTEGER PRIMARY KEY, plik_id INTEGER NOT NULL REFERENCES pliki(id) ON DELETE CASCADE,
    nr INTEGER NOT NULL, naglowek TEXT NOT NULL, tekst TEXT NOT NULL, wektor BLOB NOT NULL);
CREATE INDEX IF NOT EXISTS fragmenty_plik ON fragmenty(plik_id);
CREATE VIRTUAL TABLE IF NOT EXISTS fragmenty_fts USING fts5(
    tekst, naglowek, tokenize="unicode61 remove_diacritics 2");
CREATE TABLE IF NOT EXISTS meta(klucz TEXT PRIMARY KEY, wartosc TEXT NOT NULL);
"""


@dataclass(frozen=True)
class Dokument:
    """Plik z indeksu: tekst (zamaskowany) sklejony z fragmentów i liczba fragmentów."""
    wzgledna: str
    obszar: str
    tekst: str
    fragmenty: int


@dataclass
class StatystykaIndeksacji:
    nowe: int = 0
    zmienione: int = 0
    usuniete: int = 0
    bez_zmian: int = 0
    bledy: list[str] = field(default_factory=list)
    fragmenty: int = 0
    maski: dict[str, int] = field(default_factory=dict)


class Indeks:
    def __init__(self, sciezka: Path | str) -> None:
        self._polacz = sqlite3.connect(str(sciezka), check_same_thread=False)
        self._blokada = threading.RLock()
        self._cache: tuple[np.ndarray, list[int]] | None = None
        if str(sciezka) != ":memory:":
            self._polacz.execute("PRAGMA journal_mode=WAL")
        self._polacz.execute("PRAGMA foreign_keys=ON")
        self._polacz.executescript(_SCHEMAT)

    def zamknij(self) -> None:
        with self._blokada:
            self._polacz.close()

    # --- meta ---
    def _meta(self, klucz: str) -> str | None:
        r = self._polacz.execute("SELECT wartosc FROM meta WHERE klucz=?", (klucz,)).fetchone()
        return r[0] if r else None

    def _ustaw_meta(self, **wartosci: object) -> None:
        for k, v in wartosci.items():
            self._polacz.execute(
                "INSERT INTO meta VALUES(?,?) ON CONFLICT(klucz) DO UPDATE SET wartosc=excluded.wartosc",
                (k, str(v)))

    # --- zapis ---
    def _usun_plik(self, plik_id: int) -> None:
        self._polacz.execute(
            "DELETE FROM fragmenty_fts WHERE rowid IN (SELECT id FROM fragmenty WHERE plik_id=?)",
            (plik_id,))
        self._polacz.execute("DELETE FROM fragmenty WHERE plik_id=?", (plik_id,))

    def _wyczysc_i_ustaw_meta(self, embedder: Embedder, rozmiar: int) -> None:
        """Czyści indeks i zapisuje nową konfigurację w jednej transakcji (spójny stan po przerwaniu)."""
        with self._polacz:
            self._polacz.execute("DELETE FROM fragmenty_fts")
            self._polacz.execute("DELETE FROM fragmenty")
            self._polacz.execute("DELETE FROM pliki")
            self._ustaw_meta(embedder=embedder.nazwa, wymiar=embedder.wymiar, rozmiar_fragmentu=rozmiar,
                             wersja_filtra=WERSJA_FILTRA)

    def _zakoduj(self, embedder: Embedder, teksty: list[str]) -> np.ndarray:
        czesci = [embedder.zakoduj(teksty[i:i + PARTIA], "dokument")
                  for i in range(0, len(teksty), PARTIA)]
        if not czesci:
            return np.zeros((0, embedder.wymiar), dtype=np.float32)
        return np.concatenate(czesci).astype(np.float32)

    def zindeksuj(self, pliki: Iterable[Plik], embedder: Embedder,
                  rozmiar: int = 800, zakladka: int = 100) -> StatystykaIndeksacji:
        with self._blokada:
            return self._zindeksuj(list(pliki), embedder, rozmiar, zakladka)

    def _zindeksuj(self, pliki: list[Plik], embedder: Embedder,
                   rozmiar: int, zakladka: int) -> StatystykaIndeksacji:
        stat = StatystykaIndeksacji()
        konfiguracja = (embedder.nazwa, str(embedder.wymiar), str(rozmiar), str(WERSJA_FILTRA))
        if konfiguracja != (self._meta("embedder"), self._meta("wymiar"),
                            self._meta("rozmiar_fragmentu"), self._meta("wersja_filtra")):
            self._wyczysc_i_ustaw_meta(embedder, rozmiar)
            self._cache = None
        istniejace = {w: (i, s) for i, w, s in self._polacz.execute(
            "SELECT id, wzgledna, sha256 FROM pliki")}
        obecne = {p.wzgledna for p in pliki}

        for plik in pliki:
            try:
                dane = plik.sciezka.read_bytes()
            except OSError as blad:
                stat.bledy.append(f"{plik.wzgledna}: {blad}")
                self._zapomnij(istniejace, plik.wzgledna, stat)
                continue
            sha = hashlib.sha256(dane).hexdigest()
            stary = istniejace.get(plik.wzgledna)
            if stary and stary[1] == sha:
                with self._polacz:  # sha decyduje, ale metadane trzymamy aktualne
                    self._polacz.execute(
                        "UPDATE pliki SET obszar=?, rozmiar=?, mtime=? WHERE id=? "
                        "AND (obszar IS NOT ? OR rozmiar IS NOT ? OR mtime IS NOT ?)",
                        (plik.obszar, plik.rozmiar, plik.mtime, stary[0],
                         plik.obszar, plik.rozmiar, plik.mtime))
                stat.bez_zmian += 1
                continue
            try:
                tekst = wyciagnij_tekst(plik.sciezka)
            except BladEkstrakcji as blad:
                stat.bledy.append(str(blad))
                self._zapomnij(istniejace, plik.wzgledna, stat)
                continue
            tekst, maski = maskuj_wrazliwe(tekst)
            kod = plik.sciezka.suffix.lower() in _KOD
            frag = podziel(tekst, rozmiar, zakladka, naglowki=not kod) if tekst.strip() else []
            wektory = self._zakoduj(embedder, [f.tekst for f in frag])
            with self._polacz:  # jedna transakcja na plik
                if stary:
                    self._usun_plik(stary[0])
                    self._polacz.execute(
                        "UPDATE pliki SET obszar=?, sha256=?, rozmiar=?, mtime=? WHERE id=?",
                        (plik.obszar, sha, plik.rozmiar, plik.mtime, stary[0]))
                    plik_id = stary[0]
                else:
                    plik_id = self._polacz.execute(
                        "INSERT INTO pliki(wzgledna, obszar, sha256, rozmiar, mtime) VALUES(?,?,?,?,?)",
                        (plik.wzgledna, plik.obszar, sha, plik.rozmiar, plik.mtime)).lastrowid
                for f, w in zip(frag, wektory):
                    fid = self._polacz.execute(
                        "INSERT INTO fragmenty(plik_id, nr, naglowek, tekst, wektor) VALUES(?,?,?,?,?)",
                        (plik_id, f.nr, f.naglowek, f.tekst, w.astype(np.float32).tobytes())).lastrowid
                    self._polacz.execute(
                        "INSERT INTO fragmenty_fts(rowid, tekst, naglowek) VALUES(?,?,?)",
                        (fid, _bez_l(f.tekst), _bez_l(f.naglowek)))
            self._cache = None
            if stary:
                stat.zmienione += 1
            else:
                stat.nowe += 1
            stat.fragmenty += len(frag)
            for k, v in maski.items():
                stat.maski[k] = stat.maski.get(k, 0) + v

        for wzgledna in list(istniejace):
            if wzgledna not in obecne:
                self._zapomnij(istniejace, wzgledna, stat)
        return stat

    def _zapomnij(self, istniejace: dict[str, tuple[int, str]], wzgledna: str,
                  stat: StatystykaIndeksacji) -> None:
        """Usuwa plik z indeksu (fragmenty i wiersz), jeśli w nim był.

        Dotyczy plików zniknętych ze skanu i takich, których nie da się już odczytać:
        stary tekst, który ktoś mógł właśnie usunąć z dokumentu, nie może być dalej serwowany.
        """
        stary = istniejace.pop(wzgledna, None)
        if stary is None:
            return
        with self._polacz:
            self._usun_plik(stary[0])
            self._polacz.execute("DELETE FROM pliki WHERE id=?", (stary[0],))
        stat.usuniete += 1
        self._cache = None

    # --- odczyt ---
    def wektory(self) -> tuple[np.ndarray, list[int]]:
        with self._blokada:
            if self._cache is None:
                wiersze = self._polacz.execute("SELECT id, wektor FROM fragmenty ORDER BY id").fetchall()
                wymiar = int(self._meta("wymiar") or 256)
                if wiersze:
                    macierz = np.stack([np.frombuffer(w, dtype=np.float32) for _, w in wiersze])
                else:
                    macierz = np.zeros((0, wymiar), dtype=np.float32)
                macierz.flags.writeable = False
                self._cache = (macierz, [i for i, _ in wiersze])
            return self._cache

    def wektory_plikow(self) -> tuple[list[str], np.ndarray]:
        """(wzgledna posortowane, macierz): znormalizowana średnia wektorów fragmentów każdego pliku."""
        with self._blokada:
            wiersze = self._polacz.execute(
                "SELECT p.wzgledna, f.wektor FROM pliki p JOIN fragmenty f ON f.plik_id=p.id "
                "ORDER BY p.wzgledna, f.nr").fetchall()
            wymiar = int(self._meta("wymiar") or 256)
        wektory: dict[str, list[np.ndarray]] = {}
        for wzgledna, blob in wiersze:
            wektory.setdefault(wzgledna, []).append(np.frombuffer(blob, dtype=np.float32))
        if not wektory:
            return [], np.zeros((0, wymiar), dtype=np.float32)
        srednie = np.stack([np.mean(v, axis=0) for v in wektory.values()]).astype(np.float32)
        normy = np.linalg.norm(srednie, axis=1, keepdims=True)
        return list(wektory), srednie / np.where(normy > 0, normy, 1.0)

    def fragment(self, id: int) -> dict:
        with self._blokada:
            r = self._polacz.execute(
                "SELECT f.id, p.wzgledna, p.obszar, f.nr, f.naglowek, f.tekst FROM fragmenty f "
                "JOIN pliki p ON p.id=f.plik_id WHERE f.id=?", (id,)).fetchone()
        if r is None:
            raise KeyError(id)
        return dict(zip(("id", "wzgledna", "obszar", "nr", "naglowek", "tekst"), r))

    def szukaj_fts(self, zapytanie: str, limit: int) -> list[tuple[int, float]]:
        """Pełnotekstowo (BM25): lista (id fragmentu, wynik), najlepsze pierwsze.

        Zapytanie musi być już bezpiecznym wyrażeniem FTS5 (patrz szukaj.zapytanie_fts).
        bm25() w SQLite jest tym lepsze, im mniejsze, więc wynik to jego przeciwieństwo.
        """
        if not zapytanie:
            return []
        with self._blokada:
            wiersze = self._polacz.execute(
                "SELECT rowid, -bm25(fragmenty_fts) FROM fragmenty_fts WHERE fragmenty_fts MATCH ? "
                "ORDER BY bm25(fragmenty_fts) LIMIT ?", (zapytanie, limit)).fetchall()
        return [(int(i), float(w)) for i, w in wiersze]

    def _liczba(self, tabela: str) -> int:
        with self._blokada:
            return self._polacz.execute(f"SELECT COUNT(*) FROM {tabela}").fetchone()[0]

    def liczba_plikow(self) -> int:
        return self._liczba("pliki")

    def liczba_fragmentow(self) -> int:
        return self._liczba("fragmenty")

    def pliki_wg_obszaru(self) -> dict[str, list[str]]:
        with self._blokada:
            wiersze = self._polacz.execute(
                "SELECT obszar, wzgledna FROM pliki ORDER BY obszar, wzgledna").fetchall()
        wynik: dict[str, list[str]] = {}
        for obszar, wzgledna in wiersze:
            wynik.setdefault(obszar, []).append(wzgledna)
        return wynik

    def pliki_statystyki(self) -> list[tuple[str, str, int, float]]:
        """(wzgledna, obszar, liczba fragmentów, mtime) dla każdego pliku, po ścieżce."""
        with self._blokada:
            return self._polacz.execute(
                "SELECT p.wzgledna, p.obszar, COUNT(f.id), p.mtime FROM pliki p "
                "LEFT JOIN fragmenty f ON f.plik_id=p.id GROUP BY p.id ORDER BY p.wzgledna").fetchall()

    def tekst_pliku(self, wzgledna: str) -> str | None:
        """Tekst pliku z indeksu (już zamaskowany), albo None, gdy pliku nie ma w indeksie.

        Szuka wyłącznie po dokładnym kluczu `wzgledna` w bazie i nie dotyka dysku.
        Kolejne fragmenty nachodzą na siebie (zakładka), więc wspólny kawałek wycinamy.
        """
        with self._blokada:
            wiersze = self._polacz.execute(
                "SELECT f.tekst FROM fragmenty f JOIN pliki p ON p.id=f.plik_id "
                "WHERE p.wzgledna=? ORDER BY f.nr", (wzgledna,)).fetchall()
            istnieje = wiersze or self._polacz.execute(
                "SELECT 1 FROM pliki WHERE wzgledna=?", (wzgledna,)).fetchone()
        if not istnieje:
            return None
        return _sklej_fragmenty([t for (t,) in wiersze])

    def dokumenty(self) -> list[Dokument]:
        """Wszystkie pliki z indeksu (po ścieżce) z tekstem sklejonym tak jak w `tekst_pliku`."""
        with self._blokada:
            wiersze = self._polacz.execute(
                "SELECT p.wzgledna, p.obszar, f.tekst FROM pliki p "
                "LEFT JOIN fragmenty f ON f.plik_id=p.id ORDER BY p.wzgledna, f.nr").fetchall()
        teksty: dict[tuple[str, str], list[str]] = {}
        for wzgledna, obszar, tekst in wiersze:
            czesci = teksty.setdefault((wzgledna, obszar), [])
            if tekst is not None:
                czesci.append(tekst)
        return [Dokument(w, o, _sklej_fragmenty(c), len(c)) for (w, o), c in teksty.items()]

    def mtime_plikow(self) -> list[float]:
        with self._blokada:
            return [m for (m,) in self._polacz.execute("SELECT mtime FROM pliki")]

    def _fts_liczba(self, slowo: str) -> int:
        """Ile fragmentów w FTS zawiera słowo (do testów i diagnostyki)."""
        with self._blokada:
            return self._polacz.execute(
                "SELECT COUNT(*) FROM fragmenty_fts WHERE fragmenty_fts MATCH ?",
                (f'"{slowo}"',)).fetchone()[0]
