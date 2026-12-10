import threading
import time

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from argus.demo import generuj_swiat_demo
from argus.mozg import MozgAtrapa
from argus.serwer import utworz_aplikacje


class KlientLokalny(TestClient):
    """TestClient łączy WebSocket z hostem "testserver", a serwer przyjmuje tylko lokalne."""

    def websocket_connect(self, url, *args, **kwargs):
        return super().websocket_connect(f"ws://localhost{url}" if url.startswith("/") else url, *args, **kwargs)


def _klient(fabryka=None, frontend=None):
    swiat = generuj_swiat_demo()
    # Serwer przyjmuje tylko hosty lokalne, więc klient testowy też udaje localhost
    return KlientLokalny(
        utworz_aplikacje(fabryka or MozgAtrapa, swiat, frontend), base_url="http://localhost"
    )


def _odbierz_do_stanu(ws, stan):
    zdarzenia = []
    while True:
        z = ws.receive_json()
        zdarzenia.append(z)
        if z == {"typ": "stan", "stan": stan}:
            return zdarzenia


def test_swiat_demo_po_http():
    r = _klient().get("/api/swiat")

    assert r.status_code == 200
    assert r.json() == generuj_swiat_demo().do_json()
    assert "Ada Nowak" in r.text


def test_zdrowie():
    r = _klient().get("/api/zdrowie")

    assert r.json() == {"status": "ok"}


def test_ws_powitanie():
    with _klient().websocket_connect("/ws") as ws:
        assert ws.receive_json() == {"typ": "stan", "stan": "czuwanie"}
        dziennik = ws.receive_json()
        assert dziennik["typ"] == "dziennik"
        assert dziennik["tekst"] == "Połączono z rdzeniem"


def test_ws_pelna_rozmowa_z_atrapa():
    with _klient().websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.receive_json()
        ws.send_json({"typ": "zapytaj", "tekst": "Jak wygląda mój dzień?"})

        zdarzenia = _odbierz_do_stanu(ws, "mowie")

    typy = [z["typ"] for z in zdarzenia]
    assert "pytanie" in typy and "fragment" in typy and "odpowiedz" in typy
    assert typy.index("odpowiedz") < len(typy) - 1
    odpowiedz = next(z for z in zdarzenia if z["typ"] == "odpowiedz")
    assert odpowiedz["tekst"].startswith("Do usług")


def test_ws_nieznane_polecenie():
    with _klient().websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.receive_json()
        ws.send_json({"typ": "coś"})

        assert ws.receive_json() == {"typ": "blad", "tekst": "Nieznane polecenie."}


def test_ws_niepoprawny_json_nie_zrywa_polaczenia():
    with _klient().websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.receive_json()
        ws.send_text("to nie json")
        assert ws.receive_json() == {"typ": "blad", "tekst": "Nieznane polecenie."}
        ws.send_text("[1, 2]")
        assert ws.receive_json() == {"typ": "blad", "tekst": "Nieznane polecenie."}
        ws.send_json({"typ": "coś"})
        assert ws.receive_json()["typ"] == "blad"


def test_ws_osobne_rozmowy():
    mozgi = []

    def fabryka():
        mozgi.append(MozgAtrapa())
        return mozgi[-1]

    with _klient(fabryka).websocket_connect("/ws") as ws1:
        ws1.receive_json()
        ws1.receive_json()
        ws1.send_json({"typ": "zapytaj", "tekst": "pierwsze"})
        _odbierz_do_stanu(ws1, "mowie")
        assert mozgi[0].numer == 1
        ws1.send_json({"typ": "mowienie_koniec"})
        _odbierz_do_stanu(ws1, "czuwanie")
    # drugie połączenie z tego samego klienta
    klient = _klient(fabryka)
    with klient.websocket_connect("/ws") as a, klient.websocket_connect("/ws") as b:
        for ws in (a, b):
            ws.receive_json()
            ws.receive_json()
        a.send_json({"typ": "zapytaj", "tekst": "pytanie"})
        _odbierz_do_stanu(a, "mowie")
        a.send_json({"typ": "mowienie_koniec"})
        _odbierz_do_stanu(a, "czuwanie")
        a.send_json({"typ": "reset"})
        assert a.receive_json()["tekst"] == "Nowa rozmowa"

    assert len(mozgi) == 3
    assert mozgi[1].numer == 0 and mozgi[2].numer == 0  # reset a nie ruszył b ani odwrotnie


def test_ws_reset_dziala_podczas_odpowiedzi():
    # Pętla odbioru czyta dalej w trakcie odpowiedzi: reset w "mysle" dostaje odmowę
    mozg = MozgAtrapa(odpowiedzi=["jeden dwa trzy cztery pięć"], opoznienie_s=0.05)
    with _klient(lambda: mozg).websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.receive_json()
        ws.send_json({"typ": "zapytaj", "tekst": "dłuższe pytanie"})
        ws.send_json({"typ": "reset"})
        zdarzenia = _odbierz_do_stanu(ws, "mowie")

    assert any("Reset możliwy po odpowiedzi" in z.get("tekst", "") for z in zdarzenia)


class WolnyMozg:
    """Mózg, który długo strumieniuje, dopóki nie zawoła się przerwij()."""

    def __init__(self):
        self.przerwano = threading.Event()
        self.start = threading.Event()

    def strumien(self, tekst):
        self.start.set()
        for _ in range(500):
            if self.przerwano.is_set():
                return
            time.sleep(0.01)
            yield "x "

    def przerwij(self):
        self.przerwano.set()

    def reset(self):
        pass


def test_rozlaczenie_w_trakcie_odpowiedzi_przerywa_mozg():
    mozg = WolnyMozg()
    with _klient(lambda: mozg).websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.receive_json()
        ws.send_json({"typ": "zapytaj", "tekst": "długa odpowiedź"})
        assert mozg.start.wait(5)
        # wychodzimy z bloku with bez czekania na koniec odpowiedzi

    assert mozg.przerwano.wait(5)


def test_frontend_pod_korzeniem_nie_przykrywa_api(tmp_path):
    (tmp_path / "index.html").write_text("<html>A.R.G.U.S</html>", encoding="utf-8")
    klient = _klient(frontend=tmp_path)

    assert "A.R.G.U.S" in klient.get("/").text
    assert klient.get("/api/zdrowie").json() == {"status": "ok"}
    assert "Ada Nowak" in klient.get("/api/swiat").text
    with klient.websocket_connect("/ws") as ws:
        assert ws.receive_json()["typ"] == "stan"


def test_bez_frontendu_korzen_nie_istnieje():
    assert _klient().get("/").status_code == 404


def test_ws_obcy_origin_odrzucony():
    with pytest.raises(WebSocketDisconnect) as blad:
        with _klient().websocket_connect("/ws", headers={"Origin": "https://zla-strona.example"}):
            pass

    assert blad.value.code == 1008


@pytest.mark.parametrize("origin", ["null", "http://localhost.zla-strona.example", "http://127.0.0.1.evil.test:5180"])
def test_ws_podejrzany_origin_odrzucony(origin):
    with pytest.raises(WebSocketDisconnect):
        with _klient().websocket_connect("/ws", headers={"Origin": origin}):
            pass


@pytest.mark.parametrize(
    "origin", ["http://localhost:5180", "http://127.0.0.1:8765", "http://[::1]:5180", "http://LOCALHOST"]
)
def test_ws_lokalny_origin_przyjety(origin):
    with _klient().websocket_connect("/ws", headers={"Origin": origin}) as ws:
        assert ws.receive_json() == {"typ": "stan", "stan": "czuwanie"}


def test_ws_bez_origin_przyjety():
    # Klienty spoza przeglądarki (skrypty, testy) nie wysyłają Origin
    with _klient().websocket_connect("/ws") as ws:
        assert ws.receive_json()["typ"] == "stan"


def test_obcy_host_to_400():
    # DNS rebinding: przeglądarka wysyła Host z obcą nazwą, choć łączy się z 127.0.0.1
    klient = TestClient(utworz_aplikacje(MozgAtrapa, generuj_swiat_demo()), base_url="http://zla-strona.example")

    assert klient.get("/api/zdrowie").status_code == 400
    assert klient.get("/api/swiat").status_code == 400


def test_lokalne_hosty_z_portem_przyjete():
    for baza in ("http://localhost:5180", "http://127.0.0.1:8765"):
        klient = TestClient(utworz_aplikacje(MozgAtrapa, generuj_swiat_demo()), base_url=baza)
        assert klient.get("/api/zdrowie").status_code == 200


def test_ws_ramka_binarna_to_blad_a_nie_zerwanie():
    with _klient().websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.receive_json()
        ws.send_bytes(b"\x00\x01")
        assert ws.receive_json() == {"typ": "blad", "tekst": "Nieznane polecenie."}
        ws.send_json({"typ": "coś"})
        assert ws.receive_json()["typ"] == "blad"



def _klient_z_indeksem(tmp_path):
    from argus.wiedza.embeddingi import EmbedderHash
    from argus.wiedza.indeks import Indeks
    from argus.wiedza.skaner import Plik
    from argus.wiedza.szukaj import Wyszukiwarka

    (tmp_path / "n.md").write_text("# Tytuł\n\nModel LightGBM ma MAPE 11,4%.", encoding="utf-8")
    sekret = tmp_path.parent / "sekret.txt"
    sekret.write_text("TAJNE", encoding="utf-8")
    emb = EmbedderHash()
    indeks = Indeks(":memory:")
    indeks.zindeksuj([Plik(tmp_path / "n.md", "Notatki/n.md", "wiedza", 1, 1.0)], emb)
    return KlientLokalny(
        utworz_aplikacje(MozgAtrapa, generuj_swiat_demo(), None, Wyszukiwarka(indeks, emb)),
        base_url="http://localhost")


def test_zrodlo_zwraca_tekst(tmp_path):
    r = _klient_z_indeksem(tmp_path).get("/api/zrodlo", params={"sciezka": "Notatki/n.md"})

    assert r.status_code == 200
    assert r.json()["sciezka"] == "Notatki/n.md"
    assert "LightGBM" in r.json()["tekst"]


def test_zrodlo_nieznane_404(tmp_path):
    assert _klient_z_indeksem(tmp_path).get("/api/zrodlo", params={"sciezka": "Notatki/x.md"}).status_code == 404


@pytest.mark.parametrize("sciezka", ["../../etc/passwd", "../sekret.txt", "/etc/passwd", "n.md"])
def test_zrodlo_bez_path_traversal(tmp_path, sciezka):
    assert _klient_z_indeksem(tmp_path).get("/api/zrodlo", params={"sciezka": sciezka}).status_code == 404


def test_zrodlo_bez_indeksu_404():
    assert _klient().get("/api/zrodlo", params={"sciezka": "a.md"}).status_code == 404


# --- ochrona /api przed obcymi stronami ---

@pytest.mark.parametrize("sciezka", ["/api/zdrowie", "/api/swiat", "/api/zrodlo?sciezka=a.md"])
def test_api_odrzuca_zapytanie_cross_site(sciezka):
    r = _klient().get(sciezka, headers={"Sec-Fetch-Site": "cross-site"})
    assert r.status_code == 403


@pytest.mark.parametrize("origin", ["https://zla-strona.example", "null", "http://localhost.zla.example"])
def test_api_odrzuca_obcy_origin(origin):
    assert _klient().get("/api/swiat", headers={"Origin": origin}).status_code == 403


def test_api_odrzuca_obcy_origin_takze_dla_zrodla(tmp_path):
    klient = _klient_z_indeksem(tmp_path)
    r = klient.get("/api/zrodlo", params={"sciezka": "Notatki/n.md"},
                   headers={"Origin": "https://zla-strona.example"})
    assert r.status_code == 403  # a nie 200/404, które zdradzałyby, czy ścieżka jest w indeksie


@pytest.mark.parametrize("naglowki", [
    {},                                                            # curl, skrypty
    {"Sec-Fetch-Site": "same-origin"},                             # HUD z tego samego serwera i proxy Vite
    {"Sec-Fetch-Site": "same-site"},
    {"Sec-Fetch-Site": "none"},                                    # wpisany ręcznie adres
    {"Origin": "http://localhost:5180", "Sec-Fetch-Site": "same-origin"},
    {"Origin": "http://127.0.0.1:8765"},
])
def test_api_przepuszcza_lokalne_zapytania(naglowki):
    assert _klient().get("/api/swiat", headers=naglowki).status_code == 200


# --- graf wiedzy ---

def _klient_z_grafem(graf):
    return KlientLokalny(
        utworz_aplikacje(MozgAtrapa, generuj_swiat_demo(), graf=graf), base_url="http://localhost"
    )


def test_api_graf_demo(tmp_path):
    from argus.__main__ import zindeksuj_swiat
    from argus.demo import ustawienia_demo
    from argus.wiedza.embeddingi import EmbedderHash

    _, _, graf = zindeksuj_swiat(ustawienia_demo(), tmp_path / "i.sqlite", EmbedderHash())
    r = _klient_z_grafem(graf).get("/api/graf")

    assert r.status_code == 200
    dane = r.json()
    assert len(dane["byty"]) > 0 and len(dane["relacje"]) > 0
    assert set(dane["byty"][0]) == {"id", "nazwa", "rodzaj", "obszar", "waga"}
    assert set(dane["relacje"][0]) == {"od", "do", "rodzaj", "waga"}
    assert dane["statystyki"]["byty"] == len(dane["byty"])
    assert dane["statystyki"]["relacje"] == len(dane["relacje"])


def test_api_graf_bez_grafu():
    r = _klient().get("/api/graf")

    assert r.status_code == 200
    assert r.json() == {"byty": [], "relacje": [],
                        "statystyki": {"byty": 0, "relacje": 0, "pominiete_byty": 0}}


def test_api_graf_obce_pochodzenie():
    r = _klient().get("/api/graf", headers={"Sec-Fetch-Site": "cross-site"})
    assert r.status_code == 403


def _klient_z_wyborem(tmp_path, sprawdz=None):
    from argus.mozg import MozgLokalny
    from argus.wybor_mozgu import WyborMozgu

    wybor = WyborMozgu(
        tworcy={"atrapa": MozgAtrapa, "lokalny": MozgLokalny, "claude": MozgAtrapa},
        domyslny="atrapa",
        plik=tmp_path / "mozg.json",
        sprawdz=sprawdz or {"claude": lambda: "Brak programu claude"},
    )
    app = utworz_aplikacje(wybor.utworz, generuj_swiat_demo(), wybor_mozgu=wybor)
    return KlientLokalny(app, base_url="http://localhost"), wybor


def _do_zdarzenia(ws, typ):
    while True:
        z = ws.receive_json()
        if z["typ"] == typ:
            return z


def test_ws_przy_polaczeniu_wysyla_aktualny_mozg_i_opcje(tmp_path):
    klient, _ = _klient_z_wyborem(tmp_path)
    with klient.websocket_connect("/ws") as ws:
        z = _do_zdarzenia(ws, "mozg")
    assert z["aktualny"] == "atrapa"
    opcje = {o["nazwa"]: o for o in z["opcje"]}
    assert opcje["lokalny"]["dostepny"] is True
    assert opcje["claude"] == {**opcje["claude"], "dostepny": False, "powod": "Brak programu claude"}


def test_ws_zmiana_mozgu_dziala_od_kolejnego_pytania_i_jest_zapamietana(tmp_path):
    klient, wybor = _klient_z_wyborem(tmp_path)
    with klient.websocket_connect("/ws") as ws:
        _do_zdarzenia(ws, "mozg")
        ws.send_json({"typ": "mozg", "nazwa": "lokalny"})
        z = _do_zdarzenia(ws, "mozg")
        assert z["aktualny"] == "lokalny"
        assert "Lokalny" in _do_zdarzenia(ws, "dziennik")["tekst"]

        ws.send_json({"typ": "zapytaj", "tekst": "Co słychać w kosmosie?"})
        odpowiedz = _do_zdarzenia(ws, "odpowiedz")
    assert not odpowiedz["tekst"].startswith("Do usług")  # już nie atrapa
    assert wybor.aktualny == "lokalny"
    assert (tmp_path / "mozg.json").exists()


@pytest.mark.parametrize("nazwa", ["claude", "gpt", 5, None])
def test_ws_niedostepny_albo_nieznany_mozg_to_blad(tmp_path, nazwa):
    klient, wybor = _klient_z_wyborem(tmp_path)
    with klient.websocket_connect("/ws") as ws:
        _do_zdarzenia(ws, "mozg")
        ws.send_json({"typ": "mozg", "nazwa": nazwa})
        blad = _do_zdarzenia(ws, "blad")
    assert blad["tekst"]
    assert wybor.aktualny == "atrapa"


def test_ws_bez_wyboru_zmiana_mozgu_to_blad():
    with _klient().websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.receive_json()
        ws.send_json({"typ": "mozg", "nazwa": "lokalny"})
        assert ws.receive_json()["typ"] == "blad"
