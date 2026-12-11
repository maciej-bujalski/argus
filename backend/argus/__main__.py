"""Punkt wejścia: uv run argus [--mozg lokalny|router|ollama|claude|atrapa] [--model NAZWA] [--port 8765]
[--demo|--no-demo] [--embedder hash|st] [--katalog ~/.argus]."""

import argparse
import re
import socket
import threading
import time
import tomllib
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from argus.agent.audyt import Audyt
from argus.metryki import Metryki
from argus.agent.narzedzia import zbuduj_narzedzia
from argus.chmura import DostepChmury
from argus.dostep import DostepDomowy, adres_w_sieci, klucz_dostepu
from argus.tls import przygotuj_certyfikaty
from argus.demo import generuj_swiat_demo, ustawienia_demo
from argus.glos.rozpoznawanie import (
    Rozpoznawacz, RozpoznawaczFasterWhisper, RozpoznawaczGroq, RozpoznawaczWhisper, faster_whisper_niedostepny,
    whisper_niedostepny,
)
from argus.graf.budowa import zbuduj_graf
from argus.graf.model import Graf
from argus.mozg import ADRES_OLLAMY, MODEL_OLLAMY, Mozg, MozgAtrapa, MozgClaude, MozgLokalny, MozgOllama
from argus.router import MozgRouter, wczytaj_klucze
from argus.serwer import utworz_aplikacje
from argus.swiat import Swiat
from argus.wiedza.embeddingi import Embedder, EmbedderHash, EmbedderST
from argus.wiedza.indeks import Indeks
from argus.wiedza.skaner import MAKS_ROZMIAR, Pominiete, skanuj
from argus.wiedza.swiat_indeksu import liczebnik, swiat_z_indeksu
from argus.wiedza.szukaj import PROG_WEKTOR, Wyszukiwarka, tryb_dla_embeddera
from argus.wiedza.ustawienia import Ustawienia, wczytaj_ustawienia
from argus.wybor_mozgu import WyborMozgu, sprawdz_claude, sprawdz_ollame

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
    parser.add_argument(
        "--mozg",
        choices=["lokalny", "router", "ollama", "claude", "atrapa"],
        default=None,
        help="mózg na start (bez flagi: ostatnio wybrany w HUD, a na początku lokalny). "
        "lokalny: cytuje Twoje dokumenty bez modelu; router: darmowe modele w chmurze po kolei "
        "(klucze w ~/.argus/klucze.json); ollama: model lokalny w Ollamie (domyślnie Bielik); "
        "claude: Claude Code CLI (zużywa limit subskrypcji)",
    )
    parser.add_argument(
        "--model",
        default=None,
        help=f"nazwa modelu (claude: sonnet; ollama: {MODEL_OLLAMY})",
    )
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument(
        "--rozpoznawanie",
        choices=["auto", "whisper", "faster-whisper", "groq", "przegladarka"],
        default="auto",
        help="rozpoznawanie mowy: whisper (lokalnie, MLX na Macu), faster-whisper (CPU serwera), "
        "groq (nagranie idzie do Groq), przegladarka (Chrome, w chmurze Google); "
        "auto: whisper na Macu albo faster-whisper z --chmura, jeśli są zainstalowane",
    )
    parser.add_argument(
        "--siec-domowa",
        action="store_true",
        help="dostęp z telefonu i tabletu w sieci domowej (z kluczem dostępu); bez flagi tylko ten komputer",
    )
    parser.add_argument(
        "--https",
        action="store_true",
        help="z --siec-domowa: szyfrowane połączenie (własny certyfikat w ~/.argus/tls); "
        "na telefonie działa wtedy mikrofon i instalacja jako aplikacja",
    )
    parser.add_argument(
        "--chmura",
        action="store_true",
        help="serwer w chmurze za `tailscale serve`: bez demo, mózg Darmowe, wpuszcza tylko loginy "
        "Tailscale z sekcji [chmura] w ustawienia.toml",
    )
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
    args = parser.parse_args(argv)
    if args.chmura:
        args.demo = False  # na serwerze tylko mój świat
    return args


def skroc_sciezke(sciezka: Path) -> str:
    """Ścieżka z ~ zamiast katalogu domowego (podpowiedzi w HUD nie pokazują nazwy konta)."""
    try:
        return "~/" + str(sciezka.relative_to(Path.home()))
    except ValueError:
        return str(sciezka)


def zbuduj_wybor(args: argparse.Namespace, swiat: Swiat) -> WyborMozgu:
    """Mózgi do wyboru w HUD. --model dotyczy mózgu z --mozg; pozostałe mają swoje domyślne modele."""
    model_ollamy = args.model if args.mozg == "ollama" and args.model else MODEL_OLLAMY
    model_claude = args.model if args.mozg == "claude" and args.model else "sonnet"
    plik_kluczy = args.katalog / "klucze.json"

    def bielik() -> MozgOllama:
        return MozgOllama(model=model_ollamy, wlasciciel=swiat.wlasciciel)

    def router() -> MozgRouter:
        # Bielik na końcu kolejki, jeśli Ollama działa: bez limitów i bez wysyłania dokumentów w sieć
        zapas = bielik() if sprawdz_ollame(ADRES_OLLAMY, model_ollamy) is None else None
        return MozgRouter.z_kluczy(wczytaj_klucze(plik_kluczy), zapas, swiat.wlasciciel)

    def sprawdz_router() -> str | None:
        if wczytaj_klucze(plik_kluczy):
            return None
        return f"Brak kluczy API. Dodaj np. klucz Groq do {skroc_sciezke(plik_kluczy)}"

    tworcy: dict[str, Callable[[], Mozg]] = {
        "lokalny": MozgLokalny,
        "router": router,
        "ollama": bielik,
        "claude": lambda: MozgClaude(model=model_claude, wlasciciel=swiat.wlasciciel),
    }
    if args.mozg == "atrapa":
        tworcy["atrapa"] = MozgAtrapa  # tylko na wyraźne życzenie (testy e2e)
    sprawdz = {
        "router": sprawdz_router,
        "ollama": lambda: sprawdz_ollame(ADRES_OLLAMY, model_ollamy),
        "claude": sprawdz_claude,
    }
    if args.chmura:
        # Bielik potrzebuje mocnej karty, a Claude zalogowanego CLI: na darmowym serwerze ich nie ma
        sprawdz["ollama"] = sprawdz["claude"] = lambda: "Niedostępny na serwerze w chmurze (działa na Macu)"
    plik = args.katalog / "mozg.json"
    if args.mozg:
        return WyborMozgu(tworcy, args.mozg, plik, sprawdz)
    wybor = WyborMozgu.z_pliku(tworcy, plik, "router" if args.chmura else "lokalny", sprawdz=sprawdz)
    if args.chmura and wybor.powod_niedostepnosci(wybor.aktualny) and wybor.aktualny != "router":
        wybor.aktualny = "router"  # zapisany wybór (np. Bielik) nie działa na serwerze
    return wybor


def zbuduj_fabryke(args: argparse.Namespace, swiat: Swiat) -> Callable[[], Mozg]:
    return zbuduj_wybor(args, swiat).utworz


ROZMIAR_MODELI = {"BAAI/bge-m3": "~2,2 GB", "intfloat/multilingual-e5-small": "~0,5 GB"}


def model_w_cache(model: str) -> bool | None:
    """Czy model jest już w cache Hugging Face; None, gdy nie da się tego sprawdzić."""
    try:
        from huggingface_hub import try_to_load_from_cache
        wynik = try_to_load_from_cache(model, "config.json")
    except Exception:  # noqa: BLE001 - brak biblioteki albo nietypowy cache
        return None
    return isinstance(wynik, str)


def ostrzezenia_o_modelu(model: str) -> None:
    """Ostrzeżenia przed załadowaniem modelu ST: pobieranie i brak skalibrowanego progu."""
    w_cache = model_w_cache(model)
    if w_cache is not True:
        rozmiar = f" ({ROZMIAR_MODELI[model]})" if model in ROZMIAR_MODELI else ""
        warunek = "" if w_cache is False else ", jeśli brak w cache"
        print(f"Pierwsze uruchomienie pobiera model {model}{rozmiar} do cache HF{warunek}.")
    if model not in PROG_WEKTOR:
        print("Ostrzeżenie: model bez skalibrowanego progu – pytania spoza świata mogą dostawać źródła.")


def wybierz_embedder(nazwa: str, model: str) -> Embedder:
    """`st` ładujemy od razu, żeby brak biblioteki wyszedł przy starcie, a nie przy pytaniu."""
    if nazwa == "hash":
        return EmbedderHash()
    ostrzezenia_o_modelu(model)
    try:
        embedder = EmbedderST(model)
        embedder.wymiar  # wymusza załadowanie modelu
        return embedder
    except Exception as blad:  # noqa: BLE001 - także OSError, błędy sieci i uszkodzony cache modelu
        print(f"Ostrzeżenie: nie mogę załadować modelu ({blad}). Używam prostszych embeddingów (hash).")
        return EmbedderHash()


def ostrzezenie_o_pominietych(p: Pominiete) -> str | None:
    """Linia dla użytkownika o plikach, których nie ma w indeksie przez rozmiar albo uprawnienia."""
    czesci = []
    if p.duze:
        czesci.append(f"{p.duze} za dużych (powyżej {MAKS_ROZMIAR // (1024 * 1024)} MB)")
    if p.bez_dostepu:
        czesci.append(f"{p.bez_dostepu} bez dostępu (brak uprawnień lub plik zniknął)")
    return f"Ostrzeżenie: pominięto pliki: {', '.join(czesci)}." if czesci else None


def zindeksuj_swiat(
    ustawienia: Ustawienia, plik_indeksu: Path, embedder: Embedder
) -> tuple[Swiat, Wyszukiwarka, Graf]:
    """Indeksacja przyrostowa przy starcie (niezmienione pliki są pomijane), graf wiedzy i świat z indeksu."""
    plik_indeksu.parent.mkdir(parents=True, exist_ok=True)
    indeks = Indeks(plik_indeksu)
    start = time.monotonic()
    pominiete = Pominiete()
    stat = indeks.zindeksuj(skanuj(ustawienia, pominiete), embedder)
    czas = f"{time.monotonic() - start:.1f}".replace(".", ",")
    print(
        f"Zindeksowano: {stat.nowe} nowych, {stat.zmienione} zmienionych, {stat.usuniete} usuniętych, "
        f"{stat.bez_zmian} bez zmian ({indeks.liczba_plikow()} plików, "
        f"{indeks.liczba_fragmentow()} fragmentów, {czas} s)."
    )
    ostrzezenie = ostrzezenie_o_pominietych(pominiete)
    if ostrzezenie:
        print(ostrzezenie)
    for blad in stat.bledy:
        print(f"Pominięto: {blad}")
    if stat.maski:
        print("Zamaskowano dane wrażliwe: " + ", ".join(f"{k} {v}" for k, v in sorted(stat.maski.items())))
    graf = zbuduj_graf_przy_starcie(indeks)
    swiat = swiat_z_indeksu(indeks, ustawienia.wlasciciel, liczba_polaczen=len(graf.relacje))
    return swiat, Wyszukiwarka(indeks, embedder, tryb_dla_embeddera(embedder)), graf


def zbuduj_graf_przy_starcie(indeks: Indeks) -> Graf:
    """Graf wiedzy z indeksu; błąd budowy nie zatrzymuje aplikacji (wtedy graf jest pusty)."""
    start = time.monotonic()
    try:
        graf = zbuduj_graf(indeks)
    except Exception as blad:  # noqa: BLE001 - bez grafu reszta ARGUS-a działa normalnie
        print(f"Ostrzeżenie: nie udało się zbudować grafu wiedzy ({blad}). Sieć będzie pusta.")
        return Graf((), ())
    czas = f"{time.monotonic() - start:.1f}".replace(".", ",")
    pominiete = (
        f", pominięto {liczebnik(graf.pominiete_byty, 'byt', 'byty', 'bytów')} (limit)"
        if graf.pominiete_byty else ""
    )
    print(
        f"Graf wiedzy: {liczebnik(len(graf.byty), 'byt', 'byty', 'bytów')}, "
        f"{liczebnik(len(graf.relacje), 'relacja', 'relacje', 'relacji')} ({czas} s){pominiete}."
    )
    return graf


def nazwa_pliku_indeksu(demo: bool, embedder: Embedder) -> str:
    """Osobny plik na każdy embedder: awaryjny hash nie nadpisze indeksu modelu (a ten zostaje na kolejny start)."""
    slug = re.sub(r"[^a-z0-9]+", "-", embedder.nazwa.lower()).strip("-") or "model"
    return f"indeks-{'demo-' if demo else ''}{slug}.sqlite"


STARE_PLIKI_INDEKSU = ("indeks.sqlite", "indeks-demo.sqlite")


def podpowiedz_o_starych_indeksach(katalog: Path) -> None:
    """Indeksy sprzed podziału na embeddery nie są już używane; nie kasujemy ich za użytkownika."""
    stare = [n for n in STARE_PLIKI_INDEKSU if (katalog / n).exists()]
    if stare:
        print(f"Wskazówka: {', '.join(stare)} w {katalog} są nieużywane (indeksy mają teraz nazwę "
              "z modelem) i mogą zawierać niezamaskowane dane; możesz je usunąć.")


def przygotuj_swiat(args: argparse.Namespace) -> tuple[Swiat, Wyszukiwarka | None, Graf | None]:
    if args.demo:
        ustawienia = replace(ustawienia_demo(), wlasciciel=WLASCICIEL_DEMO)
    else:
        plik = args.katalog / "ustawienia.toml"
        try:
            ustawienia = wczytaj_ustawienia(plik)
        except (ValueError, tomllib.TOMLDecodeError, OSError) as blad:
            print(f"Błąd w pliku ustawień {plik}: {blad}")
            raise SystemExit(2) from None
        if not ustawienia.foldery:
            print(
                f"Brak folderów w {args.katalog / 'ustawienia.toml'}: świat jest pusty. "
                "Dodaj sekcje [[folder]] (sciezka, obszar), żeby ARGUS poznał Twoje dokumenty."
            )
    embedder = wybierz_embedder(args.embedder, ustawienia.model)
    plik_indeksu = args.katalog / nazwa_pliku_indeksu(args.demo, embedder)
    podpowiedz_o_starych_indeksach(args.katalog)
    try:
        return zindeksuj_swiat(ustawienia, plik_indeksu, embedder)
    except Exception as blad:  # noqa: BLE001 - bez indeksu nadal da się porozmawiać
        print(f"Ostrzeżenie: indeksowanie nie powiodło się ({blad}). Uruchamiam świat bez pamięci wiedzy.")
        if args.demo:
            return generuj_swiat_demo(), None, None
        # Własny świat nie może udawać fikcyjnej Ady: pusty świat z nazwą właściciela
        return swiat_z_indeksu(Indeks(":memory:"), ustawienia.wlasciciel), None, None


def main(argv: list[str] | None = None) -> None:
    import uvicorn

    args = parsuj_argumenty(argv)
    if args.https and not args.siec_domowa:
        print("--https działa razem z --siec-domowa (ten komputer łączy się z ARGUS-em bez szyfrowania, lokalnie).")
        raise SystemExit(2)
    if args.chmura and args.siec_domowa:
        print("--chmura i --siec-domowa wykluczają się (w chmurze dostęp daje Tailscale).")
        raise SystemExit(2)
    chmura = przygotuj_chmure(args) if args.chmura else None
    swiat, wyszukiwarka, graf = przygotuj_swiat(args)
    frontend = DIST if DIST.is_dir() else None
    wybor = zbuduj_wybor(args, swiat)
    dostep = przygotuj_dostep(args, frontend is not None) if args.siec_domowa else None
    rozpoznawacz = przygotuj_rozpoznawanie(args.rozpoznawanie, args.katalog / "klucze.json", args.chmura)
    app = utworz_aplikacje(
        wybor.utworz, swiat, frontend, wyszukiwarka, graf, wybor_mozgu=wybor, dostep=dostep, chmura=chmura,
        # Agent: notatki zapisuje tylko w ~/.argus/workspace, każde wywołanie narzędzia trafia do audytu
        narzedzia_agenta=lambda: zbuduj_narzedzia(wyszukiwarka, args.katalog / "workspace"),
        audyt=Audyt(args.katalog / "audyt.jsonl"),
        # demo ma osobne metryki, żeby klikanie po świecie Ady nie mieszało się z Twoim użyciem
        rozpoznawacz=rozpoznawacz,
        metryki=Metryki(args.katalog / ("metryki-demo.sqlite" if args.demo else "metryki.sqlite")),
    )
    # Domyślnie tylko localhost: asystent zna dane osobiste. Sieć domowa tylko na życzenie i z kluczem.
    # Krótki limit zamykania: otwarte WebSockety nie mogą blokować Ctrl+C.
    host = "0.0.0.0" if dostep else "127.0.0.1"
    tls = {}
    if dostep and dostep.certyfikat_urzedu:
        katalog = dostep.certyfikat_urzedu.parent
        tls = {"ssl_certfile": str(katalog / "serwer.pem"), "ssl_keyfile": str(katalog / "serwer.key")}
    # Bez logu zapytań w sieci domowej (pierwsza linia zawierałaby ?klucz=) i w chmurze (ścieżki źródeł w logach serwera)
    access_log = dostep is None and chmura is None
    uvicorn.run(app, host=host, port=args.port, timeout_graceful_shutdown=2, access_log=access_log, **tls)


def przygotuj_rozpoznawanie(tryb: str, plik_kluczy: Path, chmura: bool = False) -> Rozpoznawacz | None:
    """Rozpoznawanie na serwerze albo None (HUD używa wtedy rozpoznawania w przeglądarce)."""
    if tryb == "przegladarka":
        return None
    if tryb == "groq":
        klucz = wczytaj_klucze(plik_kluczy).get("groq")
        if not klucz:
            print(f"Rozpoznawanie przez Groq potrzebuje klucza groq w {skroc_sciezke(plik_kluczy)}.")
            raise SystemExit(2)
        print("Rozpoznawanie mowy: Whisper w Groq (nagrania wychodzą do Groq, który nie uczy na danych).")
        return RozpoznawaczGroq(klucz[0])
    if tryb == "faster-whisper" or (tryb == "auto" and chmura):
        powod = faster_whisper_niedostepny()
        if powod:
            print(f"Rozpoznawanie mowy: przeglądarka (faster-whisper niedostępny: {powod}).")
            return None
        cpu = RozpoznawaczFasterWhisper()
        print(f"Rozpoznawanie mowy: faster-whisper na CPU ({cpu.model}).")
        threading.Thread(target=cpu.rozgrzej, daemon=True).start()
        return cpu
    powod = whisper_niedostepny()
    if powod and powod.startswith("Brak biblioteki"):
        print(f"Rozpoznawanie mowy: przeglądarka (Whisper niedostępny: {powod}).")
        return None
    rozpoznawacz = RozpoznawaczWhisper()
    print(f"Rozpoznawanie mowy: Whisper lokalnie ({rozpoznawacz.model}).")
    # model ładuje się w tle, żeby start serwera nie czekał (przy pierwszym razie także pobiera ~0,5 GB)
    threading.Thread(target=rozpoznawacz.rozgrzej, daemon=True).start()
    return rozpoznawacz


def przygotuj_chmure(args: argparse.Namespace) -> DostepChmury:
    """Dostęp w trybie chmury z sekcji [chmura]; bez listy loginów serwer nie wystartuje."""
    plik = args.katalog / "ustawienia.toml"
    try:
        ustawienia = wczytaj_ustawienia(plik)
    except (ValueError, tomllib.TOMLDecodeError, OSError) as blad:
        print(f"Błąd w pliku ustawień {plik}: {blad}")
        raise SystemExit(2) from None
    if ustawienia.chmura is None:
        print(f"Tryb chmury potrzebuje sekcji [chmura] w {plik} (adres w tailnecie i lista dozwoleni).")
        raise SystemExit(2)
    if not ustawienia.chmura.dozwoleni:
        print(f"Pusta lista dozwoleni w [chmura] ({plik}): nikt nie mógłby wejść. Dodaj swój login Tailscale.")
        raise SystemExit(2)
    print(f"Chmura: ARGUS za tailscale serve, adres https://{ustawienia.chmura.adres}, "
          f"dozwolone loginy: {len(ustawienia.chmura.dozwoleni)}.")
    return DostepChmury(hosty=(ustawienia.chmura.adres,), dozwoleni=frozenset(ustawienia.chmura.dozwoleni))


def przygotuj_dostep(args: argparse.Namespace, jest_frontend: bool) -> DostepDomowy:
    """Klucz dostępu i adres dla telefonu; wypisuje, co otworzyć na drugim urządzeniu."""
    klucz = klucz_dostepu(args.katalog / "klucz_dostepu")
    adres = adres_w_sieci()
    hosty = tuple(h for h in (adres, f"{socket.gethostname().split('.')[0]}.local") if h)
    urzad = None
    if args.https:
        try:
            urzad = przygotuj_certyfikaty(args.katalog / "tls", hosty).urzad
        except (OSError, RuntimeError) as blad:
            print(f"Nie udało się przygotować certyfikatu HTTPS ({blad}). Czy jest zainstalowany openssl?")
            raise SystemExit(2) from None
    schemat = "https" if urzad else "http"
    print("Sieć domowa: ARGUS słucha też w sieci lokalnej. Na telefonie otwórz (adres zawiera klucz, nie udostępniaj go):")
    print(f"  {schemat}://{adres or '<adres-IP-tego-komputera>'}:{args.port}/?klucz={klucz}")
    if urzad:
        print(f"  Za pierwszym razem telefon ostrzeże o nieznanym certyfikacie. Pobierz wtedy {schemat}://{adres}:{args.port}"
              "/certyfikat-argus.crt i zainstaluj go jako zaufany (instrukcja w README, sekcja „Telefon jako aplikacja”).")
    else:
        print("  Połączenie nie jest szyfrowane: mikrofon w przeglądarce telefonu działa tylko przez HTTPS "
              "(uruchom z --https), bez tego pytania się wpisuje.")
    print("  Żeby unieważnić klucz, usuń ~/.argus/klucz_dostepu i uruchom ARGUS-a ponownie.")
    if not jest_frontend:
        print("Ostrzeżenie: brak zbudowanego HUD-a (frontend/dist). Zbuduj go: cd frontend && npm run build")
    return DostepDomowy(hosty=hosty, klucz=klucz, certyfikat_urzedu=urzad)


if __name__ == "__main__":
    main()
