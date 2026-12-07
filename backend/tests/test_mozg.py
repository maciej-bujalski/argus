import json
import os
import time

import pytest

from argus.mozg import BladMozgu, MozgAtrapa, MozgClaude, _popen_linie


def delta(tekst):
    return json.dumps({
        "type": "stream_event",
        "event": {
            "type": "content_block_delta",
            "index": 0,
            "delta": {"type": "text_delta", "text": tekst},
        },
    })


def wynik(tekst="", sesja="s1", blad=False):
    return json.dumps(
        {"type": "result", "is_error": blad, "session_id": sesja, "result": tekst}
    )


class FalszywyStrumien:
    """Udaje _popen_linie: zapamiętuje polecenia i zwraca przygotowane linie."""

    def __init__(self, *serie):
        self.serie = list(serie)
        self.polecenia = []
        self.katalogi = []

    def __call__(self, polecenie, katalog):
        self.polecenia.append(polecenie)
        self.katalogi.append(katalog)
        return self.serie.pop(0)


LINIE = [delta("Do "), delta("usług"), wynik("Do usług")]


def test_strumien_sklada_fragmenty_tekstu(tmp_path):
    mozg = MozgClaude(uruchom_strumien=FalszywyStrumien(LINIE), katalog=tmp_path)

    assert list(mozg.strumien("hej")) == ["Do ", "usług"]


def test_drugie_pytanie_wznawia_sesje(tmp_path):
    proces = FalszywyStrumien(LINIE, LINIE, LINIE)
    mozg = MozgClaude(uruchom_strumien=proces, katalog=tmp_path)

    list(mozg.strumien("pierwsze"))
    list(mozg.strumien("drugie"))
    mozg.reset()
    list(mozg.strumien("trzecie"))

    assert "--resume" not in proces.polecenia[0]
    i = proces.polecenia[1].index("--resume")
    assert proces.polecenia[1][i + 1] == "s1"
    assert "--resume" not in proces.polecenia[2]


def test_polecenie_strumieniowe(tmp_path):
    proces = FalszywyStrumien(LINIE)
    mozg = MozgClaude(uruchom_strumien=proces, katalog=tmp_path, model="haiku")

    list(mozg.strumien("test"))

    p = proces.polecenia[0]
    assert p[p.index("--output-format") + 1] == "stream-json"
    assert "--verbose" in p
    assert "--include-partial-messages" in p
    assert p[p.index("--tools") + 1] == ""
    assert "--strict-mcp-config" in p
    assert p[p.index("--setting-sources") + 1] == ""
    assert "ARGUS" in p[p.index("--system-prompt") + 1]
    assert p[p.index("--model") + 1] == "haiku"
    assert p[-2:] == ["--", "test"]
    assert proces.katalogi[0] == tmp_path


def test_tekst_z_myslnikiem_nie_jest_opcja_cli(tmp_path):
    mozg = MozgClaude(katalog=tmp_path)

    for tekst in ("-x", "--version", "--settings /tmp/x.json"):
        assert mozg.zbuduj_polecenie(tekst)[-2:] == ["--", tekst]


def test_pytanie_zaczynajace_sie_od_myslnika_dziala(tmp_path):
    proces = FalszywyStrumien(LINIE)
    mozg = MozgClaude(uruchom_strumien=proces, katalog=tmp_path)

    assert list(mozg.strumien("-x nic")) == ["Do ", "usług"]
    assert proces.polecenia[0][-2:] == ["--", "-x nic"]


def test_instrukcja_zna_wlasciciela(tmp_path):
    proces = FalszywyStrumien(LINIE)
    mozg = MozgClaude(uruchom_strumien=proces, katalog=tmp_path, wlasciciel="Ada Nowak")

    list(mozg.strumien("hej"))

    p = proces.polecenia[0]
    instrukcja = p[p.index("--system-prompt") + 1]
    assert "asystent Ada Nowak" in instrukcja
    assert "Macieja" not in instrukcja


def test_katalog_roboczy_jest_tworzony(tmp_path):
    katalog = tmp_path / "nowy" / ".argus"
    mozg = MozgClaude(uruchom_strumien=FalszywyStrumien(LINIE), katalog=katalog)

    list(mozg.strumien("hej"))

    assert katalog.is_dir()


def test_smieci_w_strumieniu_sa_pomijane(tmp_path):
    linie = [
        "to nie json", delta("Do "), "", json.dumps({"type": "system", "subtype": "init"}),
        delta("usług"), "[1, 2]", wynik("Do usług"),
    ]
    mozg = MozgClaude(uruchom_strumien=FalszywyStrumien(linie), katalog=tmp_path)

    assert list(mozg.strumien("hej")) == ["Do ", "usług"]


def test_brak_tekstu_to_blad(tmp_path):
    mozg = MozgClaude(uruchom_strumien=FalszywyStrumien([wynik("")]), katalog=tmp_path)

    with pytest.raises(BladMozgu):
        list(mozg.strumien("hej"))


def test_result_z_bledem_to_blad(tmp_path):
    linie = [wynik("limit", blad=True)]
    mozg = MozgClaude(uruchom_strumien=FalszywyStrumien(linie), katalog=tmp_path)

    with pytest.raises(BladMozgu, match="limit"):
        list(mozg.strumien("hej"))


def test_blad_nie_zapisuje_sesji(tmp_path):
    proces = FalszywyStrumien([wynik("limit", sesja="zla", blad=True)], LINIE)
    mozg = MozgClaude(uruchom_strumien=proces, katalog=tmp_path)

    with pytest.raises(BladMozgu):
        list(mozg.strumien("hej"))
    list(mozg.strumien("jeszcze raz"))

    assert "--resume" not in proces.polecenia[1]


def test_brak_programu_claude_to_blad(tmp_path):
    def brak(polecenie, katalog):
        raise FileNotFoundError("claude")

    mozg = MozgClaude(uruchom_strumien=brak, katalog=tmp_path)

    with pytest.raises(BladMozgu):
        list(mozg.strumien("hej"))


def test_atrapa_zwraca_kolejne_odpowiedzi():
    atrapa = MozgAtrapa(["Raz dwa.", "Trzy."], opoznienie_s=0)

    assert "".join(atrapa.strumien("a")) == "Raz dwa."
    assert "".join(atrapa.strumien("b")) == "Trzy."
    assert "".join(atrapa.strumien("c")) == "Raz dwa."


def test_atrapa_dzieli_na_slowa_i_ma_domyslne_odpowiedzi():
    atrapa = MozgAtrapa(opoznienie_s=0)

    fragmenty = list(atrapa.strumien("a"))

    assert len(fragmenty) > 1
    assert "".join(fragmenty).strip()
    atrapa.reset()


# --- prawdziwy _popen_linie na zastępczym programie ---

def test_popen_linie_zwraca_linie(tmp_path):
    linie = list(_popen_linie(["python3", "-c", "print('a'); print('b')"], tmp_path))

    assert [l.strip() for l in linie] == ["a", "b"]


def test_popen_linie_blad_bez_tekstu_pokazuje_stderr(tmp_path):
    kod = "import sys; sys.stderr.write('kaput'); sys.exit(3)"

    with pytest.raises(BladMozgu, match="kaput"):
        list(_popen_linie(["python3", "-c", kod], tmp_path))


def test_popen_linie_blad_po_linii_init_pokazuje_stderr(tmp_path):
    kod = (
        "import sys; print('{\"type\":\"system\",\"subtype\":\"init\"}');"
        "sys.stderr.write('brak logowania'); sys.exit(1)"
    )

    with pytest.raises(BladMozgu, match="brak logowania"):
        list(_popen_linie(["python3", "-c", kod], tmp_path))


def test_strumien_laczy_blad_cli_ze_stderr(tmp_path):
    kod = (
        "import sys; print('{\"type\":\"system\",\"subtype\":\"init\"}');"
        "sys.stderr.write('brak sieci'); sys.exit(1)"
    )
    mozg = MozgClaude(
        uruchom_strumien=lambda p, k: _popen_linie(["python3", "-c", kod], k),
        katalog=tmp_path,
    )

    with pytest.raises(BladMozgu, match="brak sieci"):
        list(mozg.strumien("hej"))


KOD_WISI = "import os, time; print(os.getpid(), flush=True); time.sleep(60)"


def proces_nie_zyje(pid, czas_s=3.0):
    koniec = time.monotonic() + czas_s
    while time.monotonic() < koniec:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        time.sleep(0.05)
    return False


def test_popen_linie_zabija_proces_gdy_odbiorca_przestaje(tmp_path):
    gen = _popen_linie(["python3", "-c", KOD_WISI], tmp_path)
    pid = int(next(gen))
    gen.close()

    assert proces_nie_zyje(pid)


def test_popen_linie_limit_czasu_zabija_proces(tmp_path):
    gen = _popen_linie(["python3", "-c", KOD_WISI], tmp_path, limit_s=0.5)
    pid = int(next(gen))

    with pytest.raises(BladMozgu, match="na czas"):
        next(gen)
    assert proces_nie_zyje(pid)


def test_przerwij_zabija_proces_i_nie_rusza_sesji(tmp_path):
    kod = (
        "import os, time, json; "
        "print(json.dumps({'type':'stream_event','event':{'type':'content_block_delta',"
        "'delta':{'type':'text_delta','text':str(os.getpid())}}}), flush=True); "
        "time.sleep(60)"
    )
    mozg = MozgClaude(katalog=tmp_path)
    mozg.sesja = "stara"
    mozg.zbuduj_polecenie = lambda tekst: ["python3", "-c", kod]
    gen = mozg.strumien("x")
    pid = int(next(gen))
    mozg.przerwij()
    assert list(gen) == []  # strumień kończy się cicho, bez BladMozgu
    assert proces_nie_zyje(pid)
    assert mozg.sesja == "stara"


def test_przerwij_bez_biegu_jest_bezpieczne(tmp_path):
    mozg = MozgClaude(katalog=tmp_path)
    mozg.przerwij()
    MozgAtrapa().przerwij()


def test_atrapa_przerwij_zatrzymuje_strumien():
    atrapa = MozgAtrapa(["a b c"], opoznienie_s=0)
    gen = atrapa.strumien("x")
    assert next(gen) == "a "
    atrapa.przerwij()
    assert list(gen) == []


def test_atrapa_z_blokiem_fragmentow_cytuje_zrodlo():
    from argus.mozg import MozgAtrapa

    m = MozgAtrapa(["Tak."], opoznienie_s=0)
    z_kontekstem = "".join(m.strumien("Fragmenty z mojego świata:\n[1] a.md\ntekst\n\nPytanie użytkownika:\n?"))
    bez = "".join(m.strumien("zwykłe pytanie"))

    assert z_kontekstem == "Tak. [1]"
    assert bez == "Tak."
