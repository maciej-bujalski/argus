import json
import subprocess

import pytest

from argus.mozg import BladMozgu, MozgClaude


class FalszywyProces:
    """Udaje subprocess.run: zapamiętuje polecenia i zwraca przygotowane odpowiedzi."""

    def __init__(self, *odpowiedzi):
        self.odpowiedzi = list(odpowiedzi)
        self.polecenia = []

    def __call__(self, polecenie, **kwargs):
        self.polecenia.append(polecenie)
        tresc = self.odpowiedzi.pop(0)
        return subprocess.CompletedProcess(polecenie, 0, stdout=json.dumps(tresc), stderr="")


def odp(tekst, sesja="s1", blad=False):
    return {"result": tekst, "session_id": sesja, "is_error": blad}


def test_zwraca_tekst_odpowiedzi(tmp_path):
    proces = FalszywyProces(odp("Do usług, sir."))
    mozg = MozgClaude(uruchom=proces, katalog=tmp_path)

    assert mozg.odpowiedz("Cześć") == "Do usług, sir."


def test_pierwsze_pytanie_bez_wznowienia_kolejne_z_ta_sama_sesja(tmp_path):
    proces = FalszywyProces(odp("A", "sesja-1"), odp("B", "sesja-1"))
    mozg = MozgClaude(uruchom=proces, katalog=tmp_path)

    mozg.odpowiedz("pierwsze")
    mozg.odpowiedz("drugie")

    assert "--resume" not in proces.polecenia[0]
    i = proces.polecenia[1].index("--resume")
    assert proces.polecenia[1][i + 1] == "sesja-1"


def test_reset_zaczyna_nowa_rozmowe(tmp_path):
    proces = FalszywyProces(odp("A"), odp("B"))
    mozg = MozgClaude(uruchom=proces, katalog=tmp_path)

    mozg.odpowiedz("pierwsze")
    mozg.reset()
    mozg.odpowiedz("drugie")

    assert "--resume" not in proces.polecenia[1]


def test_polecenie_wylacza_narzedzia_i_ustawia_osobowosc(tmp_path):
    proces = FalszywyProces(odp("A"))
    mozg = MozgClaude(uruchom=proces, katalog=tmp_path, model="haiku")

    mozg.odpowiedz("test")

    polecenie = proces.polecenia[0]
    assert polecenie[polecenie.index("--tools") + 1] == ""
    assert "ARGUS" in polecenie[polecenie.index("--system-prompt") + 1]
    assert polecenie[polecenie.index("--model") + 1] == "haiku"
    assert polecenie[-1] == "test"


def test_blad_modelu_rzuca_wyjatek(tmp_path):
    proces = FalszywyProces(odp("limit", blad=True))
    mozg = MozgClaude(uruchom=proces, katalog=tmp_path)

    with pytest.raises(BladMozgu):
        mozg.odpowiedz("test")
