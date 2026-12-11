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


# --- poprawki po przeglądzie etapu 5 ---

def test_bez_podpowiedzi_dla_modelu():
    wywolania = []
    r = RozpoznawaczWhisper(transkrybuj=lambda probki, **kw: wywolania.append(kw) or {"text": "x"})
    r.rozpoznaj(dekoduj_pcm(pcm()))
    assert "initial_prompt" not in wywolania[0]


def test_segmenty_bez_mowy_sa_odrzucane():
    wynik = {"text": " Argus, coś.", "segments": [{"no_speech_prob": 0.9, "avg_logprob": -0.3}]}
    r = RozpoznawaczWhisper(transkrybuj=lambda probki, **kw: wynik)
    assert r.rozpoznaj(dekoduj_pcm(pcm())) == ""


def test_niepewne_segmenty_sa_odrzucane():
    wynik = {"text": " bla bla", "segments": [{"no_speech_prob": 0.2, "avg_logprob": -1.5}]}
    assert RozpoznawaczWhisper(transkrybuj=lambda probki, **kw: wynik).rozpoznaj(dekoduj_pcm(pcm())) == ""


@pytest.mark.parametrize("tekst", ["Dziękuję.", "Dzięki!", "Do zobaczenia."])
def test_krotkie_uprzejmosci_zostaja(tekst):
    assert oczysc_tekst(tekst) == tekst


def test_api_zly_naglowek_dlugosci_to_400():
    odp = klient(Udawany()).post("/api/rozpoznaj", content=pcm(), headers={"Content-Length": "abc"})
    assert odp.status_code in (400, 413)


def test_api_strumien_bez_dlugosci_jest_ucinany():
    def kawalki():
        for _ in range(40):
            yield pcm(1.0)

    odp = klient(Udawany()).post("/api/rozpoznaj", content=kawalki())
    assert odp.status_code == 413


def test_api_w_trakcie_ladowania_modelu_to_503():
    class Laduje(Udawany):
        gotowy = False

    odp = klient(Laduje()).post("/api/rozpoznaj", content=pcm())
    assert odp.status_code == 503 and "ładuje" in odp.json()["detail"]


# --- serwer w chmurze: faster-whisper i Groq ---

from types import SimpleNamespace  # noqa: E402

from argus.glos.rozpoznawanie import (  # noqa: E402
    BladRozpoznawania,
    RozpoznawaczFasterWhisper,
    RozpoznawaczGroq,
    wav_z_probek,
)


def _segment(tekst, brak_mowy=0.1, pewnosc=-0.3):
    return SimpleNamespace(text=tekst, no_speech_prob=brak_mowy, avg_logprob=pewnosc)


def test_faster_whisper_cisza_pusta():
    wywolania = []
    r = RozpoznawaczFasterWhisper(transkrybuj=lambda probki, **kw: wywolania.append(kw) or [_segment("x")])
    assert r.rozpoznaj(np.zeros(CZESTOTLIWOSC, np.float32)) == ""
    assert wywolania == []


def test_faster_whisper_tekst_i_jezyk():
    wywolania = []

    def transkrybuj(probki, **kw):
        wywolania.append(kw)
        return iter([_segment(" Argus,"), _segment(" dzień dobry.")])  # generator jak w bibliotece

    r = RozpoznawaczFasterWhisper(transkrybuj=transkrybuj)
    assert r.nazwa == "faster-whisper" and r.model == "small"
    assert r.rozpoznaj(dekoduj_pcm(pcm())) == "Argus, dzień dobry."
    assert wywolania[0]["language"] == "pl"
    assert wywolania[0]["condition_on_previous_text"] is False


def test_faster_whisper_segmenty_niepewne_puste():
    bez_mowy = RozpoznawaczFasterWhisper(transkrybuj=lambda p, **kw: [_segment(" coś", brak_mowy=0.9)])
    niepewne = RozpoznawaczFasterWhisper(transkrybuj=lambda p, **kw: [_segment(" bla", pewnosc=-1.5)])
    assert bez_mowy.rozpoznaj(dekoduj_pcm(pcm())) == ""
    assert niepewne.rozpoznaj(dekoduj_pcm(pcm())) == ""


def test_faster_whisper_halucynacja_odrzucona():
    r = RozpoznawaczFasterWhisper(transkrybuj=lambda p, **kw: [_segment(" Dziękuję za uwagę.")])
    assert r.rozpoznaj(dekoduj_pcm(pcm())) == ""


def test_wav_naglowek():
    probki = dekoduj_pcm(pcm(0.5))
    wav = wav_z_probek(probki)
    assert wav[:4] == b"RIFF" and wav[8:16] == b"WAVEfmt "
    kanaly = int.from_bytes(wav[22:24], "little")
    czestotliwosc = int.from_bytes(wav[24:28], "little")
    bity = int.from_bytes(wav[34:36], "little")
    assert (kanaly, czestotliwosc, bity) == (1, CZESTOTLIWOSC, 16)
    assert len(wav) == 44 + len(probki) * 2


def test_groq_wysyla_wav_i_czysci_tekst():
    wyslane = []
    r = RozpoznawaczGroq("klucz", wyslij=lambda wav: wyslane.append(wav) or {"text": " Argus, która godzina?"})
    assert r.nazwa == "groq" and r.model == "whisper-large-v3-turbo"
    assert r.rozpoznaj(dekoduj_pcm(pcm())) == "Argus, która godzina?"
    assert wyslane[0][:4] == b"RIFF"


def test_groq_cisza_nie_wychodzi_z_serwera():
    wyslane = []
    r = RozpoznawaczGroq("klucz", wyslij=lambda wav: wyslane.append(wav) or {"text": "x"})
    assert r.rozpoznaj(np.zeros(CZESTOTLIWOSC, np.float32)) == ""
    assert wyslane == []


def test_groq_formularz_ma_jezyk_i_model():
    tresc, typ = RozpoznawaczGroq.formularz(b"RIFFdane", granica="GRANICA")
    assert typ == "multipart/form-data; boundary=GRANICA"
    assert b'name="language"\r\n\r\npl\r\n' in tresc
    assert b'name="model"\r\n\r\nwhisper-large-v3-turbo\r\n' in tresc
    assert b'filename="mowa.wav"' in tresc and b"RIFFdane" in tresc
    assert tresc.endswith(b"--GRANICA--\r\n")


def test_groq_blad_to_czytelny_blad_rozpoznawania():
    def pada(wav):
        raise BladRozpoznawania("Groq: przekroczony limit, spróbuj za chwilę.")

    with pytest.raises(BladRozpoznawania, match="limit"):
        RozpoznawaczGroq("klucz", wyslij=pada).rozpoznaj(dekoduj_pcm(pcm()))


def test_api_blad_rozpoznawania_to_502():
    class Pada(Udawany):
        def rozpoznaj(self, probki):
            raise BladRozpoznawania("Groq nie odpowiada.")

    r = klient(Pada()).post("/api/rozpoznaj", content=pcm())
    assert r.status_code == 502
    assert r.json()["detail"] == "Groq nie odpowiada."


@pytest.mark.parametrize("odpowiedz", [["lista"], "tekst", None])
def test_groq_dziwna_odpowiedz_to_blad_rozpoznawania(odpowiedz):
    with pytest.raises(BladRozpoznawania, match="Groq"):
        RozpoznawaczGroq("klucz", wyslij=lambda wav: odpowiedz).rozpoznaj(dekoduj_pcm(pcm()))
