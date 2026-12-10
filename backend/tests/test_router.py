import io
import json
import urllib.error

import pytest

from argus.mozg import BladMozgu
from argus.router import (
    DOSTAWCY,
    LimitWyczerpany,
    MozgOpenAI,
    MozgRouter,
    Dostawca,
    wczytaj_klucze,
)

PYTANIE_Z_DOKUMENTAMI = (
    "Fragmenty z mojego świata:\n<<<FRAGMENT [1] a.md — A\ntekst\n>>>\n\nPytanie użytkownika:\nCo to jest?"
)


def linie_sse(*kawalki: str, koniec: bool = True) -> list[bytes]:
    linie = [
        f"data: {json.dumps({'choices': [{'delta': {'content': k}}]})}\n".encode() for k in kawalki
    ]
    if koniec:
        linie.append(b"data: [DONE]\n")
    return linie


class Serwer:
    def __init__(self, odpowiedz):
        self.odpowiedz = odpowiedz
        self.zapytania = []

    def __call__(self, url, dane, naglowki):
        self.zapytania.append((url, dane, naglowki))
        if isinstance(self.odpowiedz, BaseException):
            raise self.odpowiedz
        return iter(self.odpowiedz)


def blad_http(kod: int, naglowki: dict | None = None, tresc: bytes = b"{}") -> urllib.error.HTTPError:
    return urllib.error.HTTPError("https://x", kod, "blad", naglowki or {}, io.BytesIO(tresc))


def mozg_openai(odpowiedz, **kw) -> tuple[MozgOpenAI, Serwer]:
    serwer = Serwer(odpowiedz)
    mozg = MozgOpenAI("Groq", "https://api.test/v1", "model-x", "klucz-123", wyslij=serwer, **kw)
    return mozg, serwer


# --- MozgOpenAI ---

def test_oddaje_kawalki_strumienia_sse():
    mozg, _ = mozg_openai(linie_sse("Dzień ", "dobry."))
    assert list(mozg.strumien("Cześć")) == ["Dzień ", "dobry."]


def test_wysyla_klucz_model_i_instrukcje():
    mozg, serwer = mozg_openai(linie_sse("ok"))
    list(mozg.strumien("Cześć"))
    url, dane, naglowki = serwer.zapytania[0]
    assert url == "https://api.test/v1/chat/completions"
    assert naglowki["Authorization"] == "Bearer klucz-123"
    assert dane["model"] == "model-x"
    assert dane["stream"] is True
    assert dane["messages"][0]["role"] == "system"
    assert dane["messages"][-1] == {"role": "user", "content": "Cześć"}


def test_pomija_puste_linie_komentarze_i_smieci():
    linie = [b": keep-alive\n", b"\n", b"data: nie-json\n", *linie_sse("ok")]
    mozg, _ = mozg_openai(linie)
    assert list(mozg.strumien("x")) == ["ok"]


def test_historia_zawiera_samo_pytanie_i_odpowiedz():
    mozg, serwer = mozg_openai(linie_sse("Odp"))
    list(mozg.strumien(PYTANIE_Z_DOKUMENTAMI))
    assert mozg.historia == [{"role": "user", "content": "Co to jest?"}, {"role": "assistant", "content": "Odp"}]
    list(mozg.strumien("Dalej"))
    assert serwer.zapytania[1][1]["messages"][1:3] == mozg.historia[:2]


def test_429_to_limit_wyczerpany_z_czasem_z_naglowka():
    mozg, _ = mozg_openai(blad_http(429, {"Retry-After": "42"}))
    with pytest.raises(LimitWyczerpany) as e:
        list(mozg.strumien("x"))
    assert e.value.odczekaj_s == 42


def test_429_bez_naglowka_ma_domyslne_odczekanie():
    mozg, _ = mozg_openai(blad_http(429))
    with pytest.raises(LimitWyczerpany) as e:
        list(mozg.strumien("x"))
    assert e.value.odczekaj_s > 0


def test_zly_klucz_to_czytelny_blad():
    mozg, _ = mozg_openai(blad_http(401))
    with pytest.raises(BladMozgu, match="klucz"):
        list(mozg.strumien("x"))


def test_brak_polaczenia_to_blad_mozgu():
    mozg, _ = mozg_openai(urllib.error.URLError("brak sieci"))
    with pytest.raises(BladMozgu, match="Groq"):
        list(mozg.strumien("x"))


def test_blad_w_strumieniu_to_blad_mozgu():
    mozg, _ = mozg_openai([b'data: {"error": {"message": "przeciazenie"}}\n'])
    with pytest.raises(BladMozgu, match="przeciazenie"):
        list(mozg.strumien("x"))


def test_pusta_odpowiedz_to_blad():
    mozg, _ = mozg_openai(linie_sse())
    with pytest.raises(BladMozgu):
        list(mozg.strumien("x"))


def test_przerwanie_nie_zapisuje_historii():
    mozg, _ = mozg_openai(linie_sse("a", "b", "c"))
    strumien = mozg.strumien("x")
    assert next(strumien) == "a"
    mozg.przerwij()
    assert list(strumien) == []
    assert mozg.historia == []


# --- klucze ---

def test_klucze_z_pliku_i_zmiennych_srodowiskowych(tmp_path):
    plik = tmp_path / "klucze.json"
    plik.write_text(json.dumps({"groq": "g-plik", "mistral": {"klucz": "m-plik", "model": "inny"}}))
    klucze = wczytaj_klucze(plik, {"GEMINI_API_KEY": "gem-env", "GROQ_API_KEY": "g-env"})
    assert klucze["groq"] == ("g-plik", None)  # plik ma pierwszeństwo
    assert klucze["mistral"] == ("m-plik", "inny")
    assert klucze["gemini"] == ("gem-env", None)
    assert "openrouter" not in klucze


def test_zepsuty_plik_kluczy_nie_blokuje(tmp_path):
    plik = tmp_path / "klucze.json"
    plik.write_text("{zepsuty")
    assert wczytaj_klucze(plik, {}) == {}
    assert wczytaj_klucze(tmp_path / "brak.json", {}) == {}


def test_dostawcy_maja_znane_nazwy_i_polityke_danych():
    nazwy = [d.nazwa for d in DOSTAWCY]
    assert nazwy == ["groq", "gemini", "mistral", "openrouter"]
    assert {d.nazwa for d in DOSTAWCY if not d.uczy_sie} == {"groq"}


# --- MozgRouter ---

class Udawany:
    """Mózg testowy: odpowiada albo rzuca wyjątkiem (także po kilku kawałkach)."""

    def __init__(self, odpowiedz=("ok",), blad=None, blad_po=None):
        self.odpowiedz = list(odpowiedz)
        self.blad = blad
        self.blad_po = blad_po
        self.historia = []
        self.pytania = []
        self.pytania_historia = []

    def strumien(self, tekst):
        self.pytania.append(tekst)
        self.pytania_historia = list(self.historia)
        if self.blad is not None and self.blad_po is None:
            raise self.blad
        for i, k in enumerate(self.odpowiedz):
            if self.blad_po is not None and i == self.blad_po:
                raise self.blad
            yield k
        self.historia += [{"role": "user", "content": tekst}, {"role": "assistant", "content": "".join(self.odpowiedz)}]

    def przerwij(self):
        pass

    def reset(self):
        self.historia = []


def router(*ogniwa, zegar=lambda: 0.0):
    return MozgRouter([(etykieta, prywatny, mozg) for etykieta, prywatny, mozg in ogniwa], zegar=zegar)


def test_odpowiada_pierwszy_dostawca_i_mowi_kto():
    a, b = Udawany(["A"]), Udawany(["B"])
    r = router(("Groq", True, a), ("Gemini", False, b))
    assert list(r.strumien("x")) == ["A"]
    assert b.pytania == []
    assert r.pobierz_komunikaty() == ["Odpowiada: Groq"]
    assert r.pobierz_komunikaty() == []  # komunikaty oddaje się raz


def test_przy_limicie_przechodzi_do_nastepnego():
    a = Udawany(blad=LimitWyczerpany("limit", odczekaj_s=60))
    b = Udawany(["B"])
    r = router(("Groq", True, a), ("Gemini", False, b))
    assert list(r.strumien("x")) == ["B"]
    assert r.pobierz_komunikaty() == ["Groq: limit wyczerpany, przełączam dalej", "Odpowiada: Gemini"]


def test_wyczerpany_dostawca_jest_pomijany_do_konca_odczekania():
    czas = [0.0]
    a = Udawany(blad=LimitWyczerpany("limit", odczekaj_s=60))
    b = Udawany(["B"])
    r = router(("Groq", True, a), ("Gemini", False, b), zegar=lambda: czas[0])
    list(r.strumien("x"))
    list(r.strumien("y"))
    assert len(a.pytania) == 1  # drugie pytanie nie trafiło do Groqa
    czas[0] = 61.0
    a.blad = None
    a.odpowiedz = ["A"]
    assert list(r.strumien("z")) == ["A"]


def test_inny_blad_przed_odpowiedzia_tez_przelacza_ale_nie_wyklucza():
    a = Udawany(blad=BladMozgu("brak sieci"))
    b = Udawany(["B"])
    r = router(("Groq", True, a), ("Gemini", False, b))
    assert list(r.strumien("x")) == ["B"]
    assert r.pobierz_komunikaty()[0] == "Groq: brak sieci, przełączam dalej"
    list(r.strumien("y"))
    assert len(a.pytania) == 2


def test_blad_w_trakcie_odpowiedzi_nie_przelacza():
    a = Udawany(["A1", "A2"], blad=BladMozgu("zerwane"), blad_po=1)
    b = Udawany(["B"])
    r = router(("Groq", True, a), ("Gemini", False, b))
    with pytest.raises(BladMozgu, match="zerwane"):
        list(r.strumien("x"))
    assert b.pytania == []


def test_dokumenty_trafiaja_tylko_do_prywatnych():
    a = Udawany(blad=LimitWyczerpany("limit", odczekaj_s=60))
    gemini = Udawany(["G"])
    bielik = Udawany(["B"])
    r = router(("Groq", True, a), ("Gemini", False, gemini), ("Bielik", True, bielik))
    assert list(r.strumien(PYTANIE_Z_DOKUMENTAMI)) == ["B"]
    assert gemini.pytania == []
    assert list(r.strumien("Pytanie ogólne")) == ["G"]


def test_wszyscy_zawiedli_to_jeden_czytelny_blad():
    a = Udawany(blad=LimitWyczerpany("limit", odczekaj_s=60))
    b = Udawany(blad=BladMozgu("Ollama nie działa"))
    r = router(("Groq", True, a), ("Bielik", True, b))
    with pytest.raises(BladMozgu) as e:
        list(r.strumien("x"))
    assert "Groq: limit wyczerpany" in str(e.value)
    assert "Bielik: Ollama nie działa" in str(e.value)


def test_brak_prywatnych_dla_dokumentow_to_czytelny_blad():
    r = router(("Gemini", False, Udawany(["G"])))
    with pytest.raises(BladMozgu, match="dokument"):
        list(r.strumien(PYTANIE_Z_DOKUMENTAMI))


def test_wspolna_historia_przechodzi_na_nastepnego():
    a, b = Udawany(["A"]), Udawany(["B"])
    r = router(("Groq", True, a), ("Gemini", False, b))
    list(r.strumien("pierwsze"))
    a.blad = LimitWyczerpany("limit", odczekaj_s=60)
    list(r.strumien("drugie"))
    assert b.historia[:2] == [{"role": "user", "content": "pierwsze"}, {"role": "assistant", "content": "A"}]
    r.reset()
    assert r.historia == [] and a.historia == [] and b.historia == []


def test_router_z_dostawcow_i_kluczy():
    r = MozgRouter.z_kluczy({"gemini": ("k", None), "groq": ("k2", "moj-model")}, bielik=None)
    etykiety = [e for e, _, _ in r.ogniwa]
    assert etykiety == ["Groq", "Gemini"]  # kolejność z DOSTAWCY, nie z kluczy
    assert r.ogniwa[0][2].model == "moj-model"
    assert isinstance(DOSTAWCY[0], Dostawca)


def test_dodatki_dostawcy_tylko_dla_domyslnego_modelu():
    domyslny = MozgRouter.z_kluczy({"groq": ("k", None)}, bielik=None).ogniwa[0][2]
    wlasny = MozgRouter.z_kluczy({"groq": ("k", "llama-3.3-70b-versatile")}, bielik=None).ogniwa[0][2]
    assert domyslny.dodatki == {"reasoning_effort": "low"}
    assert wlasny.dodatki == {}


# --- poprawki po przeglądzie ---

def test_odpowiedz_o_dokumentach_nie_trafia_w_historii_do_nieprywatnych():
    groq = Udawany(["Z dokumentu: tajne."])
    gemini = Udawany(["G"])
    r = router(("Groq", True, groq), ("Gemini", False, gemini))
    list(r.strumien(PYTANIE_Z_DOKUMENTAMI))
    groq.blad = LimitWyczerpany("limit", odczekaj_s=60)
    list(r.strumien("Pytanie ogólne"))
    assert all("tajne" not in m["content"] for m in gemini.pytania_historia)
    assert any("tajne" in m["content"] for m in r.historia)  # prywatne ogniwa nadal ją znają


def test_przerwanie_zatrzymuje_router_takze_miedzy_dostawcami():
    gemini = Udawany(["G"])

    class PrzerywaIZawodzi(Udawany):
        def strumien(self, tekst):
            r.przerwij()
            raise LimitWyczerpany("limit", odczekaj_s=60)
            yield  # pragma: no cover

    r = router(("Groq", True, PrzerywaIZawodzi()), ("Gemini", False, gemini))
    assert list(r.strumien("x")) == []
    assert gemini.pytania == []


def test_zerwany_strumien_http_przelacza_na_nastepnego():
    import http.client

    a, _ = mozg_openai(http.client.IncompleteRead(b""))
    with pytest.raises(BladMozgu):
        list(a.strumien("x"))


def test_retry_after_nieskonczony_albo_ogromny_jest_ograniczony():
    for wartosc in ("inf", "nan", "99999999"):
        mozg, _ = mozg_openai(blad_http(429, {"Retry-After": wartosc}))
        with pytest.raises(LimitWyczerpany) as e:
            list(mozg.strumien("x"))
        assert 1 <= e.value.odczekaj_s <= 24 * 3600


def test_limit_w_tresci_odpowiedzi_200_to_limit_wyczerpany():
    tresc = [b'[{"error": {"code": 429, "message": "Quota exceeded", "status": "RESOURCE_EXHAUSTED"}}]\n']
    mozg, _ = mozg_openai(tresc)
    with pytest.raises(LimitWyczerpany):
        list(mozg.strumien("x"))


def test_limit_jako_zdarzenie_w_strumieniu_to_limit_wyczerpany():
    mozg, _ = mozg_openai([b'data: {"error": {"code": 429, "message": "rate limit"}}\n'])
    with pytest.raises(LimitWyczerpany):
        list(mozg.strumien("x"))


def test_komunikat_bledu_nie_pokazuje_fragmentu_klucza():
    mozg, _ = mozg_openai([b'data: {"error": {"message": "Incorrect API key provided: sk-abcdefghijklmnopqrstuvwxyz123"}}\n'])
    with pytest.raises(BladMozgu) as e:
        list(mozg.strumien("x"))
    assert "abcdefghijklmnop" not in str(e.value)


def test_zly_klucz_wyklucza_dostawce_na_chwile():
    czas = [0.0]
    a, _ = mozg_openai(blad_http(401))
    b = Udawany(["B"])
    r = router(("Groq", True, a), ("Gemini", False, b), zegar=lambda: czas[0])
    list(r.strumien("x"))
    assert "Groq: zły albo nieaktywny klucz API, przełączam dalej" in r.pobierz_komunikaty()
    list(r.strumien("y"))
    assert r.pobierz_komunikaty() == ["Odpowiada: Gemini"]  # drugi raz nie pyta Groqa


def test_ostatnia_porazka_nie_mowi_o_przelaczaniu():
    r = router(("Groq", True, Udawany(blad=BladMozgu("brak sieci"))))
    with pytest.raises(BladMozgu):
        list(r.strumien("x"))
    assert r.pobierz_komunikaty() == ["Groq: brak sieci"]
