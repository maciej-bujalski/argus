"""Tryb chmury (--chmura): ARGUS na serwerze, dostępny tylko przez mój tailnet.

Przed ARGUS-em stoi `tailscale serve`: kończy HTTPS (certyfikat *.ts.net) i przekazuje zapytania
na 127.0.0.1. Dlatego w tym trybie adres klienta nic nie mówi (zawsze pętla), a o dostępie decyduje
nagłówek Tailscale-User-Login, który serve dokleja do każdego zapytania od zalogowanego użytkownika.
Urządzenia z tagiem (bez użytkownika) nagłówka nie dostają, więc nie wejdą.

Założenie: serwer służy tylko ARGUS-owi. Proces uruchomiony na tej samej maszynie mógłby wysłać
nagłówek sam, prosto na 127.0.0.1, więc nie stawiamy obok innych usług.
"""

from dataclasses import dataclass

NAGLOWEK_LOGINU = "tailscale-user-login"


@dataclass(frozen=True)
class DostepChmury:
    hosty: tuple[str, ...]  # nazwa serwera w tailnecie, np. argus.twoj-tailnet.ts.net
    dozwoleni: frozenset[str]  # loginy Tailscale, małymi literami


def login_dozwolony(naglowek: str | None, dostep: DostepChmury) -> bool:
    return bool(naglowek) and naglowek.strip().lower() in dostep.dozwoleni
