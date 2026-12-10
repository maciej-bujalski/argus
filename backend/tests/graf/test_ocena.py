import pytest

from argus.demo import KORPUS_DEMO, ustawienia_demo
from argus.graf.ocena import (WARIANTY, ZBIOR, audyt_etykiet, klucz_bytu, metryki, ocen, pokrycie,
                              wczytaj_zbior, zloz_raport)
from argus.wiedza.embeddingi import EmbedderHash
from argus.wiedza.indeks import Indeks
from argus.wiedza.skaner import skanuj


@pytest.fixture(scope="module")
def dokumenty():
    ind = Indeks(":memory:")
    ind.zindeksuj(skanuj(ustawienia_demo()), EmbedderHash())
    return ind.dokumenty()


def test_metryki():
    m = metryki({"a", "b", "c", "d"}, {"a", "b", "e"})
    assert m.precyzja == pytest.approx(2 / 4)
    assert m.pelnosc == pytest.approx(2 / 3)
    assert m.f1 == pytest.approx(2 * 0.5 * (2 / 3) / (0.5 + 2 / 3))

    assert metryki(set(), {"a"}) == metryki(set(), set()) == metryki({"a"}, set()) == metryki({"a"}, {"b"})
    assert metryki(set(), {"a"}).f1 == 0.0


def test_klucz_bytu_ignoruje_wielkosc_ogonki_i_odmiane():
    assert klucz_bytu("Prognoza popytu") == klucz_bytu("prognozie popytu")
    assert klucz_bytu("k-średnich") == klucz_bytu("K-srednich")
    assert klucz_bytu("DBT") == klucz_bytu("dbt")


def test_raport_ma_wszystkie_warianty(dokumenty):
    wyniki = ocen(dokumenty, wczytaj_zbior())
    assert [w.wariant for w in wyniki] == list(WARIANTY) == ["slownik", "slownik+frazy", "slownik+frazy+skroty"]
    raport = zloz_raport(wyniki, audyt_etykiet(dokumenty, wczytaj_zbior()))
    for wariant in WARIANTY:
        assert f"| {wariant} |" in raport
    assert "przed uruchomieniem ekstrakcji" in raport
    assert all(len(w.dokumenty) == len(wczytaj_zbior()) for w in wyniki)


def test_zbior_wskazuje_istniejace_pliki():
    zbior = wczytaj_zbior()
    assert len(zbior) == 10
    assert all((KORPUS_DEMO / plik).is_file() for plik in zbior)
    assert all(zbior.values())
    obszary = [plik.split("/")[0] for plik in zbior]
    assert obszary.count("Projekty") >= 3 and obszary.count("Notatki") >= 3 and obszary.count("Kariera") >= 2
    assert ZBIOR.name == "graf_oczekiwane.jsonl"


def test_klucz_bytu_nie_laczy_odmiany_przed_piata_litera():
    # udokumentowane ograniczenie: rdzeń to 5 liter, więc zmiana w "grupa" -> "grupę" rozdziela klucze
    assert klucz_bytu("grupa kontrolna") != klucz_bytu("grupę kontrolną")
    assert klucz_bytu("prognoza") == klucz_bytu("prognozie")


def test_pokrycie_etykiety_w_tekscie():
    tekst = "Użyłam grupę kontrolną i modelu Prophet."
    assert pokrycie(tekst, "Prophet") == "tekst"
    assert pokrycie(tekst, "grupa kontrolna") == "odmiana"
    assert pokrycie(tekst, "Python") == "brak"


def test_kazda_etykieta_ma_pokrycie_w_tekscie(dokumenty):
    brak = [(p, n) for p, n, c in audyt_etykiet(dokumenty, wczytaj_zbior()) if c == "brak"]
    assert brak == []
