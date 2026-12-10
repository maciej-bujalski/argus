import pytest

from argus.demo import ustawienia_demo
from argus.graf.frazy import nazwy, pojecia, wspolwystepowanie
from argus.graf.model import Relacja
from argus.wiedza.embeddingi import EmbedderHash
from argus.wiedza.indeks import Dokument, Indeks
from argus.wiedza.skaner import skanuj
from argus.wiedza.szukaj import STOP


@pytest.fixture(scope="module")
def dokumenty_demo():
    ind = Indeks(":memory:")
    ind.zindeksuj(skanuj(ustawienia_demo()), EmbedderHash())
    return ind.dokumenty()


def _dok(nazwa: str, tekst: str) -> Dokument:
    return Dokument(nazwa, "projekty", tekst, 1)


def test_odmiana_to_jedno_pojecie():
    dokumenty = [
        _dok("a.md", "Prognoza zużycia energii. Prognoza dla miasta, kolejna prognoza."),
        _dok("b.md", "Nowe prognozy pogody oraz sezonowe zapachy kawiarni."),
        _dok("c.md", "Wynik prognozie przypisano błędnie; lasy brzozowe szumiały."),
    ] + [_dok(f"t{i}.md", f"Osobny temat numer {i}: {slowo} i {slowo}ek.")
         for i, slowo in enumerate(["gotowanie", "szachy", "ogrodnictwo", "malarstwo", "fotografia",
                                    "zeglarstwo", "wspinaczka"])]
    wynik = pojecia(dokumenty)
    for wzgledna in ("a.md", "b.md", "c.md"):
        assert [n for k, n, _ in wynik[wzgledna] if k == "progn"] == ["prognoza"]


def test_slowa_pomocnicze_nie_sa_pojeciami(dokumenty_demo):
    for lista in pojecia(dokumenty_demo).values():
        for klucz, _, _ in lista:
            slowa = klucz.split("-")
            assert slowa[0] not in STOP and slowa[-1] not in STOP


def test_pojecia_demo(dokumenty_demo):
    wynik = pojecia(dokumenty_demo)
    assert any(k.split("-")[0] == "rower" or "rower" in k.split("-")
               for k, _, _ in wynik["Projekty/Rowery miejskie/README.md"])
    assert all(len(lista) <= 5 for lista in wynik.values())


def test_nazwy_skroty():
    dokumenty = [
        _dok("a.md", "Dane z PSE i raport PDF, plik CSV."),
        _dok("b.md", "Operator PSE publikuje dane; eksport PDF."),
        _dok("c.md", "Tylko ABC tutaj."),
    ]
    wynik = nazwy(dokumenty)
    assert wynik["a.md"] == [("pse", "PSE")]
    assert wynik["b.md"] == [("pse", "PSE")]
    assert wynik["c.md"] == []


def test_nazwy_bez_narzedzi():
    dokumenty = [_dok("a.md", "Użycie SQL oraz DBT."), _dok("b.md", "Znów SQL i DBT.")]
    assert nazwy(dokumenty) == {"a.md": [], "b.md": []}


def test_wspolwystepowanie_prog_i_kolejnosc():
    przypisania = {
        "a.md": {"p:progn", "a:pse", "n:dbt"},
        "b.md": {"a:pse", "p:progn"},
        "c.md": {"n:dbt"},
    }
    relacje = wspolwystepowanie(przypisania)
    assert relacje == [Relacja("a:pse", "p:progn", "wspolwystepuje", 2.0)]


def test_deterministyczne(dokumenty_demo):
    assert pojecia(dokumenty_demo) == pojecia(list(dokumenty_demo))
    assert nazwy(dokumenty_demo) == nazwy(list(dokumenty_demo))
