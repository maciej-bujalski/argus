from pathlib import Path

import pytest

from argus.wiedza.embeddingi import EmbedderHash
from argus.wiedza.indeks import Indeks
from argus.wiedza.skaner import Plik
from argus.wiedza.szukaj import Trafienie, Wyszukiwarka, zapytanie_fts

KORPUS = {
    "rowery.md": ("projekty", "# Rowery\nNaprawa roweru: wymiana dętki i łańcucha w rowerze miejskim."),
    "paczki.md": ("projekty", "# Paczkomaty\nAnaliza paczkomatów: liczba paczek na miejsce w Krakowie."),
    "energia.md": ("wiedza", "# Energia\nProdukcja energii z wiatru i słońca w Polsce, dane godzinowe."),
    "kariera.md": ("kariera", "# CV\nDoświadczenie analityka danych, SQL, Python i Power BI."),
}


@pytest.fixture
def szukacz(tmp_path: Path):
    pliki = []
    for nazwa, (obszar, tekst) in KORPUS.items():
        sciezka = tmp_path / nazwa
        sciezka.write_text(tekst, encoding="utf-8")
        pliki.append(Plik(sciezka=sciezka, wzgledna=nazwa, obszar=obszar,
                          rozmiar=sciezka.stat().st_size, mtime=sciezka.stat().st_mtime))
    emb = EmbedderHash()
    indeks = Indeks(":memory:")
    indeks.zindeksuj(pliki, emb)
    return Wyszukiwarka(indeks, emb)


def test_bm25_znajduje_odmiane(szukacz):
    wyniki = szukacz.szukaj("rowerach", tryb="bm25")
    assert wyniki and wyniki[0].wzgledna == "rowery.md"


def test_wektor_zwraca_k_posortowane(szukacz):
    wyniki = szukacz.szukaj("energia z wiatru", k=3, tryb="wektor")
    assert len(wyniki) == 3
    assert [w.wynik for w in wyniki] == sorted((w.wynik for w in wyniki), reverse=True)
    assert wyniki[0].wzgledna == "energia.md"


def test_hybryda_laczy_obie_listy(szukacz):
    bm = {w.fragment_id for w in szukacz.szukaj("paczkomaty", tryb="bm25")}
    wek = {w.fragment_id for w in szukacz.szukaj("paczkomaty", k=4, tryb="wektor")}
    hyb = szukacz.szukaj("paczkomaty", k=4, tryb="hybryda")
    assert {w.fragment_id for w in hyb} == bm | wek
    assert hyb[0].wzgledna == "paczki.md"
    assert [w.wynik for w in hyb] == sorted((w.wynik for w in hyb), reverse=True)


@pytest.mark.parametrize("pytanie", ['"', 'rower* NEAR/2 -x', "a AND OR NOT (", "'; DROP TABLE x;--", "***", ""])
def test_znaki_specjalne_nie_rzucaja(szukacz, pytanie):
    for tryb in ("bm25", "wektor", "hybryda"):
        szukacz.szukaj(pytanie, tryb=tryb)
    szukacz.trafne(pytanie)


def test_zapytanie_fts():
    assert zapytanie_fts("Jak naprawić rowery w mieście?") == '"napra"* OR "rower"* OR "miesc"*'
    assert zapytanie_fts("co to jest") == ""
    assert zapytanie_fts('"; --') == ""
    assert zapytanie_fts("SQL") == '"sql"'


def test_pusty_indeks():
    emb = EmbedderHash()
    s = Wyszukiwarka(Indeks(":memory:"), emb)
    for tryb in ("bm25", "wektor", "hybryda"):
        assert s.szukaj("cokolwiek", tryb=tryb) == []
    assert s.trafne("cokolwiek") == []


def test_trafne_pomija_pytanie_spoza_swiata(szukacz):
    assert szukacz.trafne("stolica Francji") == []
    assert szukacz.trafne("rowerach")[0].wzgledna == "rowery.md"


def test_trafienie_ma_sciezke_i_obszar(szukacz):
    t = szukacz.szukaj("energii wiatru", k=1)[0]
    assert isinstance(t, Trafienie)
    assert (t.wzgledna, t.obszar) == ("energia.md", "wiedza")
    assert "wiatru" in t.tekst and t.naglowek and t.wynik > 0
