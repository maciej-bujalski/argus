import stat

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from argus.demo import generuj_swiat_demo
from argus.dostep import COOKIE, DostepDomowy, klucz_dostepu
from argus.mozg import MozgAtrapa
from argus.serwer import utworz_aplikacje

KLUCZ = "tajny-klucz-123456789"
ADRES = "192.168.1.20"


def aplikacja(dostep=DostepDomowy(hosty=(ADRES,), klucz=KLUCZ), frontend=None):
    return utworz_aplikacje(MozgAtrapa, generuj_swiat_demo(), frontend, dostep=dostep)


def telefon(**kw) -> TestClient:
    """Klient z innego urządzenia w sieci domowej."""
    return TestClient(aplikacja(**kw), base_url=f"http://{ADRES}:8765", client=("192.168.1.33", 50000))


def mac(**kw) -> TestClient:
    return TestClient(aplikacja(**kw), base_url="http://localhost:8765", client=("127.0.0.1", 50000))


def test_telefon_bez_klucza_nie_dostaje_danych():
    r = telefon().get("/api/swiat")
    assert r.status_code == 401
    assert "klucz" in r.text.lower()


def test_klucz_w_adresie_ustawia_ciasteczko_i_przekierowuje_bez_klucza():
    klient = telefon()
    r = klient.get(f"/?klucz={KLUCZ}", follow_redirects=False)
    assert r.status_code == 303
    assert r.headers["location"] == "/"
    ciastko = r.headers["set-cookie"]
    assert COOKIE in ciastko and "httponly" in ciastko.lower() and "samesite=strict" in ciastko.lower()
    assert klient.get("/api/swiat").status_code == 200  # dalej wystarczy ciasteczko


def test_zly_klucz_nie_wpuszcza():
    klient = telefon()
    assert klient.get("/?klucz=zgadywanie", follow_redirects=False).status_code == 401
    klient.cookies.set(COOKIE, "zgadywanie")
    assert klient.get("/api/swiat").status_code == 401


def test_websocket_z_telefonu_wymaga_ciasteczka():
    klient = telefon()
    with pytest.raises(WebSocketDisconnect) as blad:
        with klient.websocket_connect(f"ws://{ADRES}:8765/ws", headers={"Origin": f"http://{ADRES}:8765"}):
            pass
    assert blad.value.code == 1008

    klient.cookies.set(COOKIE, KLUCZ)
    with klient.websocket_connect(f"ws://{ADRES}:8765/ws", headers={"Origin": f"http://{ADRES}:8765"}) as ws:
        assert ws.receive_json() == {"typ": "stan", "stan": "czuwanie"}


def test_mac_nie_potrzebuje_klucza():
    assert mac().get("/api/swiat").status_code == 200


def test_obcy_host_nadal_odrzucony():
    klient = TestClient(aplikacja(), base_url="http://zla-strona.example", client=("192.168.1.33", 1))
    assert klient.get("/api/zdrowie").status_code == 400


def test_obca_strona_nie_rozmawia_przez_websocket_nawet_z_ciasteczkiem():
    klient = telefon()
    klient.cookies.set(COOKIE, KLUCZ)
    with pytest.raises(WebSocketDisconnect):
        with klient.websocket_connect(f"ws://{ADRES}:8765/ws", headers={"Origin": "https://zla-strona.example"}):
            pass


def test_bez_trybu_domowego_adres_z_sieci_jest_odrzucony():
    klient = TestClient(aplikacja(dostep=None), base_url=f"http://{ADRES}:8765", client=("192.168.1.33", 1))
    assert klient.get("/api/zdrowie").status_code == 400


def test_klucz_dostepu_tworzony_raz_i_tylko_dla_wlasciciela(tmp_path):
    plik = tmp_path / "klucz_dostepu"
    pierwszy = klucz_dostepu(plik)
    assert len(pierwszy) >= 30
    assert klucz_dostepu(plik) == pierwszy
    assert stat.S_IMODE(plik.stat().st_mode) == 0o600
