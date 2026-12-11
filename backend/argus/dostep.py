"""Dostęp z telefonu albo tabletu w sieci domowej (tryb --siec-domowa).

Domyślnie ARGUS słucha tylko na 127.0.0.1. W trybie domowym słucha w sieci lokalnej, ale inne
urządzenia muszą znać klucz dostępu: raz otwierają adres z ?klucz=..., dostają ciasteczko
i dalej działają bez klucza w adresie. Ten komputer (127.0.0.1) klucza nie potrzebuje.
"""

import hashlib
import hmac
import os
import secrets
import socket
from dataclasses import dataclass
from pathlib import Path

COOKIE = "argus_klucz"
ADRESY_PETLI = {"127.0.0.1", "::1"}


@dataclass(frozen=True)
class DostepDomowy:
    hosty: tuple[str, ...]  # dodatkowe nazwy w nagłówku Host (adres IP komputera w sieci, nazwa .local)
    klucz: str
    certyfikat_urzedu: Path | None = None  # tryb HTTPS: certyfikat do zainstalowania na telefonie


def klucz_dostepu(plik: Path) -> str:
    """Klucz z pliku; przy pierwszym uruchomieniu losowy i zapisany z prawami tylko dla właściciela."""
    try:
        zapisany = plik.read_text(encoding="utf-8").strip()
        if len(zapisany) >= 30:
            os.chmod(plik, 0o600)  # plik mógł powstać ręcznie z szerszymi prawami
            return zapisany
    except OSError:
        pass
    klucz = secrets.token_urlsafe(32)
    plik.parent.mkdir(parents=True, exist_ok=True)
    deskryptor = os.open(plik, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(deskryptor, "w", encoding="utf-8") as f:
        f.write(klucz)
    os.chmod(plik, 0o600)
    return klucz


def klucz_poprawny(podany: str | None, dostep: DostepDomowy) -> bool:
    return bool(podany) and hmac.compare_digest(podany.encode(), dostep.klucz.encode())


def wartosc_ciasteczka(klucz: str) -> str:
    """Ciasteczko to skrót HMAC z klucza, a nie sam klucz: podejrzane ciasteczko nie zdradza adresu z kluczem."""
    return hmac.new(klucz.encode(), b"argus-ciasteczko", hashlib.sha256).hexdigest()


def ciasteczko_poprawne(podane: str | None, dostep: DostepDomowy) -> bool:
    return bool(podane) and hmac.compare_digest(podane.encode(), wartosc_ciasteczka(dostep.klucz).encode())


def z_tego_komputera(adres: str | None) -> bool:
    return adres in ADRESY_PETLI


def adres_w_sieci() -> str | None:
    """Adres IP tego komputera w sieci lokalnej (gniazdo UDP bez wysyłania czegokolwiek)."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("10.255.255.255", 1))
            return s.getsockname()[0]
        except OSError:
            return None
