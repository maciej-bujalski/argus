"""Metryki użycia ARGUS-a: pytania i zadania agenta jako liczby (bez treści) w ~/.argus/metryki.sqlite.

Z tego korzysta widok Dane (GET /api/metryki) i eksport do Power BI (argus.eksport). Treści pytań,
odpowiedzi ani argumentów narzędzi tu nie ma: wystarczą długości, czasy i liczby źródeł.
"""

import os
import sqlite3
import statistics
import threading
from datetime import datetime, timedelta
from pathlib import Path

SCHEMAT = """
CREATE TABLE IF NOT EXISTS pytania(
    id INTEGER PRIMARY KEY, czas REAL NOT NULL, mozg TEXT NOT NULL, czas_s REAL, zrodla INTEGER NOT NULL,
    najlepszy_wynik REAL, blad INTEGER NOT NULL, dlugosc_pytania INTEGER NOT NULL, dlugosc_odpowiedzi INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS zadania(
    id INTEGER PRIMARY KEY, czas REAL NOT NULL, mozg TEXT NOT NULL, czas_s REAL, wynik TEXT NOT NULL,
    liczba_krokow INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS kroki(
    zadanie_id INTEGER NOT NULL REFERENCES zadania(id), nr INTEGER NOT NULL, narzedzie TEXT NOT NULL,
    status TEXT NOT NULL);
"""
DNI_WYKRESU = 30
DNI_KPI = 7


def _percentyl(wartosci: list[float], p: float) -> float | None:
    if not wartosci:
        return None
    if len(wartosci) == 1:
        return wartosci[0]
    return round(statistics.quantiles(wartosci, n=100, method="inclusive")[int(p) - 1], 1)


def _mediana(wartosci: list[float]) -> float | None:
    return round(statistics.median(wartosci), 1) if wartosci else None


class Metryki:
    def __init__(self, plik: Path | str):
        self.plik = plik
        if plik != ":memory:":
            Path(plik).parent.mkdir(parents=True, exist_ok=True)
            if not Path(plik).exists():
                os.close(os.open(plik, os.O_WRONLY | os.O_CREAT, 0o600))
        self._db = sqlite3.connect(str(plik), check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._blokada = threading.Lock()
        with self._blokada:
            self._db.executescript(SCHEMAT)

    def zapisz_pytanie(self, *, czas: float, mozg: str, czas_s: float | None, zrodla: int,
                       najlepszy_wynik: float | None, blad: bool, dlugosc_pytania: int, dlugosc_odpowiedzi: int) -> None:
        with self._blokada, self._db:
            self._db.execute(
                "INSERT INTO pytania(czas, mozg, czas_s, zrodla, najlepszy_wynik, blad, dlugosc_pytania, dlugosc_odpowiedzi)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (czas, mozg, czas_s, zrodla, najlepszy_wynik, int(blad), dlugosc_pytania, dlugosc_odpowiedzi),
            )

    def zapisz_zadanie(self, *, czas: float, mozg: str, czas_s: float | None, wynik: str,
                       kroki: list[tuple[str, str]]) -> None:
        with self._blokada, self._db:
            kursor = self._db.execute(
                "INSERT INTO zadania(czas, mozg, czas_s, wynik, liczba_krokow) VALUES (?, ?, ?, ?, ?)",
                (czas, mozg, czas_s, wynik, len(kroki)),
            )
            self._db.executemany(
                "INSERT INTO kroki(zadanie_id, nr, narzedzie, status) VALUES (?, ?, ?, ?)",
                [(kursor.lastrowid, nr, narzedzie, status) for nr, (narzedzie, status) in enumerate(kroki, start=1)],
            )

    def _wiersze(self, sql: str, *parametry) -> list[sqlite3.Row]:
        with self._blokada:
            return self._db.execute(sql, parametry).fetchall()

    def tabele(self) -> dict[str, list[dict]]:
        """Surowe tabele do eksportu."""
        return {t: [dict(w) for w in self._wiersze(f"SELECT * FROM {t} ORDER BY rowid")]
                for t in ("pytania", "zadania", "kroki")}

    def podsumowanie(self, teraz: float) -> dict:
        """Agregaty dla widoku Dane: KPI z 7 dni, pytania dziennie z 30 dni, mózgi i narzędzia z 30 dni."""
        dzis = datetime.fromtimestamp(teraz).date()
        od_wykresu = datetime.combine(dzis - timedelta(days=DNI_WYKRESU - 1), datetime.min.time()).timestamp()
        od_kpi = datetime.combine(dzis - timedelta(days=DNI_KPI - 1), datetime.min.time()).timestamp()

        pytania = self._wiersze("SELECT * FROM pytania WHERE czas >= ? AND czas <= ?", od_wykresu, teraz)
        w_kpi = [p for p in pytania if p["czas"] >= od_kpi]
        udane = [p for p in w_kpi if not p["blad"]]
        czasy = sorted(p["czas_s"] for p in udane if p["czas_s"] is not None)

        dziennie = {(dzis - timedelta(days=i)).isoformat(): 0 for i in range(DNI_WYKRESU - 1, -1, -1)}
        for p in pytania:
            dziennie[datetime.fromtimestamp(p["czas"]).date().isoformat()] += 1

        mozgi = []
        for mozg in sorted({p["mozg"] for p in pytania}):
            czasy_mozgu = sorted(p["czas_s"] for p in pytania if p["mozg"] == mozg and not p["blad"] and p["czas_s"] is not None)
            mozgi.append({"mozg": mozg, "liczba": sum(p["mozg"] == mozg for p in pytania),
                          "mediana_s": _mediana(czasy_mozgu), "p90_s": _percentyl(czasy_mozgu, 90)})

        zadania = self._wiersze("SELECT * FROM zadania WHERE czas >= ? AND czas <= ?", od_kpi, teraz)
        narzedzia = self._wiersze(
            "SELECT k.narzedzie, COUNT(*) AS liczba, SUM(k.status = 'odmowa') AS odmowy, SUM(k.status = 'blad') AS bledy"
            " FROM kroki k JOIN zadania z ON z.id = k.zadanie_id WHERE z.czas >= ? AND z.czas <= ?"
            " GROUP BY k.narzedzie ORDER BY liczba DESC, k.narzedzie", od_wykresu, teraz)

        return {
            "kpi": {
                "pytania_7d": len(w_kpi),
                "mediana_s": _mediana(czasy),
                "p90_s": _percentyl(czasy, 90),
                "trafienie": (sum(p["zrodla"] > 0 for p in udane) / len(udane)) if udane else None,
                "bledy": len(w_kpi) - len(udane),
                "zadania_7d": len(zadania),
                "zadania_wykonane": (sum(z["wynik"] == "koniec" for z in zadania) / len(zadania)) if zadania else None,
            },
            "pytania_dziennie": [{"data": d, "liczba": n} for d, n in dziennie.items()],
            "mozgi": mozgi,
            "narzedzia": [dict(w) for w in narzedzia],
        }
