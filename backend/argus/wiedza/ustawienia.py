"""Ustawienia pamięci wiedzy: które foldery skanować, co pomijać, jaki model."""
import tomllib
from dataclasses import dataclass
from pathlib import Path

from argus.swiat import Obszar

# Obszary dozwolone dla folderów (bez "internet" – to nie jest folder na dysku).
OBSZARY_FOLDEROW: tuple[str, ...] = ("projekty", "wiedza", "kariera")

MODEL_DOMYSLNY = "BAAI/bge-m3"  # najlepszy wg MRR w docs/ocena.md
WLASCICIEL_DOMYSLNY = "Właściciel"

# Zawsze doklejane do wykluczeń użytkownika: sekrety i katalogi techniczne.
WYKLUCZENIA_DOMYSLNE: tuple[str, ...] = (
    ".env",
    ".env.*",
    "*.key",
    "*.pem",
    "*.p12",
    "*.pfx",
    "credentials*",
    ".ssh",
    ".aws",
    ".netrc",
    "*service-account*",
    "token",
    "token.*",
    "tokens.*",
    "*.token",
    "*_token.*",
    "*-token.*",
    "*_tokens.*",
    "*-tokens.*",
    ".git-credentials",
    ".npmrc",
    ".pypirc",
    "id_rsa*",
    "*secret*",
    "*hasl*",
    "*hasł*",
    "*pesel*",
    "*.kdbx",
    "*password*",
    ".git",
    "node_modules",
    ".venv",
    "__pycache__",
    ".superpowers",
    "dist",
)


@dataclass(frozen=True)
class FolderSwiata:
    sciezka: Path
    obszar: Obszar


@dataclass(frozen=True)
class UstawieniaChmury:
    """Serwer ARGUS-a w chmurze (tryb --chmura i polecenie argus-synchronizuj)."""

    adres: str  # nazwa HTTPS w tailnecie, np. argus.twoj-tailnet.ts.net
    serwer: str  # nazwa maszyny dla SSH i rsync (domyślnie pierwszy człon adresu)
    dozwoleni: tuple[str, ...]  # loginy Tailscale, małymi literami


@dataclass(frozen=True)
class Ustawienia:
    foldery: tuple[FolderSwiata, ...]
    wykluczenia: tuple[str, ...]
    model: str = MODEL_DOMYSLNY
    wlasciciel: str = WLASCICIEL_DOMYSLNY
    chmura: UstawieniaChmury | None = None


def wczytaj_chmure(dane: object) -> UstawieniaChmury:
    if not isinstance(dane, dict):
        raise ValueError("[chmura] musi być sekcją")
    adres = dane.get("adres")
    if not isinstance(adres, str) or not adres.strip():
        raise ValueError("[chmura] potrzebuje pola 'adres' (nazwa serwera w tailnecie)")
    adres = adres.strip().lower()
    if "/" in adres or ":" in adres:
        raise ValueError(f"[chmura] adres ma być sama nazwa, bez https:// i ścieżki (np. argus.twoj-tailnet.ts.net), jest {adres!r}")
    dozwoleni = dane.get("dozwoleni", [])
    if not isinstance(dozwoleni, list) or not all(isinstance(d, str) for d in dozwoleni):
        raise ValueError("[chmura] pole 'dozwoleni' musi być listą loginów Tailscale (tekstów)")
    serwer = dane.get("serwer", adres.split(".")[0])
    if not isinstance(serwer, str) or not serwer.strip():
        raise ValueError("[chmura] pole 'serwer' musi być niepustym tekstem")
    return UstawieniaChmury(
        adres=adres, serwer=serwer.strip(), dozwoleni=tuple(d.strip().lower() for d in dozwoleni if d.strip())
    )


def wczytaj_ustawienia(plik: Path) -> Ustawienia:
    """Czyta TOML z ustawieniami. Brak pliku oznacza pusty świat."""
    if not plik.exists():
        return Ustawienia(foldery=(), wykluczenia=())
    with plik.open("rb") as f:
        dane = tomllib.load(f)
    foldery = []
    for wpis in dane.get("folder", []):
        obszar = wpis.get("obszar")
        if obszar not in OBSZARY_FOLDEROW:
            raise ValueError(
                f"Nieznany obszar {obszar!r} w ustawieniach (dozwolone: {', '.join(OBSZARY_FOLDEROW)})"
            )
        if not isinstance(wpis.get("sciezka"), str) or not wpis["sciezka"]:
            raise ValueError("Folder w ustawieniach nie ma pola 'sciezka' (tekst)")
        sciezka = Path(wpis["sciezka"]).expanduser()
        # Nazwa folderu jest prefiksem ścieżek w indeksie, więc musi być unikalna
        # (macOS nie rozróżnia wielkości liter, stąd .lower()).
        inny = next((f for f in foldery if f.sciezka.name.lower() == sciezka.name.lower()), None)
        if inny is not None:
            raise ValueError(
                f"Dwa foldery mają tę samą nazwę {sciezka.name!r}: {inny.sciezka} i {sciezka}. "
                "Nazwa folderu jest prefiksem w indeksie, więc zmień nazwę jednego z nich "
                "albo wskaż podfoldery o różnych nazwach."
            )
        foldery.append(FolderSwiata(sciezka, obszar))
    wykluczenia = dane.get("wykluczenia", [])
    if not isinstance(wykluczenia, list) or not all(isinstance(w, str) for w in wykluczenia):
        raise ValueError("Pole 'wykluczenia' musi być listą tekstów")
    wlasciciel = dane.get("wlasciciel", WLASCICIEL_DOMYSLNY)
    if not isinstance(wlasciciel, str) or not wlasciciel.strip():
        raise ValueError("Pole 'wlasciciel' musi być niepustym tekstem")
    return Ustawienia(
        wlasciciel=wlasciciel.strip(),
        foldery=tuple(foldery),
        wykluczenia=tuple(wykluczenia),
        model=dane.get("model", MODEL_DOMYSLNY),
        chmura=wczytaj_chmure(dane["chmura"]) if "chmura" in dane else None,
    )
