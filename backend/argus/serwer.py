"""Serwer ARGUS-a: API HTTP, kanał WebSocket rozmowy i (opcjonalnie) zbudowany HUD.

Uruchomienie: uv run argus (patrz argus/__main__.py).
"""

import asyncio
import json
import logging
import time
from collections.abc import Callable
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles

from argus.mozg import Mozg
from argus.rozmowa import Rozmowa
from argus.swiat import Swiat

logger = logging.getLogger(__name__)


def utworz_aplikacje(
    fabryka_mozgu: Callable[[], Mozg],
    swiat: Swiat,
    frontend: Path | None = None,
) -> FastAPI:
    app = FastAPI(title="A.R.G.U.S")

    @app.get("/api/zdrowie")
    def zdrowie():
        return {"status": "ok"}

    @app.get("/api/swiat")
    def dane_swiata():
        return swiat.do_json()

    @app.websocket("/ws")
    async def kanal(ws: WebSocket):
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
        rozmowa = Rozmowa(fabryka_mozgu(), swiat, wyslij, zegar=time.monotonic)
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

        try:
            while True:
                try:
                    wiadomosc = json.loads(await ws.receive_text())
                except WebSocketDisconnect:
                    break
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
