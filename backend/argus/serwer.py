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
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from argus.graf.model import Graf
from argus.mozg import Mozg
from argus.rozmowa import Rozmowa
from argus.swiat import Swiat
from argus.wiedza.szukaj import Wyszukiwarka
from argus.wybor_mozgu import OPISY, WyborMozgu

logger = logging.getLogger(__name__)

# Serwer jest tylko lokalny, więc tylko takie nazwy hosta mogą się pojawić w Host i Origin.
HOSTY_LOKALNE = ("localhost", "127.0.0.1")
_ORIGIN_LOKALNY = {"localhost", "127.0.0.1", "::1"}


def origin_dozwolony(origin: str | None) -> bool:
    """Brak Origin (klient spoza przeglądarki) albo lokalna nazwa hosta, dowolny port.

    Przeglądarka dokłada Origin do każdego WebSocketu, a WebSocket nie podlega polityce
    CORS, więc bez tej kontroli dowolna strona w sieci mogłaby gadać z naszym serwerem.
    """
    if origin is None:
        return True
    try:
        return urlsplit(origin).hostname in _ORIGIN_LOKALNY
    except ValueError:
        return False


def utworz_aplikacje(
    fabryka_mozgu: Callable[[], Mozg],
    swiat: Swiat,
    frontend: Path | None = None,
    wyszukiwarka: Wyszukiwarka | None = None,
    graf: Graf | None = None,
    wybor_mozgu: WyborMozgu | None = None,
) -> FastAPI:
    """wybor_mozgu: gdy podany, HUD może przełączać mózg (zdarzenie i polecenie `mozg`)."""
    app = FastAPI(title="A.R.G.U.S")
    # Ochrona przed DNS rebindingiem: obca nazwa w nagłówku Host dostaje 400
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(HOSTY_LOKALNE))

    @app.middleware("http")
    async def tylko_swoje_strony(request: Request, call_next):
        """Odpowiedzi /api/* nie dla obcych stron (np. <script src=...> zdradza, czy ścieżka jest w indeksie).

        Zapytania bez Origin (curl, ten sam adres) i z Sec-Fetch-Site same-origin/same-site/none
        przechodzą, w tym HUD przez proxy Vite.
        """
        if request.url.path.startswith("/api/") and (
            request.headers.get("sec-fetch-site") == "cross-site"
            or not origin_dozwolony(request.headers.get("origin"))
        ):
            return JSONResponse({"detail": "Obce pochodzenie zapytania"}, status_code=403)
        return await call_next(request)

    @app.get("/api/zdrowie")
    def zdrowie():
        return {"status": "ok"}

    @app.get("/api/swiat")
    def dane_swiata():
        return swiat.do_json()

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
        if not origin_dozwolony(ws.headers.get("origin")):
            await ws.close(code=1008)  # naruszenie polityki: obca strona w przeglądarce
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
            fabryka_mozgu(), swiat, wyslij, zegar=time.monotonic, wyszukiwarka=wyszukiwarka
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
                    "tekst": f"Mózg: {etykieta} ({opis})" if opis else f"Mózg: {etykieta}",
                    "rodzaj": "ok",
                }
            )

        # Mózg tego połączenia (inna karta może w tym czasie wybrać inny)
        aktualny_mozg = wybor_mozgu.aktualny if wybor_mozgu else None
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
                else:
                    await wyslij({"typ": "blad", "tekst": "Nieznane polecenie."})
        finally:
            # Zerwane połączenie: anulujemy trwającą odpowiedź (to zatrzymuje mózg)
            for zadanie in list(zadania):
                zadanie.cancel()
            await asyncio.gather(*zadania, return_exceptions=True)

    # Na końcu, żeby montaż pod "/" nie przykrył /api ani /ws
    if frontend is not None:
        app.mount("/", StaticFiles(directory=frontend, html=True), name="frontend")
    return app
