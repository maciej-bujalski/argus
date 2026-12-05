"""Mózg ARGUS-a: model językowy wywoływany przez Claude Code CLI (subskrypcja, bez klucza API).

Mózg ma tylko dwie metody: odpowiedz(tekst) i reset(). Dzięki temu później można go
podmienić na model lokalny albo własny bez zmian w reszcie aplikacji.
"""

import json
import subprocess
from pathlib import Path

from argus.osobowosc import INSTRUKCJA


class BladMozgu(Exception):
    """Model nie odpowiedział albo zwrócił błąd."""


class MozgClaude:
    def __init__(
        self,
        model: str = "sonnet",
        katalog: Path = Path.home() / ".argus",
        uruchom=subprocess.run,
        limit_czasu: int = 120,
    ):
        self.model = model
        self.katalog = Path(katalog)
        self.uruchom = uruchom
        self.limit_czasu = limit_czasu
        self.sesja: str | None = None

    def zbuduj_polecenie(self, tekst: str) -> list[str]:
        polecenie = [
            "claude", "-p",
            "--output-format", "json",
            "--model", self.model,
            "--system-prompt", INSTRUKCJA,
            # Argus tylko rozmawia: bez narzędzi, wtyczek i ustawień projektów
            "--tools", "",
            "--strict-mcp-config",
            "--setting-sources", "",
        ]
        if self.sesja:
            polecenie += ["--resume", self.sesja]
        return polecenie + [tekst]

    def odpowiedz(self, tekst: str) -> str:
        # Osobny katalog roboczy, żeby model nie wczytywał plików CLAUDE.md z projektów
        self.katalog.mkdir(parents=True, exist_ok=True)
        try:
            wynik = self.uruchom(
                self.zbuduj_polecenie(tekst),
                cwd=self.katalog,
                capture_output=True,
                text=True,
                timeout=self.limit_czasu,
            )
            dane = json.loads(wynik.stdout)
        except subprocess.TimeoutExpired as e:
            raise BladMozgu("Model nie odpowiedział na czas.") from e
        except (json.JSONDecodeError, FileNotFoundError) as e:
            raise BladMozgu(f"Nie udało się uruchomić modelu: {e}") from e

        if dane.get("is_error"):
            raise BladMozgu(str(dane.get("result", "Nieznany błąd modelu.")))

        self.sesja = dane.get("session_id", self.sesja)
        return dane["result"].strip()

    def reset(self) -> None:
        self.sesja = None
