from fastapi.testclient import TestClient

from argus.mozg import BladMozgu
from argus.serwer import utworz_aplikacje


class FalszywyMozg:
    def __init__(self, blad=False):
        self.blad = blad
        self.zresetowany = False

    def odpowiedz(self, tekst):
        if self.blad:
            raise BladMozgu("brak połączenia")
        return f"Echo: {tekst}"

    def reset(self):
        self.zresetowany = True


def test_strona_glowna_to_interfejs():
    klient = TestClient(utworz_aplikacje(FalszywyMozg()))

    r = klient.get("/")

    assert r.status_code == 200
    assert "A.R.G.U.S" in r.text


def test_rozmowa_zwraca_odpowiedz_mozgu():
    klient = TestClient(utworz_aplikacje(FalszywyMozg()))

    r = klient.post("/api/rozmowa", json={"tekst": "Dzień dobry"})

    assert r.status_code == 200
    assert r.json() == {"odpowiedz": "Echo: Dzień dobry"}


def test_pusty_tekst_odrzucony():
    klient = TestClient(utworz_aplikacje(FalszywyMozg()))

    r = klient.post("/api/rozmowa", json={"tekst": "   "})

    assert r.status_code == 422


def test_blad_mozgu_to_503():
    klient = TestClient(utworz_aplikacje(FalszywyMozg(blad=True)))

    r = klient.post("/api/rozmowa", json={"tekst": "hej"})

    assert r.status_code == 503
    assert "brak połączenia" in r.json()["detail"]


def test_reset_czysci_rozmowe():
    mozg = FalszywyMozg()
    klient = TestClient(utworz_aplikacje(mozg))

    r = klient.post("/api/reset")

    assert r.status_code == 200
    assert mozg.zresetowany
