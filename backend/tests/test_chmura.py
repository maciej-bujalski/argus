"""Tryb chmury: ARGUS za `tailscale serve`, wpuszcza tylko loginy Tailscale z listy."""

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from argus.chmura import NAGLOWEK_LOGINU, DostepChmury, login_dozwolony
from argus.demo import generuj_swiat_demo
from argus.dostep import DostepDomowy
from argus.mozg import MozgAtrapa
from argus.serwer import utworz_aplikacje

ADRES = "argus.twoj-tailnet.ts.net"
LOGIN = "ty@example.com"
DOSTEP = DostepChmury(hosty=(ADRES,), dozwoleni=frozenset({LOGIN}))


def klient(dostep: DostepChmury = DOSTEP) -> TestClient:
    """Tailscale przekazuje każde zapytanie z pętli, więc klient zawsze ma adres 127.0.0.1."""
    app = utworz_aplikacje(MozgAtrapa, generuj_swiat_demo(), chmura=dostep)
    return TestClient(app, base_url=f"https://{ADRES}", client=("127.0.0.1", 50000))


def test_login_dozwolony_bez_naglowka_i_obcy():
    assert not login_dozwolony(None, DOSTEP)
    assert not login_dozwolony("", DOSTEP)
    assert not login_dozwolony("obcy@example.com", DOSTEP)
    assert login_dozwolony(LOGIN, DOSTEP)


def test_bez_naglowka_401():
    k = klient()
    assert k.get("/").status_code == 401
    assert k.get("/api/swiat").status_code == 401


def test_obcy_login_401():
    assert klient().get("/api/swiat", headers={NAGLOWEK_LOGINU: "obcy@example.com"}).status_code == 401


def test_dozwolony_login_200():
    assert klient().get("/api/swiat", headers={NAGLOWEK_LOGINU: LOGIN}).status_code == 200


def test_wielkosc_liter_loginu():
    assert klient().get("/api/swiat", headers={NAGLOWEK_LOGINU: "Ty@Example.COM"}).status_code == 200


def test_zdrowie_bez_naglowka():
    """Healthcheck Dockera pyta z pętli bez Tailscale; odpowiedź nie zdradza niczego poza „ok”."""
    r = klient().get("/api/zdrowie")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_ws_bez_naglowka_zamkniety():
    with pytest.raises(WebSocketDisconnect) as blad:
        with klient().websocket_connect(f"wss://{ADRES}/ws", headers={"Origin": f"https://{ADRES}"}):
            pass
    assert blad.value.code == 1008


def test_ws_z_loginem_dziala():
    naglowki = {"Origin": f"https://{ADRES}", NAGLOWEK_LOGINU: LOGIN}
    with klient().websocket_connect(f"wss://{ADRES}/ws", headers=naglowki) as ws:
        assert ws.receive_json()["typ"]


def test_origin_ts_net_dozwolony():
    r = klient().get("/api/swiat", headers={NAGLOWEK_LOGINU: LOGIN, "Origin": f"https://{ADRES}"})
    assert r.status_code == 200


def test_obca_strona_403():
    r = klient().get("/api/swiat", headers={NAGLOWEK_LOGINU: LOGIN, "Origin": "https://obcy.example"})
    assert r.status_code == 403


def test_obcy_host_400():
    app = utworz_aplikacje(MozgAtrapa, generuj_swiat_demo(), chmura=DOSTEP)
    k = TestClient(app, base_url="https://obcy.example", client=("127.0.0.1", 50000))
    assert k.get("/api/swiat", headers={NAGLOWEK_LOGINU: LOGIN}).status_code == 400


def test_chmura_i_siec_domowa_naraz_blad():
    with pytest.raises(ValueError):
        utworz_aplikacje(
            MozgAtrapa, generuj_swiat_demo(), chmura=DOSTEP,
            dostep=DostepDomowy(hosty=("192.168.1.20",), klucz="k" * 40),
        )
