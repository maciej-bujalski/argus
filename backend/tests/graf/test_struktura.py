import pytest

from argus.demo import ustawienia_demo
from argus.graf.struktura import byty_struktury, znajdz_narzedzia
from argus.wiedza.embeddingi import EmbedderHash
from argus.wiedza.indeks import Dokument, Indeks
from argus.wiedza.skaner import skanuj
from argus.wiedza.swiat_indeksu import grupy_swiata


@pytest.fixture(scope="module")
def indeks():
    ind = Indeks(":memory:")
    ind.zindeksuj(skanuj(ustawienia_demo()), EmbedderHash())
    return ind


def test_narzedzia_bez_dopasowan_w_srodku_slowa():
    assert znajdz_narzedzia("PostgreSQL i SQLite, potem GitHub Actions") == {
        "PostgreSQL": 1, "SQLite": 1, "GitHub Actions": 1}


def test_narzedzia_wielkosc_liter_i_aliasy():
    assert znajdz_narzedzia("używam sklearn i Scikit-Learn oraz DBT") == {"scikit-learn": 2, "dbt": 1}


def test_struktura_demo(indeks):
    dokumenty = indeks.dokumenty()
    byty, relacje = byty_struktury(dokumenty, grupy_swiata(indeks))
    ids = {b.id for b in byty}

    assert len(dokumenty) == indeks.liczba_plikow()
    assert "d:Projekty/Rowery miejskie/README.md" in ids
    for d in dokumenty:
        assert sum(1 for r in relacje if r.rodzaj == "zawiera" and r.do == f"d:{d.wzgledna}") == 1
    assert any(r.rodzaj == "uzywa" and r.do == "n:python" for r in relacje)
    assert all(r.od in ids and r.do in ids for r in relacje)
    assert len(ids) == len(byty)


def test_linki_markdown():
    dokumenty = [Dokument("F/a.md", "wiedza", "Zobacz [zobacz](b.md) i [[b]] oraz [x](brak.md).", 1),
                 Dokument("F/b.md", "wiedza", "Treść.", 1)]
    byty, relacje = byty_struktury(dokumenty, [("F/", "F", "wiedza")])

    odwolania = [r for r in relacje if r.rodzaj == "odwoluje_sie"]
    assert [(r.od, r.do) for r in odwolania] == [("d:F/a.md", "d:F/b.md")]
