"""HTTPS w sieci domowej (tryb --https): własny mały urząd certyfikacji i certyfikat serwera.

Przeglądarka w telefonie daje dostęp do mikrofonu i instaluje aplikację (PWA) tylko przez HTTPS.
Publiczny urząd nie wystawi certyfikatu dla adresu 192.168.x.x, więc ARGUS ma własny:
- urzad.pem / urzad.key: urząd, ważny 10 lat; jego certyfikat instaluje się raz na telefonie,
- serwer.pem / serwer.key: certyfikat dla adresów tego komputera, ważny 397 dni (limit Apple to 398).
Zmiana adresu w sieci odnawia tylko certyfikat serwera, więc telefonu nie trzeba konfigurować ponownie.
Wszystko robi polecenie `openssl`, bez dodatkowych bibliotek.
"""

import ipaddress
import os
import re
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

DNI_SERWERA = 397
# Urząd podpisze tylko adresy prywatne i nazwy lokalne: zainstalowany na telefonie nie uwiarygodni obcej strony
DOZWOLONE_NAZWY = (
    "DNS:localhost", "DNS:local",
    "IP:127.0.0.0/255.0.0.0", "IP:10.0.0.0/255.0.0.0", "IP:172.16.0.0/255.240.0.0",
    "IP:192.168.0.0/255.255.0.0", "IP:100.64.0.0/255.192.0.0",
)
DNI_URZEDU = 3650


@dataclass(frozen=True)
class Certyfikaty:
    urzad: Path  # certyfikat urzędu (publiczny, do zainstalowania na telefonie)
    certyfikat: Path  # certyfikat serwera
    klucz: Path  # klucz prywatny serwera


def _openssl(*argumenty: str) -> str:
    wynik = subprocess.run(["openssl", *argumenty], capture_output=True, text=True)
    if wynik.returncode != 0:
        raise RuntimeError(f"openssl {argumenty[0]}: {wynik.stderr.strip()}")
    return wynik.stdout


def _tylko_wlasciciel(plik: Path) -> None:
    os.chmod(plik, 0o600)


def _nazwy_alternatywne(hosty: tuple[str, ...]) -> str:
    wpisy = []
    for h in dict.fromkeys((*hosty, "localhost", "127.0.0.1")):
        try:
            ipaddress.ip_address(h)
            wpisy.append(f"IP:{h}")
        except ValueError:
            wpisy.append(f"DNS:{h}")
    return ",".join(wpisy)


def nazwy_w_certyfikacie(plik: Path) -> set[str]:
    """Adresy i nazwy z pola subjectAltName certyfikatu."""
    tekst = _openssl("x509", "-in", str(plik), "-noout", "-ext", "subjectAltName")
    return set(re.findall(r"(?:DNS|IP Address):([^,\s]+)", tekst))


def _utworz_urzad(katalog: Path) -> None:
    _openssl(
        "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes",
        "-keyout", str(katalog / "urzad.key"), "-out", str(katalog / "urzad.pem"),
        "-days", str(DNI_URZEDU), "-subj", "/CN=ARGUS - lokalny urzad certyfikacji",
        "-addext", "basicConstraints=critical,CA:TRUE,pathlen:0",
        "-addext", "keyUsage=critical,keyCertSign,cRLSign",
        "-addext", "nameConstraints=critical," + ",".join(f"permitted;{n}" for n in DOZWOLONE_NAZWY),
    )
    _tylko_wlasciciel(katalog / "urzad.key")


def _utworz_certyfikat_serwera(katalog: Path, hosty: tuple[str, ...]) -> None:
    klucz, wniosek = katalog / "serwer.key", katalog / "serwer.csr"
    _openssl(
        "req", "-new", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes",
        "-keyout", str(klucz), "-out", str(wniosek), "-subj", "/CN=ARGUS",
    )
    _tylko_wlasciciel(klucz)
    rozszerzenia = (
        f"subjectAltName={_nazwy_alternatywne(hosty)}\n"
        "basicConstraints=critical,CA:FALSE\n"
        "keyUsage=critical,digitalSignature\n"
        "extendedKeyUsage=serverAuth\n"
    )
    with tempfile.NamedTemporaryFile("w", suffix=".cnf", dir=katalog, delete=False) as f:
        f.write(rozszerzenia)
    try:
        _openssl(
            "x509", "-req", "-in", str(wniosek), "-CA", str(katalog / "urzad.pem"),
            "-CAkey", str(katalog / "urzad.key"), "-set_serial", str(int.from_bytes(os.urandom(8), "big")),
            "-days", str(DNI_SERWERA), "-sha256", "-extfile", f.name, "-out", str(katalog / "serwer.pem"),
        )
    finally:
        os.unlink(f.name)
        wniosek.unlink(missing_ok=True)


def _serwer_aktualny(katalog: Path, hosty: tuple[str, ...]) -> bool:
    plik = katalog / "serwer.pem"
    if not plik.exists() or not (katalog / "serwer.key").exists():
        return False
    try:
        if nazwy_w_certyfikacie(plik) != set(_nazwy_alternatywne(hosty).replace("IP:", "").replace("DNS:", "").split(",")):
            return False
        # wygasa w ciągu 30 dni: odnawiamy zawczasu
        _openssl("x509", "-in", str(plik), "-noout", "-checkend", str(30 * 24 * 3600))
    except RuntimeError:
        return False
    return True


def przygotuj_certyfikaty(katalog: Path, hosty: tuple[str, ...]) -> Certyfikaty:
    """Urząd (raz) i certyfikat serwera dla podanych adresów (odnawiany, gdy adresy się zmienią)."""
    katalog.mkdir(parents=True, exist_ok=True)
    os.chmod(katalog, 0o700)
    if not (katalog / "urzad.pem").exists() or not (katalog / "urzad.key").exists():
        _utworz_urzad(katalog)
        (katalog / "serwer.pem").unlink(missing_ok=True)  # stary certyfikat był podpisany innym urzędem
    if not _serwer_aktualny(katalog, hosty):
        _utworz_certyfikat_serwera(katalog, hosty)
    return Certyfikaty(katalog / "urzad.pem", katalog / "serwer.pem", katalog / "serwer.key")
