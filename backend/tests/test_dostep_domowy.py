import stat

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from argus.demo import generuj_swiat_demo
from argus.dostep import COOKIE, DostepDomowy, klucz_dostepu, wartosc_ciasteczka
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

    klient.cookies.set(COOKIE, wartosc_ciasteczka(KLUCZ))
    with klient.websocket_connect(f"ws://{ADRES}:8765/ws", headers={"Origin": f"http://{ADRES}:8765"}) as ws:
        assert ws.receive_json() == {"typ": "stan", "stan": "czuwanie"}


def test_mac_nie_potrzebuje_klucza():
    assert mac().get("/api/swiat").status_code == 200


def test_obcy_host_nadal_odrzucony():
    klient = TestClient(aplikacja(), base_url="http://zla-strona.example", client=("192.168.1.33", 1))
    assert klient.get("/api/zdrowie").status_code == 400


def test_obca_strona_nie_rozmawia_przez_websocket_nawet_z_ciasteczkiem():
    klient = telefon()
    klient.cookies.set(COOKIE, wartosc_ciasteczka(KLUCZ))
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


def test_ciasteczko_nie_zawiera_samego_klucza():
    r = telefon().get(f"/?klucz={KLUCZ}", follow_redirects=False)
    assert KLUCZ not in r.headers["set-cookie"]
    assert wartosc_ciasteczka(KLUCZ) in r.headers["set-cookie"]


def test_sam_klucz_w_ciasteczku_nie_wpuszcza():
    klient = telefon()
    klient.cookies.set(COOKIE, KLUCZ)
    assert klient.get("/api/swiat").status_code == 401


def test_przekierowanie_po_kluczu_nie_wychodzi_na_obcy_adres():
    r = telefon().get(f"/%2Fzla-strona.example/?klucz={KLUCZ}", follow_redirects=False)  # ścieżka "//zla-strona.example/"
    assert r.headers["location"] == "/zla-strona.example/"


def test_istniejacy_plik_klucza_dostaje_prawa_tylko_dla_wlasciciela(tmp_path):
    plik = tmp_path / "klucz_dostepu"
    plik.write_text("x" * 40)
    plik.chmod(0o644)
    assert klucz_dostepu(plik) == "x" * 40
    assert stat.S_IMODE(plik.stat().st_mode) == 0o600


def test_przez_https_ciasteczko_tylko_dla_szyfrowanego_polaczenia():
    klient = TestClient(aplikacja(), base_url=f"https://{ADRES}:8765", client=("192.168.1.33", 50000))
    r = klient.get(f"/?klucz={KLUCZ}", follow_redirects=False)
    assert "secure" in r.headers["set-cookie"].lower()


def test_przez_http_ciasteczko_bez_secure():
    r = telefon().get(f"/?klucz={KLUCZ}", follow_redirects=False)
    assert "secure" not in r.headers["set-cookie"].lower()


def test_certyfikat_urzedu_do_pobrania_na_telefon(tmp_path):
    urzad = tmp_path / "urzad.pem"
    urzad.write_text("-----BEGIN CERTIFICATE-----\nabc\n-----END CERTIFICATE-----\n")
    dostep = DostepDomowy(hosty=(ADRES,), klucz=KLUCZ, certyfikat_urzedu=urzad)
    klient = telefon(dostep=dostep)
    assert klient.get("/certyfikat-argus.crt").status_code == 401  # bez klucza nic
    klient.cookies.set(COOKIE, wartosc_ciasteczka(KLUCZ))
    r = klient.get("/certyfikat-argus.crt")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/x-x509-ca-cert")
    assert "BEGIN CERTIFICATE" in r.text


def test_bez_https_nie_ma_certyfikatu_do_pobrania():
    klient = telefon()
    klient.cookies.set(COOKIE, wartosc_ciasteczka(KLUCZ))
    assert klient.get("/certyfikat-argus.crt").status_code == 404
