import json
import threading

from fastapi.testclient import TestClient

from argus.agent.audyt import Audyt
from argus.agent.narzedzia import Narzedzie
from argus.demo import generuj_swiat_demo
from argus.mozg import MozgLokalny
from argus.serwer import utworz_aplikacje


class Skrypt:
    def __init__(self, odpowiedzi):
        self.odpowiedzi = list(odpowiedzi)

    def strumien(self, tekst):
        yield self.odpowiedzi.pop(0)

    def reset(self):
        pass

    def przerwij(self):
        pass


def krok(**d):
    return json.dumps(d, ensure_ascii=False)


def narzedzia(zapisane):
    return lambda: [
        Narzedzie("szukaj", "Szuka.", {"fraza": "co"}, False, lambda a: f"Znaleziono: {a['fraza']}"),
        Narzedzie("zapisz", "Zapisuje.", {"tresc": "co"}, True, lambda a: zapisane.append(a) or "Zapisano"),
    ]


def klient(odpowiedzi, zapisane=None, audyt=None, fabryka=None):
    zapisane = zapisane if zapisane is not None else []
    app = utworz_aplikacje(
        fabryka or (lambda: Skrypt(odpowiedzi)), generuj_swiat_demo(), narzedzia_agenta=narzedzia(zapisane), audyt=audyt
    )
    return TestClient(app, base_url="http://localhost")


def polacz(k):
    return k.websocket_connect("ws://localhost/ws")


def do_typu(ws, *typy):
    zdarzenia = []
    while True:
        z = ws.receive_json()
        zdarzenia.append(z)
        if z["typ"] in typy:
            return zdarzenia


def test_zadanie_z_narzedziem_konczy_sie_odpowiedzia(tmp_path):
    audyt = Audyt(tmp_path / "audyt.jsonl")
    k = klient([krok(mysl="Szukam", narzedzie="szukaj", argumenty={"fraza": "MAPE"}), krok(odpowiedz="Gotowe, sir.")],
               audyt=audyt)
    with polacz(k) as ws:
        ws.send_json({"typ": "zadanie", "tekst": "Znajdź MAPE"})
        z = do_typu(ws, "zadanie_koniec", "zadanie_blad")
    typy = [e["typ"] for e in z]
    assert "zadanie_start" in typy and typy[-1] == "zadanie_koniec"
    assert z[-1]["odpowiedz"] == "Gotowe, sir."
    ok = [e for e in z if e["typ"] == "zadanie_krok" and e["status"] == "ok"]
    assert ok[0]["wynik"] == "Znaleziono: MAPE"
    assert "szukaj" in (tmp_path / "audyt.jsonl").read_text()


def test_ryzykowny_krok_czeka_na_zgode_z_hud():
    zapisane = []
    k = klient([krok(narzedzie="zapisz", argumenty={"tresc": "x"}), krok(odpowiedz="Zapisane.")], zapisane)
    with polacz(k) as ws:
        ws.send_json({"typ": "zadanie", "tekst": "Zapisz notatkę"})
        z = do_typu(ws, "zgoda_prosba")
        prosba = z[-1]
        assert prosba["narzedzie"] == "zapisz" and prosba["argumenty"] == {"tresc": "x"}
        assert zapisane == []
        ws.send_json({"typ": "zgoda", "id": prosba["id"], "decyzja": True})
        z = do_typu(ws, "zadanie_koniec", "zadanie_blad")
    assert z[-1]["typ"] == "zadanie_koniec"
    assert zapisane == [{"tresc": "x"}]


def test_odmowa_z_hud():
    zapisane = []
    k = klient([krok(narzedzie="zapisz", argumenty={"tresc": "x"}), krok(odpowiedz="Nie zapisuję.")], zapisane)
    with polacz(k) as ws:
        ws.send_json({"typ": "zadanie", "tekst": "Zapisz"})
        prosba = do_typu(ws, "zgoda_prosba")[-1]
        ws.send_json({"typ": "zgoda", "id": prosba["id"], "decyzja": False})
        z = do_typu(ws, "zadanie_koniec", "zadanie_blad")
    assert zapisane == []
    assert [e["status"] for e in z if e["typ"] == "zadanie_krok"][-1] == "odmowa"


def test_drugie_zadanie_w_trakcie_jest_odrzucone():
    k = klient([krok(narzedzie="zapisz", argumenty={"tresc": "x"}), krok(odpowiedz="ok")])
    with polacz(k) as ws:
        ws.send_json({"typ": "zadanie", "tekst": "pierwsze"})
        prosba = do_typu(ws, "zgoda_prosba")[-1]
        ws.send_json({"typ": "zadanie", "tekst": "drugie"})
        z = do_typu(ws, "blad")
        assert "trwa" in z[-1]["tekst"]
        ws.send_json({"typ": "zgoda", "id": prosba["id"], "decyzja": False})
        do_typu(ws, "zadanie_koniec", "zadanie_blad")


def test_stop_przerywa_zadanie_czekajace_na_zgode():
    k = klient([krok(narzedzie="zapisz", argumenty={"tresc": "x"}), krok(odpowiedz="ok")])
    with polacz(k) as ws:
        ws.send_json({"typ": "zadanie", "tekst": "x"})
        do_typu(ws, "zgoda_prosba")
        ws.send_json({"typ": "zadanie_stop"})
        z = do_typu(ws, "zadanie_koniec", "zadanie_blad")
    assert z[-1]["typ"] == "zadanie_blad" and "Przerwano" in z[-1]["tekst"]


def test_mozg_lokalny_nie_prowadzi_zadan():
    k = klient([], fabryka=MozgLokalny)
    with polacz(k) as ws:
        ws.send_json({"typ": "zadanie", "tekst": "x"})
        z = do_typu(ws, "blad")
    assert "Darmowe" in z[-1]["tekst"]


def test_puste_zadanie_i_zla_zgoda_nie_psuja_polaczenia():
    k = klient([krok(odpowiedz="ok")])
    with polacz(k) as ws:
        ws.send_json({"typ": "zadanie", "tekst": "  "})
        assert do_typu(ws, "blad")[-1]["typ"] == "blad"
        ws.send_json({"typ": "zgoda", "id": "nieznane", "decyzja": True})
        ws.send_json({"typ": "zgoda", "id": 5, "decyzja": "tak"})
        ws.send_json({"typ": "zadanie", "tekst": "x"})
        assert do_typu(ws, "zadanie_koniec", "zadanie_blad")[-1]["typ"] == "zadanie_koniec"


def test_bez_narzedzi_agent_niedostepny():
    app = utworz_aplikacje(lambda: Skrypt([]), generuj_swiat_demo())
    with TestClient(app, base_url="http://localhost").websocket_connect("ws://localhost/ws") as ws:
        ws.send_json({"typ": "zadanie", "tekst": "x"})
        z = do_typu(ws, "blad")
    assert "Agent" in z[-1]["tekst"]


def test_padniety_watek_agenta_konczy_zadanie_w_hud(monkeypatch):
    from argus.agent import petla

    def wybuch(self, zadanie, zdarzenie):
        zdarzenie({"typ": "zadanie_start", "id": "abc", "tekst": zadanie})
        raise SystemError("awaria")

    monkeypatch.setattr(petla.Agent, "wykonaj", wybuch)
    k = klient([])
    with polacz(k) as ws:
        ws.send_json({"typ": "zadanie", "tekst": "x"})
        z = do_typu(ws, "zadanie_blad")
    assert z[-1] == {"typ": "zadanie_blad", "id": "abc", "tekst": "Agent przestał działać."}


def test_zadanie_trafia_do_metryk_i_api_metryk():
    from argus.metryki import Metryki

    metryki = Metryki(":memory:")
    app = utworz_aplikacje(lambda: Skrypt([krok(narzedzie="szukaj", argumenty={"fraza": "x"}), krok(odpowiedz="ok")]),
                           generuj_swiat_demo(), narzedzia_agenta=narzedzia([]), metryki=metryki)
    k = TestClient(app, base_url="http://localhost")
    with polacz(k) as ws:
        ws.send_json({"typ": "zadanie", "tekst": "x"})
        do_typu(ws, "zadanie_koniec")
    zadania = metryki.tabele()["zadania"]
    assert zadania[0]["wynik"] == "koniec" and zadania[0]["liczba_krokow"] == 1
    assert metryki.tabele()["kroki"][0]["narzedzie"] == "szukaj"
    dane = k.get("/api/metryki").json()
    assert dane["kpi"]["zadania_7d"] == 1
    assert dane["narzedzia"][0]["narzedzie"] == "szukaj"
    assert "swiat" in dane


def test_api_metryk_bez_metryk_jest_puste():
    k = TestClient(utworz_aplikacje(lambda: Skrypt([]), generuj_swiat_demo()), base_url="http://localhost")
    dane = k.get("/api/metryki").json()
    assert dane["kpi"]["pytania_7d"] == 0
