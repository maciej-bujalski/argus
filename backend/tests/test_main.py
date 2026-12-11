import re
import shutil
import sqlite3
from pathlib import Path

import pytest

from argus import __main__ as glowny
from argus.__main__ import parsuj_argumenty
from argus.graf.model import Graf
from argus.mozg import MODEL_OLLAMY, MozgAtrapa, MozgClaude, MozgLokalny, MozgOllama



@pytest.fixture(autouse=True)
def bez_prawdziwego_whispera(monkeypatch):
    """Testy startu nie ładują modelu mowy (wątek MLX w tle wywracał proces testów)."""
    monkeypatch.setattr(glowny, "whisper_niedostepny", lambda: "Brak biblioteki: uv sync --extra glos")
    monkeypatch.setattr(glowny.RozpoznawaczWhisper, "rozgrzej", lambda self: None)

def test_domyslne_argumenty():
    a = parsuj_argumenty([])

    assert a.demo is True
    assert a.mozg is None  # bez flagi: zapisany wybór z HUD, a na początku lokalny
    assert a.model is None  # każdy mózg ma własny domyślny model
    assert a.port == 8765
    assert a.embedder == "st"
    assert a.katalog == Path.home() / ".argus"


def test_wlasne_argumenty():
    a = parsuj_argumenty(["--no-demo", "--mozg", "atrapa", "--model", "opus", "--port", "9000"])

    assert a.demo is False
    assert a.mozg == "atrapa"
    assert a.model == "opus"
    assert a.port == 9000


def _podmien_uvicorn(monkeypatch):
    wywolania = []
    import uvicorn

    monkeypatch.setattr(uvicorn, "run", lambda app, **kw: wywolania.append((app, kw)))
    return wywolania


def _hash(tmp_path, *reszta):
    return ["--mozg", "atrapa", "--embedder", "hash", "--katalog", str(tmp_path), *reszta]


def test_main_slucha_tylko_lokalnie_i_szybko_sie_zamyka(monkeypatch, tmp_path):
    wywolania = _podmien_uvicorn(monkeypatch)

    glowny.main(_hash(tmp_path, "--port", "9123"))

    (_, kw), = wywolania
    assert kw["host"] == "127.0.0.1"
    assert kw["port"] == 9123
    assert kw["timeout_graceful_shutdown"] == 2


def test_demo_indeksuje_korpus_do_katalogu(monkeypatch, tmp_path, capsys):
    wywolania = _podmien_uvicorn(monkeypatch)

    glowny.main(_hash(tmp_path))

    assert (tmp_path / "indeks-demo-hash-256.sqlite").exists()
    out = capsys.readouterr().out
    assert "Zindeksowano" in out
    (app, _), = wywolania
    from fastapi.testclient import TestClient

    swiat = TestClient(app, base_url="http://localhost").get("/api/swiat").json()
    assert swiat["wlasciciel"] == "Ada Nowak"
    assert swiat["liczba_wezlow"] > 100


def test_no_demo_bez_ustawien(monkeypatch, tmp_path, capsys):
    wywolania = _podmien_uvicorn(monkeypatch)

    glowny.main(_hash(tmp_path, "--no-demo"))

    assert "ustawienia.toml" in capsys.readouterr().out
    (app, _), = wywolania  # serwer mimo wszystko startuje
    from fastapi.testclient import TestClient

    swiat = TestClient(app, base_url="http://localhost").get("/api/swiat").json()
    assert [w["id"] for w in swiat["wezly"]] == ["internet"]
    assert swiat["wlasciciel"] == "Właściciel"


def test_no_demo_z_folderem_i_wlascicielem(monkeypatch, tmp_path):
    notatki = tmp_path / "moje"
    notatki.mkdir()
    (notatki / "a.md").write_text("# Plan\n\nKupić rower i naprawić dętkę.", encoding="utf-8")
    (tmp_path / "ustawienia.toml").write_text(
        f'wlasciciel = "Jan Kowalski"\n[[folder]]\nsciezka = "{notatki}"\nobszar = "wiedza"\n',
        encoding="utf-8")
    wywolania = _podmien_uvicorn(monkeypatch)

    glowny.main(_hash(tmp_path, "--no-demo"))

    assert (tmp_path / "indeks-hash-256.sqlite").exists()
    from fastapi.testclient import TestClient

    swiat = TestClient(wywolania[0][0], base_url="http://localhost").get("/api/swiat").json()
    assert swiat["wlasciciel"] == "Jan Kowalski"
    assert swiat["liczba_wezlow"] >= 1


def test_embedder_hash():
    from argus.wiedza.embeddingi import EmbedderHash

    assert isinstance(glowny.wybierz_embedder("hash", "m"), EmbedderHash)


def test_embedder_st_bez_biblioteki_wraca_do_hash(monkeypatch, capsys):
    from argus.wiedza import embeddingi
    from argus.wiedza.embeddingi import EmbedderHash

    def brak(self):
        raise RuntimeError("Brak biblioteki sentence-transformers.")

    monkeypatch.setattr(embeddingi.EmbedderST, "_zaladuj", brak)

    assert isinstance(glowny.wybierz_embedder("st", "m"), EmbedderHash)
    assert "hash" in capsys.readouterr().out


def test_fabryka_mozgu_wedlug_argumentow(tmp_path):
    swiat = glowny.generuj_swiat_demo()
    atrapa = glowny.zbuduj_fabryke(parsuj_argumenty(["--mozg", "atrapa"]), swiat)()
    claude = glowny.zbuduj_fabryke(parsuj_argumenty(["--mozg", "claude", "--model", "opus"]), swiat)()
    # Claude tylko na wyraźne życzenie: nie zużywa limitu subskrypcji
    domyslny = glowny.zbuduj_fabryke(parsuj_argumenty(["--katalog", str(tmp_path)]), swiat)()

    assert isinstance(domyslny, MozgLokalny)
    assert isinstance(atrapa, MozgAtrapa)
    assert isinstance(claude, MozgClaude)
    assert claude.model == "opus"
    assert glowny.zbuduj_fabryke(parsuj_argumenty(["--mozg", "claude"]), swiat)().model == "sonnet"
    assert claude.wlasciciel == "Ada Nowak"


def test_fabryka_mozgu_ollama_z_domyslnym_bielikiem_albo_wlasnym_modelem():
    swiat = glowny.generuj_swiat_demo()
    bielik = glowny.zbuduj_fabryke(parsuj_argumenty(["--mozg", "ollama"]), swiat)()
    inny = glowny.zbuduj_fabryke(parsuj_argumenty(["--mozg", "ollama", "--model", "llama3.2"]), swiat)()

    assert isinstance(bielik, MozgOllama)
    assert bielik.model == MODEL_OLLAMY
    assert bielik.wlasciciel == "Ada Nowak"
    assert inny.model == "llama3.2"


def test_embedder_st_inny_blad_ladowania_tez_wraca_do_hash(monkeypatch, capsys):
    from argus.wiedza import embeddingi
    from argus.wiedza.embeddingi import EmbedderHash

    def zepsuty(self):
        raise OSError("brak sieci, uszkodzony cache")

    monkeypatch.setattr(embeddingi.EmbedderST, "_zaladuj", zepsuty)

    assert isinstance(glowny.wybierz_embedder("st", "m"), EmbedderHash)
    assert "brak sieci" in capsys.readouterr().out


def test_no_demo_awaria_indeksowania_daje_pusty_swiat_wlasciciela(monkeypatch, tmp_path, capsys):
    notatki = tmp_path / "n"
    notatki.mkdir()
    (tmp_path / "ustawienia.toml").write_text(
        f'wlasciciel = "Jan Kowalski"\n[[folder]]\nsciezka = "{notatki}"\nobszar = "wiedza"\n',
        encoding="utf-8")

    def pada(*a, **k):
        raise sqlite3.OperationalError("baza uszkodzona")

    monkeypatch.setattr(glowny, "zindeksuj_swiat", pada)
    swiat, wyszukiwarka, graf = glowny.przygotuj_swiat(parsuj_argumenty(_hash(tmp_path, "--no-demo")))

    assert wyszukiwarka is None and graf is None
    assert swiat.wlasciciel == "Jan Kowalski"
    assert [w.id for w in swiat.wezly] == ["internet"]
    assert swiat.liczba_wezlow == 0 and swiat.aktywnosc_24h == (0,) * 24
    assert "baza uszkodzona" in capsys.readouterr().out


def test_demo_awaria_indeksowania_wraca_do_swiata_demo(monkeypatch, tmp_path):
    monkeypatch.setattr(glowny, "zindeksuj_swiat", lambda *a, **k: 1 / 0)
    swiat, wyszukiwarka, graf = glowny.przygotuj_swiat(parsuj_argumenty(_hash(tmp_path)))

    assert wyszukiwarka is None and graf is None and swiat.wlasciciel == "Ada Nowak" and len(swiat.wezly) == 7


@pytest.mark.parametrize("tresc", ['to nie jest toml [[[', '[[folder]]\nobszar = "wiedza"\n',
                                   '[[folder]]\nsciezka = "x"\nobszar = "kosmos"\n'])
def test_zepsute_ustawienia_czysty_blad(monkeypatch, tmp_path, capsys, tresc):
    (tmp_path / "ustawienia.toml").write_text(tresc, encoding="utf-8")
    _podmien_uvicorn(monkeypatch)

    with pytest.raises(SystemExit) as e:
        glowny.main(_hash(tmp_path, "--no-demo"))

    assert e.value.code == 2
    assert "ustawienia.toml" in capsys.readouterr().out


def test_zindeksuj_swiat_wybiera_tryb_wg_kalibracji(monkeypatch, tmp_path):
    from argus.wiedza.embeddingi import EmbedderST
    from argus.wiedza.indeks import Indeks, StatystykaIndeksacji
    from argus.wiedza.ustawienia import Ustawienia

    monkeypatch.setattr(Indeks, "zindeksuj", lambda self, *a, **k: StatystykaIndeksacji())
    u = Ustawienia(foldery=(), wykluczenia=())
    _, s, _ = glowny.zindeksuj_swiat(u, tmp_path / "a.sqlite", EmbedderST("BAAI/bge-m3"))
    assert s.tryb == "wektor"
    _, s, _ = glowny.zindeksuj_swiat(u, tmp_path / "b.sqlite", glowny.EmbedderHash())
    assert s.tryb == "hybryda"


def test_ostrzezenia_o_modelu(capsys, monkeypatch):
    monkeypatch.setattr(glowny, "model_w_cache", lambda model: False)
    glowny.ostrzezenia_o_modelu("BAAI/bge-m3")
    wyjscie = capsys.readouterr().out
    assert "pobiera model BAAI/bge-m3" in wyjscie and "2,2 GB" in wyjscie
    assert "bez skalibrowanego progu" not in wyjscie
    glowny.ostrzezenia_o_modelu("jakis/model")
    assert "bez skalibrowanego progu" in capsys.readouterr().out
    monkeypatch.setattr(glowny, "model_w_cache", lambda model: True)
    glowny.ostrzezenia_o_modelu("BAAI/bge-m3")
    assert capsys.readouterr().out == ""


def test_nazwa_pliku_indeksu_zalezy_od_embeddera():
    from argus.wiedza.embeddingi import EmbedderHash, EmbedderST

    assert glowny.nazwa_pliku_indeksu(True, EmbedderST("BAAI/bge-m3")) == "indeks-demo-baai-bge-m3.sqlite"
    assert glowny.nazwa_pliku_indeksu(False, EmbedderST("BAAI/bge-m3")) == "indeks-baai-bge-m3.sqlite"
    assert glowny.nazwa_pliku_indeksu(False, EmbedderHash()) == "indeks-hash-256.sqlite"


def test_awaryjny_hash_nie_kasuje_indeksu_modelu(monkeypatch, tmp_path):
    from argus.wiedza.embeddingi import EmbedderHash
    from argus.wiedza.indeks import Indeks

    class Model(EmbedderHash):
        def __init__(self):
            super().__init__(64)
            self.nazwa = "BAAI/bge-m3"

    _podmien_uvicorn(monkeypatch)
    monkeypatch.setattr(glowny, "wybierz_embedder", lambda nazwa, model: Model())
    glowny.main(_hash(tmp_path))  # start z "modelem"
    plik_modelu = tmp_path / "indeks-demo-baai-bge-m3.sqlite"
    przed = Indeks(plik_modelu).liczba_fragmentow()
    assert przed > 0

    monkeypatch.undo()
    _podmien_uvicorn(monkeypatch)
    glowny.main(_hash(tmp_path))  # start z awaryjnym hashem

    assert (tmp_path / "indeks-demo-hash-256.sqlite").exists()
    assert Indeks(plik_modelu).liczba_fragmentow() == przed


def test_czas_indeksowania_z_przecinkiem(monkeypatch, tmp_path, capsys):
    _podmien_uvicorn(monkeypatch)

    glowny.main(_hash(tmp_path))

    linia = next(l for l in capsys.readouterr().out.splitlines() if l.startswith("Zindeksowano"))
    assert re.search(r"\d+,\d s\)\.$", linia)


def test_ostrzezenie_o_pominietych_plikach(monkeypatch, tmp_path, capsys):
    import argus.wiedza.skaner as skaner

    monkeypatch.setattr(skaner, "MAKS_ROZMIAR", 10)
    moje = tmp_path / "moje"
    moje.mkdir()
    (moje / "male.md").write_text("ok", encoding="utf-8")
    (moje / "duze.md").write_text("x" * 50, encoding="utf-8")
    (tmp_path / "ustawienia.toml").write_text(
        f'[[folder]]\nsciezka = "{moje}"\nobszar = "wiedza"\n', encoding="utf-8")
    _podmien_uvicorn(monkeypatch)

    glowny.main(_hash(tmp_path, "--no-demo"))

    out = capsys.readouterr().out
    assert "Ostrzeżenie: pominięto pliki: 1 za dużych" in out


def test_ostrzezenie_o_pominietych_brak_gdy_nic_nie_pominieto():
    from argus.wiedza.skaner import Pominiete

    assert glowny.ostrzezenie_o_pominietych(Pominiete()) is None
    assert "2 bez dostępu" in glowny.ostrzezenie_o_pominietych(Pominiete(bez_dostepu=2))


def test_podpowiedz_o_starych_plikach_indeksu(monkeypatch, tmp_path, capsys):
    _podmien_uvicorn(monkeypatch)
    (tmp_path / "indeks.sqlite").write_bytes(b"")
    (tmp_path / "indeks-demo.sqlite").write_bytes(b"")

    glowny.main(_hash(tmp_path))

    out = capsys.readouterr().out
    linie = [l for l in out.splitlines() if "indeks.sqlite" in l]
    assert len(linie) == 1
    assert "indeks-demo.sqlite" in linie[0] and "usunąć" in linie[0]
    assert (tmp_path / "indeks.sqlite").exists()  # nic nie kasujemy


def test_brak_podpowiedzi_bez_starych_plikow(monkeypatch, tmp_path, capsys):
    _podmien_uvicorn(monkeypatch)

    glowny.main(_hash(tmp_path))

    assert "nieużywane" not in capsys.readouterr().out


def test_start_loguje_graf(monkeypatch, tmp_path, capsys):
    _podmien_uvicorn(monkeypatch)

    glowny.main(_hash(tmp_path))

    linia = next(l for l in capsys.readouterr().out.splitlines() if l.startswith("Graf wiedzy:"))
    assert re.search(r"Graf wiedzy: \d+ \w+, \d+ \w+ \(\d+,\d s\)", linia)


def test_start_podaje_liczbe_polaczen_z_grafu(monkeypatch, tmp_path):
    wywolania = _podmien_uvicorn(monkeypatch)

    glowny.main(_hash(tmp_path))

    from fastapi.testclient import TestClient

    klient = TestClient(wywolania[0][0], base_url="http://localhost")
    graf = klient.get("/api/graf").json()
    assert klient.get("/api/swiat").json()["liczba_polaczen"] == len(graf["relacje"]) > 0


def test_blad_grafu_nie_zatrzymuje_startu(monkeypatch, tmp_path, capsys):
    wywolania = _podmien_uvicorn(monkeypatch)

    def pada(*a, **k):
        raise RuntimeError("graf zepsuty")

    monkeypatch.setattr(glowny, "zbuduj_graf", pada)
    glowny.main(_hash(tmp_path))

    assert "graf zepsuty" in capsys.readouterr().out
    from fastapi.testclient import TestClient

    klient = TestClient(wywolania[0][0], base_url="http://localhost")
    assert klient.get("/api/graf").json()["statystyki"]["byty"] == 0
    swiat = klient.get("/api/swiat").json()
    assert swiat["liczba_wezlow"] > 100 and swiat["liczba_polaczen"] == 0


@pytest.mark.parametrize("n, byty, relacje", [
    (1, "byt", "relacja"), (2, "byty", "relacje"), (5, "bytów", "relacji"),
    (12, "bytów", "relacji"), (22, "byty", "relacje"), (203, "byty", "relacje"),
])
def test_log_grafu_odmienia_liczebniki(monkeypatch, capsys, n, byty, relacje):
    from argus.graf.model import Byt, Relacja

    graf = Graf(tuple(Byt(f"d:{i}", "x", "dokument", "wiedza", 1) for i in range(n)),
                tuple(Relacja(f"d:{i}", "d:0", "podobny") for i in range(n)))
    monkeypatch.setattr(glowny, "zbuduj_graf", lambda indeks: graf)

    glowny.zbuduj_graf_przy_starcie(None)

    assert f"Graf wiedzy: {n} {byty}, {n} {relacje} (" in capsys.readouterr().out


def test_log_grafu_podaje_pominiete_byty(monkeypatch, capsys):
    monkeypatch.setattr(glowny, "zbuduj_graf", lambda indeks: Graf((), (), pominiete_byty=5))

    glowny.zbuduj_graf_przy_starcie(None)

    assert "pominięto 5 bytów (limit)" in capsys.readouterr().out


def test_bez_flagi_mozg_z_zapisanego_wyboru_a_flaga_ma_pierwszenstwo(tmp_path):
    swiat = glowny.generuj_swiat_demo()
    (tmp_path / "mozg.json").write_text('{"mozg": "ollama"}')
    zapisany = glowny.zbuduj_wybor(parsuj_argumenty(["--katalog", str(tmp_path)]), swiat)
    z_flagi = glowny.zbuduj_wybor(parsuj_argumenty(["--katalog", str(tmp_path), "--mozg", "lokalny"]), swiat)

    assert zapisany.aktualny == "ollama"
    assert z_flagi.aktualny == "lokalny"


def test_atrapa_w_wyborze_tylko_na_zyczenie(tmp_path):
    swiat = glowny.generuj_swiat_demo()
    zwykly = glowny.zbuduj_wybor(parsuj_argumenty(["--katalog", str(tmp_path)]), swiat)
    testowy = glowny.zbuduj_wybor(parsuj_argumenty(["--katalog", str(tmp_path), "--mozg", "atrapa"]), swiat)

    assert list(zwykly.tworcy) == ["lokalny", "router", "ollama", "claude"]
    assert "atrapa" in testowy.tworcy


def test_router_niedostepny_bez_kluczy_a_z_kluczem_dostepny(tmp_path, monkeypatch):
    for zmienna in ("GROQ_API_KEY", "GEMINI_API_KEY", "MISTRAL_API_KEY", "OPENROUTER_API_KEY"):
        monkeypatch.delenv(zmienna, raising=False)
    monkeypatch.setattr(glowny, "sprawdz_ollame", lambda adres, model: "Ollama nie działa")
    swiat = glowny.generuj_swiat_demo()
    wybor = glowny.zbuduj_wybor(parsuj_argumenty(["--katalog", str(tmp_path)]), swiat)
    assert "klucze.json" in wybor.powod_niedostepnosci("router")

    (tmp_path / "klucze.json").write_text('{"groq": "k"}')
    assert wybor.powod_niedostepnosci("router") is None
    router = wybor.utworz("router")
    assert [e for e, _, _ in router.ogniwa] == ["Groq"]  # Bielik tylko, gdy Ollama działa


def test_router_dolacza_bielika_gdy_ollama_dziala(tmp_path, monkeypatch):
    monkeypatch.setattr(glowny, "sprawdz_ollame", lambda adres, model: None)
    (tmp_path / "klucze.json").write_text('{"gemini": "k"}')
    wybor = glowny.zbuduj_wybor(parsuj_argumenty(["--katalog", str(tmp_path)]), glowny.generuj_swiat_demo())
    assert [e for e, _, _ in wybor.utworz("router").ogniwa] == ["Gemini", "Bielik"]


def test_skroc_sciezke_chowa_katalog_domowy(tmp_path):
    assert glowny.skroc_sciezke(Path.home() / ".argus" / "klucze.json") == "~/.argus/klucze.json"
    assert glowny.skroc_sciezke(Path("/inne/klucze.json")) == "/inne/klucze.json"


def test_siec_domowa_slucha_w_sieci_z_kluczem(monkeypatch, tmp_path, capsys):
    wywolania = _podmien_uvicorn(monkeypatch)
    monkeypatch.setattr(glowny, "adres_w_sieci", lambda: "192.168.1.20")
    utworzone = {}
    prawdziwe = glowny.utworz_aplikacje

    def podglad(*a, **kw):
        utworzone.update(kw)
        return prawdziwe(*a, **kw)

    monkeypatch.setattr(glowny, "utworz_aplikacje", podglad)
    glowny.main(_hash(tmp_path, "--port", "9123", "--siec-domowa"))

    (_, kw), = wywolania
    assert kw["host"] == "0.0.0.0"
    assert kw["access_log"] is False  # log zapytań zawierałby ?klucz=
    dostep = utworzone["dostep"]
    assert "192.168.1.20" in dostep.hosty
    assert dostep.klucz == (tmp_path / "klucz_dostepu").read_text()
    wyjscie = capsys.readouterr().out
    assert f"http://192.168.1.20:9123/?klucz={dostep.klucz}" in wyjscie


def test_bez_siec_domowa_brak_dostepu_z_sieci(monkeypatch, tmp_path):
    _podmien_uvicorn(monkeypatch)
    utworzone = {}
    prawdziwe = glowny.utworz_aplikacje
    monkeypatch.setattr(glowny, "utworz_aplikacje", lambda *a, **kw: utworzone.update(kw) or prawdziwe(*a, **kw))
    glowny.main(_hash(tmp_path))
    assert utworzone["dostep"] is None
    assert not (tmp_path / "klucz_dostepu").exists()


def test_main_daje_agentowi_narzedzia_i_audyt_w_katalogu(monkeypatch, tmp_path):
    _podmien_uvicorn(monkeypatch)
    utworzone = {}
    prawdziwe = glowny.utworz_aplikacje
    monkeypatch.setattr(glowny, "utworz_aplikacje", lambda *a, **kw: utworzone.update(kw) or prawdziwe(*a, **kw))
    glowny.main(_hash(tmp_path))
    nazwy = [n.nazwa for n in utworzone["narzedzia_agenta"]()]
    assert nazwy == ["szukaj_w_dokumentach", "czytaj_dokument", "szukaj_w_wikipedii", "pobierz_strone", "zapisz_notatke"]
    assert utworzone["audyt"].plik == tmp_path / "audyt.jsonl"


def test_rozpoznawanie_auto_wybiera_whisper_gdy_dostepny(monkeypatch, tmp_path):
    _podmien_uvicorn(monkeypatch)
    utworzone = {}
    prawdziwe = glowny.utworz_aplikacje
    monkeypatch.setattr(glowny, "utworz_aplikacje", lambda *a, **kw: utworzone.update(kw) or prawdziwe(*a, **kw))
    monkeypatch.setattr(glowny, "whisper_niedostepny", lambda: None)
    monkeypatch.setattr(glowny.RozpoznawaczWhisper, "rozgrzej", lambda self: None)
    glowny.main(_hash(tmp_path))
    assert utworzone["rozpoznawacz"].nazwa == "whisper"


def test_rozpoznawanie_auto_bez_whispera_zostaje_przy_przegladarce(monkeypatch, tmp_path, capsys):
    _podmien_uvicorn(monkeypatch)
    utworzone = {}
    prawdziwe = glowny.utworz_aplikacje
    monkeypatch.setattr(glowny, "utworz_aplikacje", lambda *a, **kw: utworzone.update(kw) or prawdziwe(*a, **kw))
    monkeypatch.setattr(glowny, "whisper_niedostepny", lambda: "Brak biblioteki: uv sync --extra glos")
    glowny.main(_hash(tmp_path))
    assert utworzone["rozpoznawacz"] is None
    assert "uv sync --extra glos" in capsys.readouterr().out


def test_rozpoznawanie_przegladarka_na_zyczenie(monkeypatch, tmp_path):
    _podmien_uvicorn(monkeypatch)
    utworzone = {}
    prawdziwe = glowny.utworz_aplikacje
    monkeypatch.setattr(glowny, "utworz_aplikacje", lambda *a, **kw: utworzone.update(kw) or prawdziwe(*a, **kw))
    monkeypatch.setattr(glowny, "whisper_niedostepny", lambda: None)
    glowny.main(_hash(tmp_path, "--rozpoznawanie", "przegladarka"))
    assert utworzone["rozpoznawacz"] is None


@pytest.mark.skipif(shutil.which("openssl") is None, reason="brak openssl")
def test_https_w_sieci_domowej_uruchamia_serwer_z_certyfikatem(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(glowny, "adres_w_sieci", lambda: "192.168.1.20")
    wywolania = _podmien_uvicorn(monkeypatch)

    glowny.main(_hash(tmp_path, "--siec-domowa", "--https"))

    (app, kw), = wywolania
    assert kw["ssl_certfile"] == str(tmp_path / "tls" / "serwer.pem")
    assert kw["ssl_keyfile"] == str(tmp_path / "tls" / "serwer.key")
    out = capsys.readouterr().out
    assert "https://192.168.1.20:8765/?klucz=" in out
    assert "certyfikat-argus.crt" in out
    from fastapi.testclient import TestClient

    klient = TestClient(app, base_url="https://localhost", client=("127.0.0.1", 50000))
    assert klient.get("/certyfikat-argus.crt").status_code == 200


def test_https_bez_sieci_domowej_to_blad(monkeypatch, tmp_path):
    _podmien_uvicorn(monkeypatch)
    with pytest.raises(SystemExit):
        glowny.main(_hash(tmp_path, "--https"))


USTAWIENIA_CHMURY = '[chmura]\nadres = "argus.twoj-tailnet.ts.net"\ndozwoleni = ["ty@example.com"]\n'


def _chmura(tmp_path, ustawienia: str | None = USTAWIENIA_CHMURY, *reszta):
    if ustawienia is not None:
        (tmp_path / "ustawienia.toml").write_text(ustawienia, encoding="utf-8")
    return ["--chmura", "--embedder", "hash", "--katalog", str(tmp_path), *reszta]


def test_chmura_bez_ustawien_konczy_sie_bledem(monkeypatch, tmp_path, capsys):
    _podmien_uvicorn(monkeypatch)
    with pytest.raises(SystemExit) as wyjscie:
        glowny.main(_chmura(tmp_path, None))
    assert wyjscie.value.code == 2
    assert "[chmura]" in capsys.readouterr().out


def test_chmura_bez_dozwolonych_konczy_sie_bledem(monkeypatch, tmp_path, capsys):
    _podmien_uvicorn(monkeypatch)
    with pytest.raises(SystemExit) as wyjscie:
        glowny.main(_chmura(tmp_path, '[chmura]\nadres = "argus.x.ts.net"\ndozwoleni = []\n'))
    assert wyjscie.value.code == 2
    assert "dozwoleni" in capsys.readouterr().out


def test_chmura_i_siec_domowa_wykluczaja_sie(monkeypatch, tmp_path):
    _podmien_uvicorn(monkeypatch)
    with pytest.raises(SystemExit) as wyjscie:
        glowny.main(_chmura(tmp_path, USTAWIENIA_CHMURY, "--siec-domowa"))
    assert wyjscie.value.code == 2


def test_chmura_wylacza_demo_i_slucha_na_petli(monkeypatch, tmp_path):
    wywolania = _podmien_uvicorn(monkeypatch)
    utworzone = {}
    prawdziwe = glowny.utworz_aplikacje
    monkeypatch.setattr(glowny, "utworz_aplikacje", lambda *a, **kw: utworzone.update(kw) or prawdziwe(*a, **kw))
    glowny.main(_chmura(tmp_path))

    (_, kw), = wywolania
    assert kw["host"] == "127.0.0.1"
    assert kw["access_log"] is False
    assert utworzone["dostep"] is None
    chmura = utworzone["chmura"]
    assert chmura.hosty == ("argus.twoj-tailnet.ts.net",)
    assert chmura.dozwoleni == frozenset({"ty@example.com"})
    assert not list(tmp_path.glob("indeks-demo-*"))  # bez świata Ady
    assert list(tmp_path.glob("indeks-*.sqlite"))


def test_chmura_domyslny_mozg_router_a_bielik_i_claude_niedostepne(tmp_path):
    (tmp_path / "mozg.json").write_text('{"mozg": "ollama"}')  # wybór przeniesiony z Maca
    wybor = glowny.zbuduj_wybor(parsuj_argumenty(["--chmura", "--katalog", str(tmp_path)]), glowny.generuj_swiat_demo())
    assert wybor.aktualny == "router"
    assert "chmurze" in wybor.powod_niedostepnosci("ollama")
    assert "chmurze" in wybor.powod_niedostepnosci("claude")

    swiezy = tmp_path / "nowy"
    wybor = glowny.zbuduj_wybor(parsuj_argumenty(["--chmura", "--katalog", str(swiezy)]), glowny.generuj_swiat_demo())
    assert wybor.aktualny == "router"


def test_rozpoznawanie_auto_w_chmurze_faster_whisper(monkeypatch, tmp_path):
    _podmien_uvicorn(monkeypatch)
    utworzone = {}
    prawdziwe = glowny.utworz_aplikacje
    monkeypatch.setattr(glowny, "utworz_aplikacje", lambda *a, **kw: utworzone.update(kw) or prawdziwe(*a, **kw))
    monkeypatch.setattr(glowny, "faster_whisper_niedostepny", lambda: None)
    monkeypatch.setattr(glowny.RozpoznawaczFasterWhisper, "rozgrzej", lambda self: None)
    glowny.main(_chmura(tmp_path))
    assert utworzone["rozpoznawacz"].nazwa == "faster-whisper"


def test_rozpoznawanie_auto_w_chmurze_bez_biblioteki_przegladarka(monkeypatch, tmp_path, capsys):
    _podmien_uvicorn(monkeypatch)
    utworzone = {}
    prawdziwe = glowny.utworz_aplikacje
    monkeypatch.setattr(glowny, "utworz_aplikacje", lambda *a, **kw: utworzone.update(kw) or prawdziwe(*a, **kw))
    monkeypatch.setattr(glowny, "faster_whisper_niedostepny", lambda: "Brak biblioteki: uv sync --extra serwer")
    glowny.main(_chmura(tmp_path))
    assert utworzone["rozpoznawacz"] is None
    assert "--extra serwer" in capsys.readouterr().out


def test_rozpoznawanie_groq_z_kluczem(monkeypatch, tmp_path):
    _podmien_uvicorn(monkeypatch)
    utworzone = {}
    prawdziwe = glowny.utworz_aplikacje
    monkeypatch.setattr(glowny, "utworz_aplikacje", lambda *a, **kw: utworzone.update(kw) or prawdziwe(*a, **kw))
    (tmp_path / "klucze.json").write_text('{"groq": "k"}')
    glowny.main(_chmura(tmp_path, USTAWIENIA_CHMURY, "--rozpoznawanie", "groq"))
    assert utworzone["rozpoznawacz"].nazwa == "groq"


def test_rozpoznawanie_groq_bez_klucza_blad_startu(monkeypatch, tmp_path, capsys):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    _podmien_uvicorn(monkeypatch)
    with pytest.raises(SystemExit) as wyjscie:
        glowny.main(_chmura(tmp_path, USTAWIENIA_CHMURY, "--rozpoznawanie", "groq"))
    assert wyjscie.value.code == 2
    assert "groq" in capsys.readouterr().out.lower()
