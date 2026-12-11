"""Serwer ARGUS-a: API HTTP, kanał WebSocket rozmowy i (opcjonalnie) zbudowany HUD.

Uruchomienie: uv run argus (patrz argus/__main__.py).
"""

import asyncio
import json
import logging
import time
from collections.abc import Callable
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from argus.agent.audyt import Audyt
from argus.agent.narzedzia import Narzedzie
from argus.agent.sesja import SesjaAgenta
from argus.chmura import NAGLOWEK_LOGINU, DostepChmury, login_dozwolony
from argus.dostep import COOKIE, DostepDomowy, ciasteczko_poprawne, klucz_poprawny, wartosc_ciasteczka, z_tego_komputera
from argus.glos.rozpoznawanie import (
    CZESTOTLIWOSC, MAKS_SEKUND, BladNagrania, BladRozpoznawania, Rozpoznawacz, dekoduj_pcm,
)
from argus.graf.model import Graf
from argus.metryki import Metryki
from argus.mozg import Mozg
from argus.rozmowa import Rozmowa
from argus.swiat import Swiat
from argus.wiedza.szukaj import Wyszukiwarka
from argus.wybor_mozgu import OPISY, WyborMozgu

logger = logging.getLogger(__name__)

# Serwer jest tylko lokalny, więc tylko takie nazwy hosta mogą się pojawić w Host i Origin.
HOSTY_LOKALNE = ("localhost", "127.0.0.1")
_ORIGIN_LOKALNY = {"localhost", "127.0.0.1", "::1"}


def origin_dozwolony(origin: str | None, dodatkowe: tuple[str, ...] = ()) -> bool:
    """Brak Origin (klient spoza przeglądarki) albo lokalna nazwa hosta, dowolny port.

    Przeglądarka dokłada Origin do każdego WebSocketu, a WebSocket nie podlega polityce
    CORS, więc bez tej kontroli dowolna strona w sieci mogłaby gadać z naszym serwerem.
    """
    if origin is None:
        return True
    try:
        host = urlsplit(origin).hostname
        return host in _ORIGIN_LOKALNY or host in dodatkowe
    except ValueError:
        return False


def utworz_aplikacje(
    fabryka_mozgu: Callable[[], Mozg],
    swiat: Swiat,
    frontend: Path | None = None,
    wyszukiwarka: Wyszukiwarka | None = None,
    graf: Graf | None = None,
    wybor_mozgu: WyborMozgu | None = None,
    dostep: DostepDomowy | None = None,
    narzedzia_agenta: Callable[[], list[Narzedzie]] | None = None,
    audyt: Audyt | None = None,
    metryki: Metryki | None = None,
    rozpoznawacz: Rozpoznawacz | None = None,
    chmura: DostepChmury | None = None,
) -> FastAPI:
    """wybor_mozgu: gdy podany, HUD może przełączać mózg (zdarzenie i polecenie `mozg`).
    dostep: tryb sieci domowej (inne urządzenia z kluczem dostępu); bez niego tylko ten komputer.
    chmura: serwer za `tailscale serve`, wpuszcza tylko loginy z listy (wyklucza się z `dostep`)."""
    if chmura and dostep:
        raise ValueError("Tryb chmury i sieci domowej wykluczają się")
    app = FastAPI(title="A.R.G.U.S")
    hosty_domowe = dostep.hosty if dostep else chmura.hosty if chmura else ()

    def wpuszczony(adres: str | None, ciasteczko: str | None, login: str | None = None) -> bool:
        if chmura:
            # za Tailscale każde zapytanie przychodzi z pętli, więc adres o niczym nie świadczy
            return login_dozwolony(login, chmura)
        return dostep is None or z_tego_komputera(adres) or ciasteczko_poprawne(ciasteczko, dostep)

    @app.middleware("http")
    async def tylko_moje_konto(request: Request, call_next):
        """Tryb chmury: bez loginu Tailscale z listy tylko /api/zdrowie (healthcheck Dockera)."""
        if chmura and request.url.path != "/api/zdrowie" and not wpuszczony(None, None, request.headers.get(NAGLOWEK_LOGINU)):
            return PlainTextResponse("Brak dostępu. Wejdź z urządzenia zalogowanego do swojego tailnetu.", status_code=401)
        return await call_next(request)

    @app.middleware("http")
    async def klucz_dla_innych_urzadzen(request: Request, call_next):
        """W sieci domowej: telefon raz podaje ?klucz=..., potem wystarcza ciasteczko."""
        adres = request.client.host if request.client else None
        if dostep is None or z_tego_komputera(adres):
            return await call_next(request)
        podany = request.query_params.get("klucz")
        if podany is not None:
            if not klucz_poprawny(podany, dostep):
                return PlainTextResponse("Zły klucz dostępu.", status_code=401)
            # "/" + bez wiodących ukośników: ścieżka "//obcy.example/" nie może dać przekierowania na obcy adres
            odpowiedz = RedirectResponse("/" + request.url.path.lstrip("/"), status_code=303)
            odpowiedz.set_cookie(
                COOKIE, wartosc_ciasteczka(dostep.klucz), max_age=30 * 24 * 3600, httponly=True, samesite="strict",
                secure=request.url.scheme == "https",  # przez HTTPS ciasteczko nie wyjdzie zwykłym HTTP
            )
            return odpowiedz
        if not wpuszczony(adres, request.cookies.get(COOKIE)):
            return PlainTextResponse(
                "Brak dostępu. Otwórz adres z kluczem, który ARGUS wypisał przy starcie (…/?klucz=…).",
                status_code=401,
            )
        return await call_next(request)

    @app.middleware("http")
    async def tylko_swoje_strony(request: Request, call_next):
        """Odpowiedzi /api/* nie dla obcych stron (np. <script src=...> zdradza, czy ścieżka jest w indeksie).

        Zapytania bez Origin (curl, ten sam adres) i z Sec-Fetch-Site same-origin/same-site/none
        przechodzą, w tym HUD przez proxy Vite.
        """
        if request.url.path.startswith("/api/") and (
            request.headers.get("sec-fetch-site") == "cross-site"
            or not origin_dozwolony(request.headers.get("origin"), hosty_domowe)
        ):
            return JSONResponse({"detail": "Obce pochodzenie zapytania"}, status_code=403)
        return await call_next(request)

    # Dodany na końcu, więc działa jako pierwszy. Ochrona przed DNS rebindingiem: obca nazwa w Host dostaje 400
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=[*HOSTY_LOKALNE, *hosty_domowe])

    @app.get("/certyfikat-argus.crt")
    def certyfikat_urzedu():
        """Tryb HTTPS: certyfikat urzędu ARGUS-a do zainstalowania na telefonie (sam certyfikat, bez klucza)."""
        if dostep is None or dostep.certyfikat_urzedu is None or not dostep.certyfikat_urzedu.exists():
            raise HTTPException(status_code=404)
        return FileResponse(dostep.certyfikat_urzedu, media_type="application/x-x509-ca-cert",
                            filename="certyfikat-argus.crt")

    @app.get("/api/zdrowie")
    def zdrowie():
        return {"status": "ok"}

    @app.get("/api/swiat")
    def dane_swiata():
        return swiat.do_json()

    @app.get("/api/glos")
    def glos():
        """Którego rozpoznawania mowy używa HUD: lokalny Whisper albo przeglądarka."""
        if rozpoznawacz is None:
            return {"rozpoznawanie": "przegladarka", "model": None}
        return {"rozpoznawanie": rozpoznawacz.nazwa, "model": rozpoznawacz.model}

    @app.post("/api/rozpoznaj")
    async def rozpoznaj(request: Request):
        """Surowe próbki float32 16 kHz mono -> tekst (lokalny Whisper albo, gdy tak ustawiono, Groq)."""
        if rozpoznawacz is None:
            raise HTTPException(status_code=404, detail="Lokalne rozpoznawanie mowy jest wyłączone.")
        if not getattr(rozpoznawacz, "gotowy", True):
            raise HTTPException(status_code=503, detail="Model mowy się ładuje, spróbuj za chwilę.")
        limit = CZESTOTLIWOSC * MAKS_SEKUND * 4
        za_dlugie = HTTPException(status_code=413, detail=f"Nagranie jest za długie (max {MAKS_SEKUND} s).")
        try:
            deklarowana = int(request.headers.get("content-length") or 0)
        except ValueError:
            raise HTTPException(status_code=400, detail="Zły nagłówek Content-Length.") from None
        if deklarowana > limit:
            raise za_dlugie
        # czytamy po kawałku i przerywamy po limicie (nagłówek może kłamać albo go nie być)
        bufor = bytearray()
        async for kawalek in request.stream():
            bufor += kawalek
            if len(bufor) > limit:
                raise za_dlugie
        bajty = bytes(bufor)
        try:
            probki = dekoduj_pcm(bajty)
        except BladNagrania as e:
            raise HTTPException(status_code=400, detail=str(e)) from None
        start = time.monotonic()
        try:
            tekst = await asyncio.to_thread(rozpoznawacz.rozpoznaj, probki)
        except BladRozpoznawania as e:
            raise HTTPException(status_code=502, detail=str(e)) from None
        return {"tekst": tekst, "czas_s": round(time.monotonic() - start, 2)}

    puste_metryki = Metryki(":memory:")  # gdy metryki są wyłączone: jedna pusta baza zamiast nowej przy każdym zapytaniu

    @app.get("/api/metryki")
    def dane_metryk():
        """Widok Dane: użycie (z metryk) i świat wiedzy (z indeksu)."""
        podsumowanie = (metryki or puste_metryki).podsumowanie(time.time())
        statystyki = wyszukiwarka.indeks.pliki_statystyki() if wyszukiwarka else []
        obszary: dict[str, dict] = {}
        for wzgledna, obszar, fragmenty, _mtime in statystyki:
            o = obszary.setdefault(obszar, {"obszar": obszar, "pliki": 0, "fragmenty": 0})
            o["pliki"] += 1
            o["fragmenty"] += fragmenty
        typy: dict[str, int] = {}
        for wzgledna, *_ in statystyki:
            roz = Path(wzgledna).suffix.lower().lstrip(".") or "bez rozszerzenia"
            typy[roz] = typy.get(roz, 0) + 1
        podsumowanie["swiat"] = {
            "obszary": sorted(obszary.values(), key=lambda o: (-o["pliki"], o["obszar"])),
            "typy": [{"typ": t, "pliki": n} for t, n in sorted(typy.items(), key=lambda x: (-x[1], x[0]))],
        }
        return podsumowanie

    @app.get("/api/graf")
    def dane_grafu():
        return (graf or Graf((), ())).do_json()

    @app.get("/api/zrodlo")
    def zrodlo(sciezka: str):
        # Tylko wyszukanie po kluczu w indeksie: ścieżka z zapytania nigdy nie trafia na dysk
        tekst = wyszukiwarka.indeks.tekst_pliku(sciezka) if wyszukiwarka else None
        if tekst is None:
            raise HTTPException(status_code=404, detail="Nie ma takiego źródła")
        return {"sciezka": sciezka, "tekst": tekst}

    @app.websocket("/ws")
    async def kanal(ws: WebSocket):
        if not origin_dozwolony(ws.headers.get("origin"), hosty_domowe):
            await ws.close(code=1008)  # naruszenie polityki: obca strona w przeglądarce
            return
        if not wpuszczony(ws.client.host if ws.client else None, ws.cookies.get(COOKIE), ws.headers.get(NAGLOWEK_LOGINU)):
            await ws.close(code=1008)  # inne urządzenie bez klucza dostępu
            return
        await ws.accept()
        blokada = asyncio.Lock()  # jedno wysyłanie naraz (odbiór i odpowiedź piszą równolegle)

        async def wyslij(zdarzenie: dict) -> None:
            # Odpowiedź w tle może skończyć się po zerwaniu połączenia: to nie błąd
            try:
                async with blokada:
                    await ws.send_json(zdarzenie)
            except (WebSocketDisconnect, RuntimeError):
                pass

        # Każde połączenie ma własną rozmowę i własny mózg (osobna sesja modelu)
        rozmowa = Rozmowa(
            fabryka_mozgu(), swiat, wyslij, zegar=time.monotonic, wyszukiwarka=wyszukiwarka,
            metryki=metryki, nazwa_mozgu=lambda: aktualny_mozg or "mozg",
        )
        zadania: set[asyncio.Task] = set()

        await wyslij({"typ": "stan", "stan": "czuwanie"})
        await wyslij(
            {
                "typ": "dziennik",
                "czas": time.strftime("%H:%M:%S"),
                "tekst": "Połączono z rdzeniem",
                "rodzaj": "ok",
            }
        )

        async def wyslij_mozg() -> None:
            # Sprawdzenie Ollamy to zapytanie HTTP: poza pętlą zdarzeń
            opcje = await asyncio.to_thread(wybor_mozgu.opcje)
            await wyslij({"typ": "mozg", "aktualny": aktualny_mozg, "opcje": opcje})

        async def zmien_mozg(nazwa: object) -> None:
            nonlocal aktualny_mozg
            if wybor_mozgu is None:
                await wyslij({"typ": "blad", "tekst": "Zmiana mózgu jest niedostępna."})
                return
            if rozmowa.stan == "mysle":
                await wyslij({"typ": "blad", "tekst": "Zmiana mózgu możliwa po odpowiedzi."})
                return
            if not isinstance(nazwa, str):
                await wyslij({"typ": "blad", "tekst": "Nieznany mózg."})
                return
            try:
                await asyncio.to_thread(wybor_mozgu.ustaw, nazwa)
            except ValueError as e:
                await wyslij({"typ": "blad", "tekst": str(e)})
                return
            rozmowa.zmien_mozg(wybor_mozgu.utworz(nazwa))
            aktualny_mozg = nazwa
            etykieta, opis = OPISY.get(nazwa, (nazwa, ""))
            await wyslij_mozg()
            await wyslij(
                {
                    "typ": "dziennik",
                    "czas": time.strftime("%H:%M:%S"),
                    "tekst": f"Mózg: {etykieta} · {opis}" if opis else f"Mózg: {etykieta}",
                    "rodzaj": "ok",
                }
            )

        # Mózg tego połączenia (inna karta może w tym czasie wybrać inny)
        aktualny_mozg = wybor_mozgu.aktualny if wybor_mozgu else None
        agent = SesjaAgenta(
            wyslij,
            lambda: wybor_mozgu.utworz(aktualny_mozg) if wybor_mozgu else fabryka_mozgu(),
            narzedzia_agenta,
            audyt,
            metryki=metryki,
            nazwa_mozgu=lambda: aktualny_mozg or "mozg",
        )
        if wybor_mozgu is not None:
            await wyslij_mozg()

        try:
            while True:
                ramka = await ws.receive()
                if ramka["type"] == "websocket.disconnect":
                    break
                try:
                    # Ramka binarna (bytes) nie jest poleceniem: zostaje None -> "Nieznane polecenie."
                    wiadomosc = json.loads(ramka["text"]) if ramka.get("text") is not None else None
                except json.JSONDecodeError:
                    wiadomosc = None
                typ = wiadomosc.get("typ") if isinstance(wiadomosc, dict) else None

                if typ == "zapytaj":
                    tekst = wiadomosc.get("tekst")
                    # Odpowiedź leci jako zadanie, żeby pętla dalej czytała (reset, koniec mowy)
                    zadanie = asyncio.create_task(
                        rozmowa.zapytaj(tekst if isinstance(tekst, str) else "")
                    )
                    zadania.add(zadanie)
                    zadanie.add_done_callback(zadania.discard)
                    await asyncio.sleep(0)  # niech zadanie zdąży zająć stan "mysle"
                elif typ == "reset":
                    await rozmowa.reset()
                elif typ == "mowienie_koniec":
                    await rozmowa.mowienie_koniec()
                elif typ == "mozg":
                    await zmien_mozg(wiadomosc.get("nazwa"))
                elif typ == "zadanie":
                    await agent.zlec(wiadomosc.get("tekst"))
                elif typ == "zgoda":
                    await agent.zgoda(wiadomosc.get("id"), wiadomosc.get("decyzja"))
                elif typ == "zadanie_stop":
                    await agent.stop()
                else:
                    await wyslij({"typ": "blad", "tekst": "Nieznane polecenie."})
        finally:
            # Zerwane połączenie: anulujemy trwającą odpowiedź (to zatrzymuje mózg)
            for zadanie in list(zadania):
                zadanie.cancel()
            await asyncio.gather(*zadania, return_exceptions=True)
            await agent.zamknij()

    # Na końcu, żeby montaż pod "/" nie przykrył /api ani /ws
    if frontend is not None:
        app.mount("/", StaticFiles(directory=frontend, html=True), name="frontend")
    return app
