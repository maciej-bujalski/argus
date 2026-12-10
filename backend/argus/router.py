"""Router darmowych modeli: pyta dostawców po kolei, a gdy któremuś skończy się limit, przechodzi dalej.

Groq, Gemini, Mistral i OpenRouter mają API w tym samym formacie (zgodnym z OpenAI), więc
obsługuje je jedna klasa `MozgOpenAI`. Pytania z fragmentami Twoich dokumentów idą tylko do
dostawców, którzy według swoich regulaminów nie uczą modeli na danych z API (Groq) albo
do Bielika na tym komputerze.
"""

import http.client
import json
import math
import os
import re
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path

from argus.mozg import LIMIT_CZASU_S, MAKS_HISTORII, BladMozgu, Mozg
from argus.osobowosc import zbuduj_instrukcje

ODCZEKAJ_DOMYSLNIE_S = 15 * 60  # gdy dostawca nie mówi, kiedy limit wróci
ODCZEKAJ_MAKS_S = 24 * 3600
ODCZEKAJ_PO_ZLYM_KLUCZU_S = 10 * 60
_DLUGI_CIAG = re.compile(r"\S{20,}")  # klucze i tokeny w komunikatach błędów
ZNACZNIK_DOKUMENTOW = "<<<FRAGMENT"


@dataclass(frozen=True)
class Dostawca:
    nazwa: str  # klucz w klucze.json
    etykieta: str  # nazwa w dzienniku HUD-a
    adres: str
    model: str
    zmienna: str  # zmienna środowiskowa z kluczem
    uczy_sie: bool  # czy darmowy plan może uczyć modele na wysłanych danych
    dodatki: dict = field(default_factory=dict)  # pola zapytania tylko dla tego dostawcy


# Kolejność = kolejność pytania: najpierw szybki Groq, na końcu OpenRouter (najmniejszy limit dzienny)
DOSTAWCY = (
    Dostawca("groq", "Groq", "https://api.groq.com/openai/v1", "openai/gpt-oss-120b",
             "GROQ_API_KEY", uczy_sie=False, dodatki={"reasoning_effort": "low"}),
    Dostawca("gemini", "Gemini", "https://generativelanguage.googleapis.com/v1beta/openai",
             "gemini-flash-lite-latest", "GEMINI_API_KEY", uczy_sie=True),
    Dostawca("mistral", "Mistral", "https://api.mistral.ai/v1", "mistral-small-latest",
             "MISTRAL_API_KEY", uczy_sie=True),
    Dostawca("openrouter", "OpenRouter", "https://openrouter.ai/api/v1",
             "meta-llama/llama-3.3-70b-instruct:free", "OPENROUTER_API_KEY", uczy_sie=True),
)


class LimitWyczerpany(BladMozgu):
    """Dostawca chwilowo nie obsłuży pytań (HTTP 429): router pomija go przez odczekaj_s."""

    powod = "limit wyczerpany"

    def __init__(self, komunikat: str, odczekaj_s: float = ODCZEKAJ_DOMYSLNIE_S):
        super().__init__(komunikat)
        self.odczekaj_s = odczekaj_s


class ZlyKlucz(LimitWyczerpany):
    """401/403: klucz zły albo wyłączony. Pomijamy dostawcę na kilka minut, żeby nie pytać go przy każdym pytaniu."""

    powod = "zły albo nieaktywny klucz API"

    def __init__(self, komunikat: str):
        super().__init__(komunikat, ODCZEKAJ_PO_ZLYM_KLUCZU_S)


def wczytaj_klucze(plik: Path, srodowisko: Mapping[str, str] | None = None) -> dict[str, tuple[str, str | None]]:
    """Klucze API: {nazwa: (klucz, model albo None)}. Plik ma pierwszeństwo przed zmiennymi środowiskowymi.

    Format pliku: {"groq": "klucz"} albo {"groq": {"klucz": "...", "model": "..."}}.
    """
    srodowisko = os.environ if srodowisko is None else srodowisko
    try:
        zapis = json.loads(plik.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        zapis = {}
    if not isinstance(zapis, dict):
        zapis = {}
    klucze: dict[str, tuple[str, str | None]] = {}
    for d in DOSTAWCY:
        wpis = zapis.get(d.nazwa)
        if isinstance(wpis, str) and wpis.strip():
            klucze[d.nazwa] = (wpis.strip(), None)
        elif isinstance(wpis, dict) and isinstance(wpis.get("klucz"), str) and wpis["klucz"].strip():
            model = wpis.get("model") if isinstance(wpis.get("model"), str) else None
            klucze[d.nazwa] = (wpis["klucz"].strip(), model)
        elif srodowisko.get(d.zmienna, "").strip():
            klucze[d.nazwa] = (srodowisko[d.zmienna].strip(), None)
    return klucze


def _wyslij_http(url: str, dane: dict, naglowki: dict) -> Iterator[bytes]:
    zapytanie = urllib.request.Request(url, data=json.dumps(dane).encode("utf-8"), headers=naglowki)
    with urllib.request.urlopen(zapytanie, timeout=LIMIT_CZASU_S) as odpowiedz:
        yield from odpowiedz


def _sekundy(naglowek: str | None) -> float:
    """Retry-After w sekundach, ograniczony do doby (data HTTP albo śmieci: wartość domyślna)."""
    try:
        sekundy = float(naglowek) if naglowek else ODCZEKAJ_DOMYSLNIE_S
    except ValueError:
        return ODCZEKAJ_DOMYSLNIE_S
    if not math.isfinite(sekundy):
        return ODCZEKAJ_DOMYSLNIE_S
    return min(max(1.0, sekundy), ODCZEKAJ_MAKS_S)


def _bezpieczny_opis(opis: object) -> str:
    """Treść błędu od dostawcy do HUD-a: krótka i bez długich ciągów (mogą być fragmentem klucza)."""
    return _DLUGI_CIAG.sub("…", str(opis))[:200]


def _to_limit(blad: object) -> bool:
    if not isinstance(blad, dict):
        return False
    return blad.get("code") == 429 or blad.get("status") == "RESOURCE_EXHAUSTED"


class MozgOpenAI:
    """Model w chmurze przez API zgodne z OpenAI (strumień SSE: linie `data: {...}`)."""

    def __init__(
        self,
        etykieta: str,
        adres: str,
        model: str,
        klucz: str,
        wlasciciel: str = "użytkownika",
        wyslij: Callable[[str, dict, dict], Iterable[bytes]] | None = None,
        dodatki: dict | None = None,
        maks_historii: int = MAKS_HISTORII,
    ):
        self.etykieta = etykieta
        self.adres = adres.rstrip("/")
        self.model = model
        self.klucz = klucz
        self.wlasciciel = wlasciciel
        self.wyslij = wyslij or _wyslij_http
        self.dodatki = dodatki or {}
        self.maks_historii = maks_historii
        self.historia: list[dict] = []
        self._przerwano = threading.Event()

    def _blad_w_tresci(self, blad: object) -> BladMozgu:
        if _to_limit(blad):
            return LimitWyczerpany(f"{self.etykieta}: limit wyczerpany")
        opis = blad.get("message") if isinstance(blad, dict) else blad
        return BladMozgu(f"{self.etykieta} zwrócił błąd: {_bezpieczny_opis(opis)}")

    def _blad_http(self, blad: urllib.error.HTTPError) -> BladMozgu:
        if blad.code == 429:
            naglowki = blad.headers or {}
            return LimitWyczerpany(f"{self.etykieta}: limit wyczerpany", _sekundy(naglowki.get("Retry-After")))
        if blad.code in (401, 403):
            return ZlyKlucz(f"{self.etykieta}: zły albo nieaktywny klucz API")
        return BladMozgu(f"{self.etykieta} zwrócił błąd {blad.code}")

    def strumien(self, tekst: str) -> Iterator[str]:
        self._przerwano.clear()
        poprzednie = self.historia[-self.maks_historii:] if self.maks_historii else []
        dane = {
            "model": self.model,
            "messages": [{"role": "system", "content": zbuduj_instrukcje(self.wlasciciel)},
                         *poprzednie, {"role": "user", "content": tekst}],
            "stream": True,
            "temperature": 0.3,
            **self.dodatki,
        }
        naglowki = {"Content-Type": "application/json", "Authorization": f"Bearer {self.klucz}"}
        odpowiedz: list[str] = []
        inne: list[str] = []  # linie spoza SSE: niektórzy dostawcy zgłaszają błąd zwykłym JSON-em przy kodzie 200
        linie = None
        try:
            linie = iter(self.wyslij(f"{self.adres}/chat/completions", dane, naglowki))
            for surowa in linie:
                if self._przerwano.is_set():
                    return  # przerwana odpowiedź nie trafia do historii
                linia = surowa.decode("utf-8", "replace").strip() if isinstance(surowa, bytes) else surowa.strip()
                if not linia.startswith("data:"):
                    if linia and not linia.startswith(":") and len(inne) < 200:
                        inne.append(linia)  # pomijamy puste linie i komentarze SSE (": keep-alive")
                    continue
                tresc = linia[5:].strip()
                if tresc == "[DONE]":
                    break
                try:
                    zdarzenie = json.loads(tresc)
                except json.JSONDecodeError:
                    continue
                if not isinstance(zdarzenie, dict):
                    continue
                if zdarzenie.get("error"):
                    raise self._blad_w_tresci(zdarzenie["error"])
                for wybor in zdarzenie.get("choices") or []:
                    kawalek = ((wybor or {}).get("delta") or {}).get("content") or ""
                    if kawalek:
                        odpowiedz.append(kawalek)
                        yield kawalek
                        if self._przerwano.is_set():
                            return
        except urllib.error.HTTPError as blad:
            try:
                raise self._blad_http(blad) from blad
            finally:
                blad.close()
        except (OSError, http.client.HTTPException) as blad:
            # brak sieci, przekroczony czas, zerwany strumień (IncompleteRead), błąd TLS
            if self._przerwano.is_set():
                return
            raise BladMozgu(f"Nie mogę połączyć się z {self.etykieta}") from blad
        finally:
            if linie is not None and hasattr(linie, "close"):
                linie.close()
        if self._przerwano.is_set():
            return
        if not "".join(odpowiedz).strip():
            try:
                tresc = json.loads("".join(inne)) if inne else None
            except json.JSONDecodeError:
                tresc = None
            for wpis in tresc if isinstance(tresc, list) else [tresc]:
                if isinstance(wpis, dict) and wpis.get("error"):
                    raise self._blad_w_tresci(wpis["error"])
            raise BladMozgu(f"{self.etykieta} nie zwrócił żadnej odpowiedzi")
        pytanie = tekst.rsplit("Pytanie użytkownika:", 1)[-1].strip()
        self.historia += [{"role": "user", "content": pytanie}, {"role": "assistant", "content": "".join(odpowiedz)}]

    def przerwij(self) -> None:
        self._przerwano.set()

    def reset(self) -> None:
        self.historia = []


class MozgRouter:
    """Pyta ogniwa po kolei. Ogniwo to (etykieta, prywatny, mózg); prywatne mogą dostać dokumenty."""

    def __init__(self, ogniwa: list[tuple[str, bool, Mozg]], zegar: Callable[[], float] = time.monotonic):
        self.ogniwa = ogniwa
        self.zegar = zegar
        # Wspólna rozmowa: pary (pytanie, odpowiedź) z flagą „z dokumentów”. Po przełączeniu kolejny
        # model zna rozmowę, ale odpowiedzi oparte na dokumentach dostają tylko ogniwa prywatne.
        self._rozmowa: list[tuple[list[dict], bool]] = []
        self._wyczerpane: dict[str, float] = {}  # etykieta -> do kiedy pomijać
        self._komunikaty: list[str] = []
        self._biezacy: Mozg | None = None
        self._przerwano = threading.Event()

    @property
    def historia(self) -> list[dict]:
        return [wiadomosc for para, _ in self._rozmowa for wiadomosc in para]

    @classmethod
    def z_kluczy(
        cls, klucze: Mapping[str, tuple[str, str | None]], bielik: Mozg | None, wlasciciel: str = "użytkownika"
    ) -> "MozgRouter":
        ogniwa: list[tuple[str, bool, Mozg]] = []
        for d in DOSTAWCY:
            if d.nazwa in klucze:
                klucz, model = klucze[d.nazwa]
                # Dodatki (np. reasoning_effort) pasują tylko do domyślnego modelu; inny model mógłby je odrzucić
                dodatki = d.dodatki if not model or model == d.model else {}
                mozg = MozgOpenAI(d.etykieta, d.adres, model or d.model, klucz, wlasciciel, dodatki=dodatki)
                ogniwa.append((d.etykieta, not d.uczy_sie, mozg))
        if bielik is not None:
            ogniwa.append(("Bielik", True, bielik))
        return cls(ogniwa)

    def pobierz_komunikaty(self) -> list[str]:
        """Co się działo przy ostatnim pytaniu (do dziennika HUD-a); oddaje każdy komunikat raz."""
        komunikaty, self._komunikaty = self._komunikaty, []
        return komunikaty

    def _historia_dla(self, prywatny: bool) -> list[dict]:
        return [w for para, z_dokumentow in self._rozmowa if prywatny or not z_dokumentow for w in para]

    def strumien(self, tekst: str) -> Iterator[str]:
        self._komunikaty = []
        self._przerwano.clear()
        z_dokumentami = ZNACZNIK_DOKUMENTOW in tekst
        kandydaci = [o for o in self.ogniwa if o[1] or not z_dokumentami]
        if not kandydaci:
            raise BladMozgu("Żaden darmowy model nie może dostać Twoich dokumentów. "
                            "Dodaj klucz Groq albo uruchom Bielika (Ollama).")
        porazki: list[str] = []
        for nr, (etykieta, prywatny, mozg) in enumerate(kandydaci):
            if self._przerwano.is_set():
                return
            if self._wyczerpane.get(etykieta, 0.0) > self.zegar():
                porazki.append(f"{etykieta}: niedostępny (limit albo klucz)")
                continue
            mozg.historia = self._historia_dla(prywatny)
            dlugosc = len(mozg.historia)
            self._biezacy = mozg
            oddano = False
            try:
                for kawalek in mozg.strumien(tekst):
                    if not oddano:
                        self._komunikaty.append(f"Odpowiada: {etykieta}")
                        oddano = True
                    yield kawalek
                if not self._przerwano.is_set() and len(mozg.historia) > dlugosc:
                    self._rozmowa.append((mozg.historia[dlugosc:], z_dokumentami))
                return
            except LimitWyczerpany as blad:
                if oddano:
                    raise
                self._wyczerpane[etykieta] = self.zegar() + blad.odczekaj_s
                porazki.append(f"{etykieta}: {blad.powod}")
            except BladMozgu as blad:
                if oddano:
                    raise
                porazki.append(f"{etykieta}: {str(blad).removeprefix(f'{etykieta}: ')}")
            finally:
                self._biezacy = None
            if self._przerwano.is_set():
                return
            ostatni = nr == len(kandydaci) - 1
            self._komunikaty.append(porazki[-1] if ostatni else f"{porazki[-1]}, przełączam dalej")
        raise BladMozgu("Żaden darmowy model nie odpowiedział (" + "; ".join(porazki) + ").")

    def przerwij(self) -> None:
        self._przerwano.set()
        biezacy = self._biezacy  # kopia: wątek roboczy może go właśnie wyzerować
        if biezacy is not None:
            biezacy.przerwij()

    def reset(self) -> None:
        self._rozmowa = []
        self._komunikaty = []
        for _, _, mozg in self.ogniwa:
            mozg.reset()
