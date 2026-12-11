import numpy as np
import pytest
from fastapi.testclient import TestClient

from argus.demo import generuj_swiat_demo
from argus.glos.rozpoznawanie import (
    CZESTOTLIWOSC,
    MAKS_SEKUND,
    BladNagrania,
    RozpoznawaczWhisper,
    dekoduj_pcm,
    oczysc_tekst,
)
from argus.mozg import MozgAtrapa
from argus.serwer import utworz_aplikacje


def pcm(sekundy=1.0, glosnosc=0.3) -> bytes:
    t = np.arange(int(CZESTOTLIWOSC * sekundy)) / CZESTOTLIWOSC
    return (glosnosc * np.sin(2 * np.pi * 220 * t)).astype("<f4").tobytes()


# --- dekodowanie ---

def test_dekoduje_float32_little_endian():
    probki = dekoduj_pcm(pcm(0.5))
    assert probki.dtype == np.float32 and len(probki) == CZESTOTLIWOSC // 2


@pytest.mark.parametrize("bajty", [b"", b"abc", np.array([np.nan], "<f4").tobytes()])
def test_zle_nagranie_to_blad(bajty):
    with pytest.raises(BladNagrania):
        dekoduj_pcm(bajty)


def test_za_dlugie_nagranie_to_blad():
    with pytest.raises(BladNagrania, match="długie"):
        dekoduj_pcm(pcm(MAKS_SEKUND + 1))


def test_wartosci_poza_zakresem_sa_przycinane():
    assert dekoduj_pcm(np.array([5.0, -5.0], "<f4").tobytes()).tolist() == [1.0, -1.0]


# --- czyszczenie tekstu ---

@pytest.mark.parametrize("tekst", [" Dziękuję za uwagę.", "Napisy stworzone przez społeczność Amara.org", " ...", "  "])
def test_typowe_halucynacje_na_ciszy_sa_odrzucane(tekst):
    assert oczysc_tekst(tekst) == ""


def test_zwykly_tekst_zostaje():
    assert oczysc_tekst(" Argus, która godzina? ") == "Argus, która godzina?"


# --- RozpoznawaczWhisper z podstawionym modelem ---

def test_cisza_nie_trafia_do_modelu():
    wywolania = []
    r = RozpoznawaczWhisper(transkrybuj=lambda probki, **kw: wywolania.append(kw) or {"text": "Dziękuję."})
    assert r.rozpoznaj(np.zeros(CZESTOTLIWOSC, np.float32)) == ""
    assert wywolania == []


def test_przekazuje_jezyk_polski_i_model():
    wywolania = []
    r = RozpoznawaczWhisper(model="m", transkrybuj=lambda probki, **kw: wywolania.append(kw) or {"text": " Dzień dobry."})
    assert r.rozpoznaj(dekoduj_pcm(pcm())) == "Dzień dobry."
    assert wywolania[0]["language"] == "pl" and wywolania[0]["path_or_hf_repo"] == "m"


# --- API ---

class Udawany:
    nazwa = "whisper"
    model = "testowy"

    def __init__(self, tekst="Argus, dzień dobry."):
        self.tekst = tekst
        self.dlugosci = []

    def rozpoznaj(self, probki):
        self.dlugosci.append(len(probki))
        return self.tekst


def klient(rozpoznawacz):
    app = utworz_aplikacje(MozgAtrapa, generuj_swiat_demo(), rozpoznawacz=rozpoznawacz)
    return TestClient(app, base_url="http://localhost")


def test_api_rozpoznaje_nagranie():
    r = Udawany()
    odp = klient(r).post("/api/rozpoznaj", content=pcm(1.0), headers={"Content-Type": "application/octet-stream"})
    assert odp.status_code == 200 and odp.json()["tekst"] == "Argus, dzień dobry."
    assert r.dlugosci == [CZESTOTLIWOSC]


def test_api_zle_nagranie_to_400():
    odp = klient(Udawany()).post("/api/rozpoznaj", content=b"abc")
    assert odp.status_code == 400


def test_api_za_duze_nagranie_to_413():
    odp = klient(Udawany()).post("/api/rozpoznaj", content=pcm(MAKS_SEKUND + 5))
    assert odp.status_code == 413


def test_api_bez_rozpoznawacza():
    k = klient(None)
    assert k.post("/api/rozpoznaj", content=pcm()).status_code == 404
    assert k.get("/api/glos").json() == {"rozpoznawanie": "przegladarka", "model": None}


def test_api_glos_mowi_ktore_rozpoznawanie():
    assert klient(Udawany()).get("/api/glos").json() == {"rozpoznawanie": "whisper", "model": "testowy"}


def test_obca_strona_nie_wysle_nagrania():
    odp = klient(Udawany()).post("/api/rozpoznaj", content=pcm(), headers={"Origin": "https://zla-strona.example"})
    assert odp.status_code == 403


@pytest.mark.model
def test_prawdziwy_whisper_rozpoznaje_polski(tmp_path):
    import subprocess

    plik = tmp_path / "p.aiff"
    subprocess.run(["say", "-v", "Zosia", "-o", str(plik), "Argus, która jest godzina?"], check=True)
    surowe = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(plik), "-ar", "16000", "-ac", "1", "-f", "f32le", "-"],
                            check=True, capture_output=True).stdout
    tekst = RozpoznawaczWhisper().rozpoznaj(dekoduj_pcm(surowe))
    assert "godzina" in tekst.lower()
