"""Agent w jednym połączeniu WebSocket: zlecenie zadania, prośby o zgodę, zatrzymanie.

Pętla agenta jest synchroniczna (mózgi blokują), więc działa w osobnym wątku. Zdarzenia z wątku
wracają do pętli asyncio przez run_coroutine_threadsafe, a prośba o zgodę czeka na odpowiedź HUD-a
na obiekcie Future (bez odpowiedzi przez LIMIT_ZGODY_S traktujemy ją jak odmowę).
"""

import asyncio
import concurrent.futures
import logging
import time
from collections.abc import Awaitable, Callable

from argus.agent.audyt import Audyt
from argus.agent.narzedzia import Narzedzie
from argus.agent.petla import Agent
from argus.metryki import Metryki
from argus.mozg import Mozg, MozgAtrapa, MozgLokalny

logger = logging.getLogger(__name__)

LIMIT_ZGODY_S = 120
LIMIT_ZADANIA_TEKST = 2000


class SesjaAgenta:
    def __init__(
        self,
        wyslij: Callable[[dict], Awaitable[None]],
        fabryka_mozgu: Callable[[], Mozg],
        narzedzia: Callable[[], list[Narzedzie]] | None,
        audyt: Audyt | None = None,
        limit_zgody_s: float = LIMIT_ZGODY_S,
        metryki: "Metryki | None" = None,
        nazwa_mozgu: Callable[[], str] = lambda: "mozg",
    ):
        self.wyslij = wyslij
        self.fabryka_mozgu = fabryka_mozgu
        self.narzedzia = narzedzia
        self.audyt = audyt
        self.limit_zgody_s = limit_zgody_s
        self.metryki = metryki
        self.nazwa_mozgu = nazwa_mozgu
        self._agent: Agent | None = None
        self._zadanie: asyncio.Task | None = None
        self._prosby: dict[str, concurrent.futures.Future] = {}
        self._id_zadania = ""

    @property
    def trwa(self) -> bool:
        return self._zadanie is not None and not self._zadanie.done()

    async def _blad(self, tekst: str) -> None:
        await self.wyslij({"typ": "blad", "tekst": tekst})

    async def zlec(self, tekst: object) -> None:
        if self.narzedzia is None:
            await self._blad("Agent jest niedostępny w tej konfiguracji.")
            return
        if self.trwa:
            await self._blad("Zadanie już trwa. Zatrzymaj je albo poczekaj na koniec.")
            return
        tekst = tekst.strip() if isinstance(tekst, str) else ""
        if not tekst:
            await self._blad("Puste zadanie.")
            return
        if len(tekst) > LIMIT_ZADANIA_TEKST:
            await self._blad(f"Zadanie jest za długie (max {LIMIT_ZADANIA_TEKST} znaków).")
            return
        mozg = self.fabryka_mozgu()
        if isinstance(mozg, (MozgLokalny, MozgAtrapa)):
            await self._blad("Agent potrzebuje modelu językowego: wybierz mózg Darmowe, Bielik albo Claude.")
            return
        petla = asyncio.get_running_loop()
        kroki: dict[int, tuple[str, str]] = {}  # nr -> (narzędzie, ostatni status), do metryk
        nazwa_mozgu = self.nazwa_mozgu()
        znane = {n.nazwa for n in self.narzedzia()}
        start = time.time()
        self._agent = Agent(lambda: mozg, self.narzedzia(), zgoda=self._zgoda_z_watku(petla), audyt=self.audyt)

        def zdarzenie(e: dict) -> None:
            if e.get("typ") == "zadanie_start":
                self._id_zadania = e["id"]
            elif e.get("typ") == "zadanie_krok":
                nazwa = e.get("narzedzie")
                # nazwa pochodzi od modelu: do metryk tylko znane narzędzia, żeby nie zapisywać dowolnego tekstu
                kroki[e["nr"]] = (nazwa if nazwa in znane else "nieznane", e["status"])
            elif e.get("typ") in ("zadanie_koniec", "zadanie_blad") and self.metryki is not None:
                try:
                    self.metryki.zapisz_zadanie(
                        czas=start, mozg=nazwa_mozgu, czas_s=round(time.time() - start, 1),
                        wynik="koniec" if e["typ"] == "zadanie_koniec" else "blad",
                        kroki=[kroki[nr] for nr in sorted(kroki)])
                except Exception:  # noqa: BLE001 - metryki nie mogą zatrzymać zadania
                    logger.exception("Nie udało się zapisać metryki zadania")
            try:
                asyncio.run_coroutine_threadsafe(self.wyslij(e), petla).result(timeout=10)
            except Exception:  # noqa: BLE001 - zamknięte połączenie albo pętla: agent i tak kończy
                pass

        self._zadanie = asyncio.create_task(asyncio.to_thread(self._agent.wykonaj, tekst, zdarzenie))
        self._zadanie.add_done_callback(self._po_zadaniu)
        await asyncio.sleep(0)

    def _po_zadaniu(self, zadanie: asyncio.Task) -> None:
        """Ostatnia linia obrony: wątek agenta padł bez zdarzenia końca (HUD nie może czekać w nieskończoność)."""
        if zadanie.cancelled() or zadanie.exception() is None:
            return
        logger.error("Wątek agenta zakończył się wyjątkiem", exc_info=zadanie.exception())
        asyncio.ensure_future(self.wyslij({"typ": "zadanie_blad", "id": self._id_zadania, "tekst": "Agent przestał działać."}))

    def _zgoda_z_watku(self, petla: asyncio.AbstractEventLoop):
        def zgoda(id_zadania: str, nr: int, narzedzie: Narzedzie, argumenty: dict) -> bool:
            id_prosby = f"{id_zadania}-{nr}"
            przyszla: concurrent.futures.Future = concurrent.futures.Future()
            self._prosby[id_prosby] = przyszla
            if self._agent is not None and self._agent._przerwano.is_set():
                przyszla.set_result(False)  # Stop przyszedł, zanim prośba została zarejestrowana
            prosba = {"typ": "zgoda_prosba", "id": id_prosby, "zadanie": id_zadania, "krok": nr,
                      "narzedzie": narzedzie.nazwa, "argumenty": argumenty, "opis": narzedzie.opis}
            try:
                asyncio.run_coroutine_threadsafe(self.wyslij(prosba), petla).result(timeout=10)
                return bool(przyszla.result(timeout=self.limit_zgody_s))
            except Exception:  # noqa: BLE001 - brak odpowiedzi, zerwane połączenie: odmowa
                return False
            finally:
                self._prosby.pop(id_prosby, None)

        return zgoda

    async def zgoda(self, id_prosby: object, decyzja: object) -> None:
        przyszla = self._prosby.get(id_prosby) if isinstance(id_prosby, str) else None
        if przyszla is None or przyszla.done():
            return  # spóźniona albo obca odpowiedź: nic nie robimy
        przyszla.set_result(decyzja is True)

    def _odmow_wszystkim(self) -> None:
        for przyszla in list(self._prosby.values()):
            if not przyszla.done():
                przyszla.set_result(False)

    async def stop(self) -> None:
        if self._agent is not None:
            self._agent.przerwij()
        self._odmow_wszystkim()

    async def zamknij(self) -> None:
        """Zerwane połączenie: zatrzymujemy agenta i czekamy na wątek."""
        await self.stop()
        if self._zadanie is not None:
            # wątek może czekać na model (do LIMIT_CZASU_S): nie trzymamy zamykania połączenia w nieskończoność
            await asyncio.wait({self._zadanie}, timeout=5)
