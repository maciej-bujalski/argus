"""Wybór mózgu z poziomu HUD-a: które mózgi są dostępne, który jest aktualny i zapamiętanie wyboru.

Wybór leży w ~/.argus/mozg.json, więc przeżywa restart serwera. Flaga --mozg przy starcie
ma pierwszeństwo przed zapisanym wyborem.
"""

import json
import shutil
import urllib.request
from collections.abc import Callable
from pathlib import Path

from argus.mozg import Mozg

# nazwa: (etykieta w HUD, krótki opis: co to znaczy dla użytkownika)
OPISY = {
    "lokalny": ("Lokalny", "cytuje Twoje dokumenty, bez modelu językowego"),
    "router": ("Darmowe", "darmowe modele w chmurze po kolei, przy wyczerpanym limicie przełącza na następny; "
               "Twoje dokumenty trafiają tylko do Groqa albo Bielika"),
    "ollama": ("Bielik", "model językowy na tym komputerze (Ollama), bez limitów i internetu"),
    "claude": ("Claude", "model w chmurze Anthropic, zużywa limit subskrypcji"),
    "atrapa": ("Atrapa", "gotowe zdania, do testów"),
}


def model_w_ollamie(model: str, nazwy: list[str]) -> bool:
    """Ollama dopisuje ":latest" do nazw bez tagu."""
    return model in nazwy or (":" not in model and f"{model}:latest" in nazwy)


def sprawdz_ollame(adres: str, model: str) -> str | None:
    """None, gdy Ollama działa i ma model; inaczej powód dla użytkownika."""
    try:
        with urllib.request.urlopen(f"{adres.rstrip('/')}/api/tags", timeout=1.5) as odp:
            dane = json.load(odp)
    except (OSError, ValueError):
        return "Ollama nie działa. Uruchom: ollama serve"
    nazwy = [m.get("name", "") for m in dane.get("models", []) if isinstance(m, dict)]
    if not model_w_ollamie(model, nazwy):
        return f"Brak modelu. Pobierz: ollama pull {model}"
    return None


def sprawdz_claude() -> str | None:
    if shutil.which("claude") is None:
        return "Brak programu claude (Claude Code CLI)"
    return None


class WyborMozgu:
    def __init__(
        self,
        tworcy: dict[str, Callable[[], Mozg]],
        domyslny: str,
        plik: Path | None = None,
        sprawdz: dict[str, Callable[[], str | None]] | None = None,
    ):
        if domyslny not in tworcy:
            raise ValueError(f"Nieznany mózg: {domyslny}")
        self.tworcy = tworcy
        self.plik = plik
        self.sprawdz = sprawdz or {}
        self.aktualny = domyslny

    @classmethod
    def z_pliku(cls, tworcy: dict[str, Callable[[], Mozg]], plik: Path, domyslny: str, **kw) -> "WyborMozgu":
        """Zapisany wybór, jeśli jest poprawny; inaczej domyślny (zepsuty plik nie blokuje startu)."""
        wybor = cls(tworcy, domyslny, plik, **kw)
        try:
            zapis = json.loads(plik.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return wybor
        nazwa = zapis.get("mozg") if isinstance(zapis, dict) else None
        if isinstance(nazwa, str) and nazwa in tworcy:
            wybor.aktualny = nazwa
        return wybor

    def powod_niedostepnosci(self, nazwa: str) -> str | None:
        sprawdz = self.sprawdz.get(nazwa)
        return sprawdz() if sprawdz else None

    def opcje(self) -> list[dict]:
        wynik = []
        for nazwa in self.tworcy:
            etykieta, opis = OPISY.get(nazwa, (nazwa, ""))
            powod = self.powod_niedostepnosci(nazwa)
            wynik.append({"nazwa": nazwa, "etykieta": etykieta, "opis": opis, "dostepny": powod is None, "powod": powod})
        return wynik

    def ustaw(self, nazwa: str) -> None:
        if nazwa not in self.tworcy:
            raise ValueError(f"Nieznany mózg: {nazwa}")
        powod = self.powod_niedostepnosci(nazwa)
        if powod:
            raise ValueError(powod)
        self.aktualny = nazwa
        if self.plik is not None:
            try:
                self.plik.parent.mkdir(parents=True, exist_ok=True)
                self.plik.write_text(json.dumps({"mozg": nazwa}), encoding="utf-8")
            except OSError:
                pass  # brak zapisu tylko nie przeżyje restartu; zmiana i tak działa

    def utworz(self, nazwa: str | None = None) -> Mozg:
        return self.tworcy[nazwa or self.aktualny]()
