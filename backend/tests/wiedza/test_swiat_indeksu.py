import pytest

from argus.demo import ustawienia_demo
from argus.wiedza.embeddingi import EmbedderHash
from argus.wiedza.indeks import Indeks
from argus.wiedza.skaner import skanuj
from argus.wiedza.swiat_indeksu import odmiana_dokumentow, swiat_z_indeksu


@pytest.fixture(scope="module")
def indeks():
    ind = Indeks(":memory:")
    ind.zindeksuj(skanuj(ustawienia_demo()), EmbedderHash())
    return ind


def test_swiat_z_indeksu_obszary_i_liczby(indeks):
    swiat = swiat_z_indeksu(indeks, "Ada Nowak")

    assert swiat.wlasciciel == "Ada Nowak"
    assert {w.obszar for w in swiat.wezly} == {"projekty", "wiedza", "kariera", "internet"}
    assert len(swiat.wezly) <= 7
    assert swiat.wezly[-1].id == "internet"
    assert swiat.liczba_wezlow == indeks.liczba_fragmentow()
    assert swiat.liczba_polaczen >= 0
    assert len(swiat.aktywnosc_24h) == 24
    assert sum(swiat.aktywnosc_24h) == indeks.liczba_plikow()
    ids = [w.id for w in swiat.wezly]
    assert len(ids) == len(set(ids))
    assert all(i.isascii() and i.replace("-", "").isalnum() for i in ids)


def test_wezly_projektow_to_podfoldery(indeks):
    swiat = swiat_z_indeksu(indeks, "Ada Nowak")
    rowery = next(w for w in swiat.wezly if w.nazwa == "Rowery miejskie")

    assert rowery.obszar == "projekty"
    assert rowery.prefiks == "Projekty/Rowery miejskie/"
    assert "rower" in rowery.slowa and "miejs" in rowery.slowa
    assert " dokument" in rowery.opis and " fragment" in rowery.opis
    assert "prefiks" not in swiat.do_json()["wezly"][0]


def test_swiat_z_pustego_indeksu():
    swiat = swiat_z_indeksu(Indeks(":memory:"), "Ktoś")

    assert [w.id for w in swiat.wezly] == ["internet"]
    assert (swiat.liczba_wezlow, swiat.liczba_polaczen) == (0, 0)
    assert swiat.aktywnosc_24h == (0,) * 24


def test_odmiana_dokumentow():
    assert [odmiana_dokumentow(n) for n in (1, 2, 5, 12, 22)] == [
        "1 dokument", "2 dokumenty", "5 dokumentów", "12 dokumentów", "22 dokumenty"]


def test_polaczenia_to_pary_podobnych_fragmentow(tmp_path):
    from argus.wiedza.skaner import Plik

    pliki = []
    for nazwa, tekst in [("a.md", "Model LightGBM na danych o rowerach miejskich."),
                         ("b.md", "Model LightGBM na danych o rowerach miejskich."),
                         ("c.md", "Przepis na herbatę z cytryną i miodem do kubka.")]:
        sciezka = tmp_path / nazwa
        sciezka.write_text(tekst, encoding="utf-8")
        pliki.append(Plik(sciezka, f"Notatki/{nazwa}", "wiedza", 1, 1.0))
    ind = Indeks(":memory:")
    ind.zindeksuj(pliki, EmbedderHash())

    # jedna para (a, b) liczona raz, mimo że każdy jest sąsiadem drugiego
    assert swiat_z_indeksu(ind, "X").liczba_polaczen == 1
