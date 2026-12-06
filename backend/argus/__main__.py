"""Punkt wejścia: uv run argus [--mozg claude|atrapa] [--model sonnet] [--port 8765]."""

import argparse
from collections.abc import Callable
from pathlib import Path

from argus.demo import generuj_swiat_demo
from argus.mozg import Mozg, MozgAtrapa, MozgClaude
from argus.serwer import utworz_aplikacje
from argus.swiat import Swiat

# <repo>/backend/argus/__main__.py -> <repo>/frontend/dist
DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


def parsuj_argumenty(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="argus", description="Osobisty asystent ARGUS")
    parser.add_argument(
        "--demo",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="świat demonstracyjny (w etapie 1 jedyny dostępny)",
    )
    parser.add_argument("--mozg", choices=["claude", "atrapa"], default="claude")
    parser.add_argument("--model", default="sonnet")
    parser.add_argument("--port", type=int, default=8765)
    return parser.parse_args(argv)


def zbuduj_fabryke(args: argparse.Namespace, swiat: Swiat) -> Callable[[], Mozg]:
    def fabryka() -> Mozg:
        if args.mozg == "atrapa":
            return MozgAtrapa()
        return MozgClaude(model=args.model, wlasciciel=swiat.wlasciciel)

    return fabryka


def main(argv: list[str] | None = None) -> None:
    import uvicorn

    args = parsuj_argumenty(argv)
    if not args.demo:
        print("Świat autora: etap 2. Na razie uruchamiam świat demonstracyjny.")

    swiat = generuj_swiat_demo()
    frontend = DIST if DIST.is_dir() else None
    app = utworz_aplikacje(zbuduj_fabryke(args, swiat), swiat, frontend)
    # Tylko localhost: asystent zna dane osobiste, nie wystawiamy go do sieci.
    # Krótki limit zamykania: otwarte WebSockety nie mogą blokować Ctrl+C.
    uvicorn.run(app, host="127.0.0.1", port=args.port, timeout_graceful_shutdown=2)


if __name__ == "__main__":
    main()
