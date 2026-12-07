"""Punkt wejścia: uv run argus [--mozg claude|atrapa] [--model sonnet] [--port 8765]
[--demo|--no-demo] [--embedder hash|st] [--katalog ~/.argus]."""

import argparse
import time
import tomllib
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from argus.demo import generuj_swiat_demo, ustawienia_demo
from argus.mozg import Mozg, MozgAtrapa, MozgClaude
from argus.serwer import utworz_aplikacje
from argus.swiat import Swiat
from argus.wiedza.embeddingi import Embedder, EmbedderHash, EmbedderST
from argus.wiedza.indeks import Indeks
from argus.wiedza.skaner import skanuj
from argus.wiedza.swiat_indeksu import swiat_z_indeksu
from argus.wiedza.szukaj import Wyszukiwarka
from argus.wiedza.ustawienia import Ustawienia, wczytaj_ustawienia

# <repo>/backend/argus/__main__.py -> <repo>/frontend/dist
DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
WLASCICIEL_DEMO = "Ada Nowak"


def parsuj_argumenty(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="argus", description="Osobisty asystent ARGUS")
    parser.add_argument(
        "--demo",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="świat demonstracyjny (wbudowany korpus); --no-demo czyta ustawienia.toml",
    )
    parser.add_argument("--mozg", choices=["claude", "atrapa"], default="claude")
    parser.add_argument("--model", default="sonnet")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument(
        "--embedder",
        choices=["hash", "st"],
        default="st",
        help="st: model sentence-transformers; hash: prosty, bez bibliotek ML",
    )
    parser.add_argument(
        "--katalog",
        type=Path,
        default=Path.home() / ".argus",
        help="gdzie leżą ustawienia.toml i indeksy (domyślnie ~/.argus)",
    )
    return parser.parse_args(argv)


def zbuduj_fabryke(args: argparse.Namespace, swiat: Swiat) -> Callable[[], Mozg]:
    def fabryka() -> Mozg:
        if args.mozg == "atrapa":
            return MozgAtrapa()
        return MozgClaude(model=args.model, wlasciciel=swiat.wlasciciel)

    return fabryka


def wybierz_embedder(nazwa: str, model: str) -> Embedder:
    """`st` ładujemy od razu, żeby brak biblioteki wyszedł przy starcie, a nie przy pytaniu."""
    if nazwa == "hash":
        return EmbedderHash()
    try:
        embedder = EmbedderST(model)
        embedder.wymiar  # wymusza załadowanie modelu
        return embedder
    except Exception as blad:  # noqa: BLE001 - także OSError, błędy sieci i uszkodzony cache modelu
        print(f"Ostrzeżenie: nie mogę załadować modelu ({blad}). Używam prostszych embeddingów (hash).")
        return EmbedderHash()


def zindeksuj_swiat(
    ustawienia: Ustawienia, plik_indeksu: Path, embedder: Embedder
) -> tuple[Swiat, Wyszukiwarka]:
    """Indeksacja przyrostowa przy starcie (niezmienione pliki są pomijane) i świat z indeksu."""
    plik_indeksu.parent.mkdir(parents=True, exist_ok=True)
    indeks = Indeks(plik_indeksu)
    start = time.monotonic()
    stat = indeks.zindeksuj(skanuj(ustawienia), embedder)
    print(
        f"Zindeksowano: {stat.nowe} nowych, {stat.zmienione} zmienionych, {stat.usuniete} usuniętych, "
        f"{stat.bez_zmian} bez zmian ({indeks.liczba_plikow()} plików, "
        f"{indeks.liczba_fragmentow()} fragmentów, {time.monotonic() - start:.1f} s)."
    )
    for blad in stat.bledy:
        print(f"Pominięto: {blad}")
    if stat.maski:
        print("Zamaskowano dane wrażliwe: " + ", ".join(f"{k} {v}" for k, v in sorted(stat.maski.items())))
    return swiat_z_indeksu(indeks, ustawienia.wlasciciel), Wyszukiwarka(indeks, embedder)


def przygotuj_swiat(args: argparse.Namespace) -> tuple[Swiat, Wyszukiwarka | None]:
    if args.demo:
        ustawienia = replace(ustawienia_demo(), wlasciciel=WLASCICIEL_DEMO)
        plik_indeksu = args.katalog / "indeks-demo.sqlite"
    else:
        plik = args.katalog / "ustawienia.toml"
        try:
            ustawienia = wczytaj_ustawienia(plik)
        except (ValueError, tomllib.TOMLDecodeError, OSError) as blad:
            print(f"Błąd w pliku ustawień {plik}: {blad}")
            raise SystemExit(2) from None
        plik_indeksu = args.katalog / "indeks.sqlite"
        if not ustawienia.foldery:
            print(
                f"Brak folderów w {args.katalog / 'ustawienia.toml'}: świat jest pusty. "
                "Dodaj sekcje [[folder]] (sciezka, obszar), żeby ARGUS poznał Twoje dokumenty."
            )
    embedder = wybierz_embedder(args.embedder, ustawienia.model)
    try:
        return zindeksuj_swiat(ustawienia, plik_indeksu, embedder)
    except Exception as blad:  # noqa: BLE001 - bez indeksu nadal da się porozmawiać
        print(f"Ostrzeżenie: indeksowanie nie powiodło się ({blad}). Uruchamiam świat bez pamięci wiedzy.")
        if args.demo:
            return generuj_swiat_demo(), None
        # Własny świat nie może udawać fikcyjnej Ady: pusty świat z nazwą właściciela
        return swiat_z_indeksu(Indeks(":memory:"), ustawienia.wlasciciel), None


def main(argv: list[str] | None = None) -> None:
    import uvicorn

    args = parsuj_argumenty(argv)
    swiat, wyszukiwarka = przygotuj_swiat(args)
    frontend = DIST if DIST.is_dir() else None
    app = utworz_aplikacje(zbuduj_fabryke(args, swiat), swiat, frontend, wyszukiwarka)
    # Tylko localhost: asystent zna dane osobiste, nie wystawiamy go do sieci.
    # Krótki limit zamykania: otwarte WebSockety nie mogą blokować Ctrl+C.
    uvicorn.run(app, host="127.0.0.1", port=args.port, timeout_graceful_shutdown=2)


if __name__ == "__main__":
    main()
