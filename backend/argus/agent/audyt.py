"""Dziennik audytu agenta: każde wywołanie narzędzia jako linia JSON w ~/.argus/audyt.jsonl."""

import json
import os
import threading
import time
from pathlib import Path

MAKS_ZNAKOW = 500


def _przytnij(wartosc):
    if isinstance(wartosc, str):
        return wartosc if len(wartosc) <= MAKS_ZNAKOW else wartosc[:MAKS_ZNAKOW] + "…"
    if isinstance(wartosc, dict):
        return {k: _przytnij(v) for k, v in wartosc.items()}
    if isinstance(wartosc, list):
        return [_przytnij(v) for v in wartosc]
    return wartosc


class Audyt:
    def __init__(self, plik: Path):
        self.plik = Path(plik)
        self._blokada = threading.Lock()

    def zapisz(self, wpis: dict) -> None:
        linia = json.dumps({"czas": time.strftime("%Y-%m-%dT%H:%M:%S"), **_przytnij(wpis)}, ensure_ascii=False)
        with self._blokada:
            self.plik.parent.mkdir(parents=True, exist_ok=True)
            deskryptor = os.open(self.plik, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            with os.fdopen(deskryptor, "a", encoding="utf-8") as f:
                f.write(linia + "\n")
