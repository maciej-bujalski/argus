"""Mózg ARGUS-a: model językowy wywoływany przez Claude Code CLI (subskrypcja, bez klucza API).

Mózg ma dwie metody: strumien(tekst), która oddaje odpowiedź kawałek po kawałku,
i reset(). Dzięki temu później można go podmienić na model lokalny albo własny
bez zmian w reszcie aplikacji.
"""

import json
import queue
import subprocess
import threading
import time
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path
from typing import Protocol

from argus.osobowosc import zbuduj_instrukcje

LIMIT_CZASU_S = 120


class BladMozgu(Exception):
    """Model nie odpowiedział albo zwrócił błąd."""


class Mozg(Protocol):
    def strumien(self, tekst: str) -> Iterator[str]: ...

    def reset(self) -> None: ...

    def przerwij(self) -> None:
        """Przerywa trwające strumieniowanie (bezpieczne z innego wątku, bez efektu, gdy nic nie trwa)."""
        ...


def _popen_linie(
    polecenie: list[str],
    katalog: Path,
    limit_s: float = LIMIT_CZASU_S,
    po_starcie: Callable[[subprocess.Popen], None] | None = None,
) -> Iterator[str]:
    """Uruchamia program i oddaje linie jego wyjścia na bieżąco.

    Niezerowy kod wyjścia to błąd z końcówką stderr (nawet gdy CLI zdążył wypisać
    linię init). Proces jest zabijany, gdy przez limit_s nie przyjdzie nowa linia albo gdy
    odbiorca przestanie czytać (zamknięcie generatora).
    """
    proces = subprocess.Popen(
        polecenie,
        cwd=katalog,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    )
    if po_starcie:
        po_starcie(proces)
    linie: queue.Queue[str | None] = queue.Queue()
    bledy: list[str] = []

    def czytaj_stdout():
        for linia in proces.stdout:
            linie.put(linia)
        linie.put(None)

    def czytaj_stderr():
        # Opróżnianie stderr zapobiega zawieszeniu procesu na pełnym buforze
        for linia in proces.stderr:
            bledy.append(linia)

    watek_err = threading.Thread(target=czytaj_stderr, daemon=True)
    threading.Thread(target=czytaj_stdout, daemon=True).start()
    watek_err.start()

    try:
        while True:
            try:
                linia = linie.get(timeout=limit_s)
            except queue.Empty:
                raise BladMozgu("Model nie odpowiedział na czas.") from None
            if linia is None:
                break
            yield linia
        proces.wait()
        if proces.returncode != 0:
            watek_err.join(timeout=1)
            koniec = "".join(bledy)[-500:].strip() or f"kod wyjścia {proces.returncode}"
            raise BladMozgu(f"Model zakończył pracę błędem: {koniec}")
    finally:
        if proces.poll() is None:
            proces.terminate()
            try:
                proces.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proces.kill()
                proces.wait()
        proces.stdout.close()
        proces.stderr.close()


class MozgClaude:
    def __init__(
        self,
        model: str = "sonnet",
        katalog: Path = Path.home() / ".argus",
        uruchom_strumien: Callable[[list[str], Path], Iterable[str]] | None = None,
        wlasciciel: str = "użytkownika",
    ):
        self.model = model
        self.wlasciciel = wlasciciel
        self.katalog = Path(katalog)
        self.uruchom_strumien = uruchom_strumien or self._uruchom
        self.sesja: str | None = None
        # Uchwyt do działającego procesu, żeby przerwij() mogło go zabić z innego wątku
        self._blokada = threading.Lock()
        self._proces: subprocess.Popen | None = None
        self._przerwano = threading.Event()

    def _uruchom(self, polecenie: list[str], katalog: Path) -> Iterator[str]:
        return _popen_linie(polecenie, katalog, po_starcie=self._zapamietaj_proces)

    def _zapamietaj_proces(self, proces: subprocess.Popen) -> None:
        with self._blokada:
            self._proces = proces
            if self._przerwano.is_set():
                proces.terminate()  # przerwij() przyszło, zanim proces wystartował

    def przerwij(self) -> None:
        with self._blokada:
            self._przerwano.set()
            if self._proces is not None and self._proces.poll() is None:
                self._proces.terminate()

    def zbuduj_polecenie(self, tekst: str) -> list[str]:
        polecenie = [
            "claude", "-p",
            "--output-format", "stream-json",
            "--verbose",
            "--include-partial-messages",
            "--model", self.model,
            "--system-prompt", zbuduj_instrukcje(self.wlasciciel),
            # Argus tylko rozmawia: bez narzędzi, wtyczek i ustawień projektów
            "--tools", "",
            "--strict-mcp-config",
            "--setting-sources", "",
        ]
        if self.sesja:
            polecenie += ["--resume", self.sesja]
        # "--" kończy opcje: tekst zaczynający się od "-" nie może być wzięty za opcję CLI
        return polecenie + ["--", tekst]

    def strumien(self, tekst: str) -> Iterator[str]:
        # Osobny katalog roboczy, żeby model nie wczytywał plików CLAUDE.md z projektów
        self.katalog.mkdir(parents=True, exist_ok=True)
        oddano = False
        self._przerwano.clear()
        try:
            for linia in self.uruchom_strumien(self.zbuduj_polecenie(tekst), self.katalog):
                try:
                    dane = json.loads(linia)
                except json.JSONDecodeError:
                    continue
                if not isinstance(dane, dict):
                    continue

                if dane.get("type") == "stream_event":
                    zdarzenie = dane.get("event") or {}
                    delta = zdarzenie.get("delta") or {}
                    if (
                        zdarzenie.get("type") == "content_block_delta"
                        and delta.get("type") == "text_delta"
                        and delta.get("text")
                    ):
                        oddano = True
                        yield delta["text"]
                elif dane.get("type") == "result":
                    if dane.get("is_error"):
                        raise BladMozgu(str(dane.get("result") or "Nieznany błąd modelu."))
                    if self._przerwano.is_set():
                        return  # przerwany bieg nie rusza sesji
                    if not oddano and (dane.get("result") or "").strip():
                        # Awaryjnie: brak fragmentów, ale jest gotowa odpowiedź
                        oddano = True
                        yield dane["result"].strip()
                    self.sesja = dane.get("session_id", self.sesja)
        except FileNotFoundError as e:
            raise BladMozgu(f"Nie udało się uruchomić modelu: {e}") from e
        except BladMozgu:
            if self._przerwano.is_set():
                return  # zabity przez przerwij(): to nie jest błąd modelu
            raise
        finally:
            with self._blokada:
                self._proces = None
        if self._przerwano.is_set():
            return
        if not oddano:
            raise BladMozgu("Model nie zwrócił żadnej odpowiedzi.")

    def reset(self) -> None:
        self.sesja = None


ODPOWIEDZI_ATRAPY = [
    "Do usług, sir. Wszystkie systemy działają w normie.",
    "Przyjąłem. Zajmuję się tym od razu.",
    "Gotowe. Czy mogę w czymś jeszcze pomóc?",
]


class MozgAtrapa:
    """Udaje model: oddaje kolejne odpowiedzi słowo po słowie. Do testów e2e i pracy offline."""

    def __init__(self, odpowiedzi: list[str] | None = None, opoznienie_s: float = 0.03):
        self.odpowiedzi = list(odpowiedzi) if odpowiedzi else list(ODPOWIEDZI_ATRAPY)
        self.opoznienie_s = opoznienie_s
        self.numer = 0
        self._przerwano = threading.Event()

    def strumien(self, tekst: str) -> Iterator[str]:
        odpowiedz = self.odpowiedzi[self.numer % len(self.odpowiedzi)]
        self.numer += 1
        self._przerwano.clear()
        if "Fragmenty z mojego świata:" in tekst:
            odpowiedz += " [1]"  # jak model z kontekstem: odpowiedź powołuje się na źródło
        slowa = odpowiedz.split(" ")
        for i, slowo in enumerate(slowa):
            if self._przerwano.is_set():
                return
            if self.opoznienie_s:
                time.sleep(self.opoznienie_s)
            yield slowo if i == len(slowa) - 1 else slowo + " "

    def przerwij(self) -> None:
        self._przerwano.set()

    def reset(self) -> None:
        self.numer = 0
