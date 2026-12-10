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
    assert swiat.liczba_polaczen == 0  # liczbę relacji grafu podaje wywołujący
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


def _plik_tekst(tmp_path, nazwa, tekst):
    from argus.wiedza.skaner import Plik

    sciezka = tmp_path / nazwa
    sciezka.write_text(tekst, encoding="utf-8")
    return Plik(sciezka, f"Notatki/{nazwa}", "wiedza", 1, 1.0)


def test_liczba_polaczen_pochodzi_z_parametru(indeks, tmp_path):
    assert swiat_z_indeksu(indeks, "Ada Nowak", liczba_polaczen=123).liczba_polaczen == 123
    assert swiat_z_indeksu(indeks, "Ada Nowak").liczba_polaczen == 0
    ind = Indeks(":memory:")
    ind.zindeksuj([_plik_tekst(tmp_path, "a.md", "Jedno zdanie.")], EmbedderHash())
    assert swiat_z_indeksu(ind, "X").liczba_polaczen == 0


def test_slowa_wezla_bez_krotkich_rdzeni_i_slow_pomocniczych():
    from argus.wiedza.swiat_indeksu import _rdzenie

    assert _rdzenie("Plan na rok") == ("plan", "rok")
    assert _rdzenie("Notatki dla Ady nad morzem") == ("notat", "ady", "morze")
    assert _rdzenie("CV") == ()
    assert "na" not in _rdzenie("plan-na-rok")


def test_luzne_pliki_folderu_to_jeden_wezel(indeks):
    # Pliki leżące bezpośrednio w folderze (bez podfolderu) tworzą jeden węzeł folderu,
    # a nie po węźle na plik: inaczej płaski folder notatek zajmuje całą scenę.
    swiat = swiat_z_indeksu(indeks, "Ada Nowak")
    kariera = next(w for w in swiat.wezly if w.obszar == "kariera")
    notatki = next(w for w in swiat.wezly if w.obszar == "wiedza")

    assert (kariera.nazwa, kariera.prefiks) == ("Kariera", "Kariera/")
    assert kariera.opis.startswith("8 dokumentów")
    assert (notatki.nazwa, notatki.prefiks) == ("Notatki", "Notatki/")
    assert sum(w.obszar == "kariera" for w in swiat.wezly) == 1
