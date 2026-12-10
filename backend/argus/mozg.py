"""Mózg ARGUS-a: model językowy wywoływany przez Claude Code CLI (subskrypcja, bez klucza API).

Mózg ma dwie metody: strumien(tekst), która oddaje odpowiedź kawałek po kawałku,
i reset(). Dzięki temu później można go podmienić na model lokalny albo własny
bez zmian w reszcie aplikacji.
"""

import json
import re
import queue
import subprocess
import threading
import time
import urllib.error
import urllib.request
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


_FRAGMENT = re.compile(r"<<<FRAGMENT \[(\d+)\] ([^\n]*)\n(.*?)\n>>>", re.S)
# Z kodu nie da się sensownie wyciąć zdania: wskazujemy plik, a treść jest w panelu źródeł
ROZSZERZENIA_KODU = (".py", ".sql", ".ipynb", ".js", ".ts", ".tsx", ".yml", ".yaml", ".toml", ".json", ".sh")
_ZNACZNIKI_MD = re.compile(r"[*_`#>]+")
_ZDANIE = re.compile(r"(?<=[.!?])\s+|\n+")
_SLOWO = re.compile(r"\w+")
MAKS_ZRODEL_LOKALNIE = 3
MAKS_ZNAKOW_ZDANIA = 240


def _rdzenie(tekst: str) -> set[str]:
    return {s[:5] for s in _SLOWO.findall(tekst.lower()) if len(s) >= 3}


def _najlepsze_zdanie(fragment: str, pytanie: set[str]) -> str:
    """Zdanie fragmentu z największą liczbą wspólnych rdzeni z pytaniem (remis: wcześniejsze)."""
    czyste = _ZNACZNIKI_MD.sub("", fragment)
    zdania = [z.strip(" -") for z in _ZDANIE.split(czyste) if z.strip(" -")]
    if not zdania:
        return ""
    zdanie = max(zdania, key=lambda z: len(_rdzenie(z) & pytanie))
    if len(zdanie) > MAKS_ZNAKOW_ZDANIA:
        zdanie = zdanie[:MAKS_ZNAKOW_ZDANIA].rsplit(" ", 1)[0] + "…"
    return zdanie


class MozgLokalny:
    """Mózg bez modelu językowego: cytuje najtrafniejsze zdania ze znalezionych fragmentów.

    Nie łączy się z niczym i nie zużywa limitów; nie rozumie pytania, tylko wybiera zdanie
    o największej liczbie wspólnych słów z pytaniem. Czyta format z `rozmowa.zbuduj_pytanie`.
    """

    def __init__(self) -> None:
        self._przerwano = threading.Event()

    def odpowiedz(self, tekst: str) -> str:
        fragmenty = _FRAGMENT.findall(tekst)[:MAKS_ZRODEL_LOKALNIE]
        if not fragmenty:
            return ("Nie mam tego w Twoich dokumentach, a w trybie lokalnym nie odpowiadam z ogólnej "
                    "wiedzy. Zapytaj o coś z Twoich notatek albo projektów.")
        pytanie = _rdzenie(tekst.rsplit("Pytanie użytkownika:", 1)[-1])
        linie = []
        for nr, opis, fragment in fragmenty:
            sciezka = opis.split(" — ", 1)[0]
            if sciezka.lower().endswith(ROZSZERZENIA_KODU):
                linie.append(f"Fragment kodu: {sciezka.rsplit('/', 1)[-1]} [{nr}]")
            elif zdanie := _najlepsze_zdanie(fragment, pytanie):
                linie.append(f"{zdanie} [{nr}]")
        return "Z Twoich dokumentów:\n" + "\n".join(linie)

    def strumien(self, tekst: str) -> Iterator[str]:
        self._przerwano.clear()
        for linia in self.odpowiedz(tekst).splitlines(keepends=True):
            if self._przerwano.is_set():
                return
            yield linia

    def przerwij(self) -> None:
        self._przerwano.set()

    def reset(self) -> None:
        pass


ADRES_OLLAMY = "http://localhost:11434"
MODEL_OLLAMY = "SpeakLeash/bielik-11b-v2.3-instruct:Q4_K_M"
MAKS_HISTORII = 8  # ostatnie wiadomości (pytania i odpowiedzi) wysyłane modelowi jako kontekst rozmowy
# num_predict: limit długości odpowiedzi (Bielik lubi się rozpisać mimo instrukcji o 1-3 zdaniach)
OPCJE_OLLAMY = {"num_ctx": 8192, "temperature": 0.3, "num_predict": 350}


def _wyslij_http(url: str, dane: dict) -> Iterator[bytes]:
    """POST z JSON-em; oddaje linie odpowiedzi (Ollama strumieniuje NDJSON)."""
    zapytanie = urllib.request.Request(
        url, data=json.dumps(dane).encode("utf-8"), headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(zapytanie, timeout=LIMIT_CZASU_S) as odpowiedz:
        yield from odpowiedz


class MozgOllama:
    """Model językowy uruchomiony lokalnie w Ollamie (domyślnie polski Bielik 11B).

    Działa bez internetu i bez limitów. Ollama nie pamięta rozmowy, więc ARGUS sam trzyma
    historię i wysyła ostatnie wiadomości przy każdym pytaniu.
    """

    def __init__(
        self,
        model: str = MODEL_OLLAMY,
        adres: str = ADRES_OLLAMY,
        wlasciciel: str = "użytkownika",
        wyslij: Callable[[str, dict], Iterable[bytes]] | None = None,
        maks_historii: int = MAKS_HISTORII,
    ):
        self.model = model
        self.adres = adres.rstrip("/")
        self.wlasciciel = wlasciciel
        self.wyslij = wyslij or _wyslij_http
        self.maks_historii = maks_historii
        self.historia: list[dict] = []
        self._przerwano = threading.Event()

    def _wiadomosci(self, tekst: str) -> list[dict]:
        poprzednie = self.historia[-self.maks_historii:] if self.maks_historii else []
        return [
            {"role": "system", "content": zbuduj_instrukcje(self.wlasciciel)},
            *poprzednie,
            {"role": "user", "content": tekst},
        ]

    def _blad_http(self, blad: urllib.error.HTTPError) -> BladMozgu:
        try:
            tresc = json.loads(blad.read() or b"{}").get("error", "")
        except (ValueError, AttributeError, OSError):
            tresc = ""
        if blad.code == 404 and "not found" in tresc:
            return BladMozgu(f"Brak modelu w Ollamie. Pobierz go: ollama pull {self.model}")
        return BladMozgu(f"Ollama zwróciła błąd {blad.code}: {tresc or blad.reason}")

    def strumien(self, tekst: str) -> Iterator[str]:
        self._przerwano.clear()
        dane = {"model": self.model, "messages": self._wiadomosci(tekst), "stream": True, "options": OPCJE_OLLAMY}
        odpowiedz: list[str] = []
        linie = None
        try:
            linie = iter(self.wyslij(f"{self.adres}/api/chat", dane))
            for linia in linie:
                if self._przerwano.is_set():
                    return  # przerwana odpowiedź nie trafia do historii
                try:
                    zdarzenie = json.loads(linia)
                except json.JSONDecodeError:
                    continue
                if not isinstance(zdarzenie, dict):
                    continue
                if zdarzenie.get("error"):
                    raise BladMozgu(f"Ollama zwróciła błąd: {zdarzenie['error']}")
                kawalek = (zdarzenie.get("message") or {}).get("content") or ""
                if kawalek:
                    odpowiedz.append(kawalek)
                    yield kawalek
                    if self._przerwano.is_set():
                        return
                if zdarzenie.get("done"):
                    break
        except urllib.error.HTTPError as blad:
            raise self._blad_http(blad) from blad
        except (urllib.error.URLError, ConnectionError, TimeoutError) as blad:
            if self._przerwano.is_set():
                return
            raise BladMozgu(
                f"Nie mogę połączyć się z Ollamą ({self.adres}). Czy działa? Uruchom: ollama serve"
            ) from blad
        finally:
            if linie is not None and hasattr(linie, "close"):
                linie.close()  # zamyka połączenie HTTP
        if not "".join(odpowiedz).strip():
            raise BladMozgu("Model nie zwrócił żadnej odpowiedzi.")
        # Fragmenty źródeł są długie i przy każdym pytaniu dobierane od nowa: w historii zostaje samo pytanie
        pytanie = tekst.rsplit("Pytanie użytkownika:", 1)[-1].strip()
        self.historia += [{"role": "user", "content": pytanie}, {"role": "assistant", "content": "".join(odpowiedz)}]

    def przerwij(self) -> None:
        self._przerwano.set()

    def reset(self) -> None:
        self.historia = []
