from pathlib import Path

import numpy as np
import pytest

from argus.wiedza.ekstrakcja import BladEkstrakcji
from argus.wiedza.embeddingi import EmbedderHash
from argus.wiedza.indeks import Indeks, StatystykaIndeksacji
from argus.wiedza.skaner import Plik
from argus.wiedza.szukaj import zapytanie_fts


class Licznik(EmbedderHash):
    def __init__(self, wymiar=64):
        super().__init__(wymiar)
        self.wywolania = 0

    def zakoduj(self, teksty, rodzaj):
        self.wywolania += 1
        return super().zakoduj(teksty, rodzaj)


def plik(tmp_path: Path, nazwa: str, tresc: str, obszar="wiedza") -> Plik:
    p = tmp_path / nazwa
    p.write_text(tresc, encoding="utf-8")
    st = p.stat()
    return Plik(p, f"folder/{nazwa}", obszar, st.st_size, st.st_mtime)


def baza(tmp_path):
    return Indeks(tmp_path / "indeks.db")


def test_indeksuje_i_liczy(tmp_path):
    ind = baza(tmp_path)
    pliki = [plik(tmp_path, "a.md", "# Tytuł\n\nPierwszy akapit.\n"),
             plik(tmp_path, "b.txt", "Drugi plik.", "kariera")]
    s = ind.zindeksuj(pliki, EmbedderHash())
    assert isinstance(s, StatystykaIndeksacji)
    assert (s.nowe, s.zmienione, s.usuniete, s.bez_zmian) == (2, 0, 0, 0)
    assert ind.liczba_plikow() == 2
    assert ind.liczba_fragmentow() == s.fragmenty >= 2
    macierz, ids = ind.wektory()
    assert macierz.shape == (ind.liczba_fragmentow(), 256) and macierz.dtype == np.float32
    assert len(ids) == macierz.shape[0]
    f = ind.fragment(ids[0])
    assert set(f) == {"id", "wzgledna", "obszar", "nr", "naglowek", "tekst"}
    assert ind.pliki_wg_obszaru() == {"kariera": ["folder/b.txt"], "wiedza": ["folder/a.md"]}
    assert len(ind.mtime_plikow()) == 2


def test_pusty_indeks_wektory_ksztalt(tmp_path):
    macierz, ids = baza(tmp_path).wektory()
    assert macierz.shape == (0, 256) and ids == []


def test_drugi_przebieg_bez_zmian_nie_koduje(tmp_path):
    ind = baza(tmp_path)
    pliki = [plik(tmp_path, "a.md", "Tekst.")]
    emb = Licznik()
    ind.zindeksuj(pliki, emb)
    przed = emb.wywolania
    s = ind.zindeksuj(pliki, emb)
    assert emb.wywolania == przed
    assert (s.nowe, s.zmienione, s.bez_zmian) == (0, 0, 1)


def test_zmieniony_plik_podmienia_fragmenty(tmp_path):
    ind = baza(tmp_path)
    emb = EmbedderHash()
    ind.zindeksuj([plik(tmp_path, "a.md", "Stara treść o kotach.")], emb)
    s = ind.zindeksuj([plik(tmp_path, "a.md", "Nowa treść o psach.")], emb)
    assert (s.zmienione, s.nowe) == (1, 0)
    assert ind.liczba_fragmentow() == 1
    _, ids = ind.wektory()
    assert "psach" in ind.fragment(ids[0])["tekst"]
    assert ind._fts_liczba("kotach") == 0 and ind._fts_liczba("psach") == 1


def test_usuniety_plik_znika_z_indeksu_i_fts(tmp_path):
    ind = baza(tmp_path)
    emb = EmbedderHash()
    a, b = plik(tmp_path, "a.md", "Alfa unikalne."), plik(tmp_path, "b.md", "Beta inne.")
    ind.zindeksuj([a, b], emb)
    s = ind.zindeksuj([b], emb)
    assert s.usuniete == 1 and ind.liczba_plikow() == 1
    assert ind.liczba_fragmentow() == 1
    assert ind._fts_liczba("unikalne") == 0
    assert len(ind.wektory()[1]) == 1


def test_blad_ekstrakcji_w_statystyce(tmp_path, monkeypatch):
    ind = baza(tmp_path)
    import argus.wiedza.indeks as modul

    def zly(sciezka):
        raise BladEkstrakcji("zepsuty.pdf: uszkodzony")

    monkeypatch.setattr(modul, "wyciagnij_tekst", zly)
    s = ind.zindeksuj([plik(tmp_path, "z.md", "x")], EmbedderHash())
    assert s.bledy == ["zepsuty.pdf: uszkodzony"]
    assert ind.liczba_plikow() == 0


def test_pusty_plik_zapisany_bez_fragmentow(tmp_path):
    ind = baza(tmp_path)
    emb = Licznik()
    pliki = [plik(tmp_path, "p.md", "  \n\n ")]
    s = ind.zindeksuj(pliki, emb)
    assert s.nowe == 1 and s.bledy == [] and ind.liczba_plikow() == 1
    assert ind.liczba_fragmentow() == 0
    assert ind.zindeksuj(pliki, emb).bez_zmian == 1


def test_dane_wrazliwe_nie_trafiaja_do_bazy(tmp_path):
    ind = baza(tmp_path)
    s = ind.zindeksuj([plik(tmp_path, "a.md", "Mój PESEL to 44051401359, dzięki.")], EmbedderHash())
    assert s.maski == {"pesel": 1}
    for (tresc,) in ind._polacz.execute("SELECT tekst FROM fragmenty"):
        assert "44051401359" not in tresc
    assert ind._fts_liczba("44051401359") == 0
    ind.zamknij()
    assert b"44051401359" not in (tmp_path / "indeks.db").read_bytes()


def test_zmiana_embeddera_reindeksuje(tmp_path):
    ind = baza(tmp_path)
    pliki = [plik(tmp_path, "a.md", "Tekst do zakodowania.")]
    ind.zindeksuj(pliki, EmbedderHash(64))
    s = ind.zindeksuj(pliki, EmbedderHash(128))
    assert s.nowe == 1 and s.bez_zmian == 0
    macierz, _ = ind.wektory()
    assert macierz.shape[1] == 128
    # zmiana rozmiaru fragmentu też
    s = ind.zindeksuj(pliki, EmbedderHash(128), rozmiar=500)
    assert s.nowe == 1


def test_pamiec_dozwolona():
    ind = Indeks(":memory:")
    assert ind.liczba_plikow() == 0


def test_szukaj_fts_zwraca_id_i_wynik(tmp_path):
    from argus.wiedza.embeddingi import EmbedderHash
    sciezka = tmp_path / "a.md"
    sciezka.write_text("# Tytul\nrowery miejskie", encoding="utf-8")
    indeks = Indeks(":memory:")
    indeks.zindeksuj([Plik(sciezka=sciezka, wzgledna="a.md", obszar="wiedza",
                           rozmiar=1, mtime=0.0)], EmbedderHash())
    wyniki = indeks.szukaj_fts('"rower"*', 10)
    assert len(wyniki) == 1 and wyniki[0][1] > 0
    assert indeks.szukaj_fts('"brak"', 10) == []


def test_przerwana_reindeksacja_zostawia_spojny_indeks(tmp_path):
    ind = baza(tmp_path)
    pliki = [plik(tmp_path, "a.md", "Tekst pierwszy."), plik(tmp_path, "b.md", "Tekst drugi.")]
    ind.zindeksuj(pliki, EmbedderHash(64))

    class Psuje(EmbedderHash):
        n = 0

        def zakoduj(self, teksty, rodzaj):
            self.n += 1
            if self.n > 1:  # pierwszy plik się zapisze, drugi przerwie przebieg
                raise RuntimeError("przerwano")
            return super().zakoduj(teksty, rodzaj)

    with pytest.raises(RuntimeError):
        ind.zindeksuj(pliki, Psuje(128))
    s = ind.zindeksuj(pliki, EmbedderHash(64))
    macierz, ids = ind.wektory()
    assert macierz.shape == (len(ids), 64) and len(ids) == ind.liczba_fragmentow() >= 2
    assert s.nowe == 2


def test_bez_zmian_odswieza_metadane(tmp_path):
    ind = baza(tmp_path)
    emb = Licznik()
    p = plik(tmp_path, "a.md", "Tekst.")
    ind.zindeksuj([p], emb)
    nowy = Plik(p.sciezka, p.wzgledna, "kariera", p.rozmiar, p.mtime + 100)
    s = ind.zindeksuj([nowy], emb)
    assert s.bez_zmian == 1
    assert ind.pliki_wg_obszaru() == {"kariera": ["folder/a.md"]}
    assert ind.mtime_plikow() == [p.mtime + 100]


def test_polskie_l_w_fts(tmp_path):
    ind = baza(tmp_path)
    ind.zindeksuj([plik(tmp_path, "a.md", "Stalowy łańcuch rowerowy. ŁÓDŹ.")], EmbedderHash())
    (id_, _), = ind.szukaj_fts(zapytanie_fts("lancuch"), 5)
    assert "łańcuch" in ind.fragment(id_)["tekst"]
    assert ind.szukaj_fts(zapytanie_fts("lodz"), 5)


def test_cache_wektorow_niewazny_po_zmianie_i_tylko_do_odczytu(tmp_path):
    ind = baza(tmp_path)
    emb = EmbedderHash()
    ind.zindeksuj([plik(tmp_path, "a.md", "Pierwszy.")], emb)
    przed, ids_przed = ind.wektory()
    assert not przed.flags.writeable
    ind.zindeksuj([plik(tmp_path, "a.md", "Pierwszy."), plik(tmp_path, "b.md", "Drugi.")], emb)
    po, ids_po = ind.wektory()
    assert po.shape[0] == przed.shape[0] + 1 and len(ids_po) == len(ids_przed) + 1


def test_tekst_pliku_skleja_fragmenty_bez_zakladki(tmp_path):
    from argus.wiedza.embeddingi import EmbedderHash
    from argus.wiedza.indeks import Indeks
    from argus.wiedza.skaner import Plik

    akapity = [f"Akapit numer {i}: " + "słowo " * 40 for i in range(12)]
    sciezka = tmp_path / "d.md"
    sciezka.write_text("\n\n".join(akapity), encoding="utf-8")
    ind = Indeks(":memory:")
    ind.zindeksuj([Plik(sciezka, "d.md", "wiedza", 1, 1.0)], EmbedderHash(), rozmiar=400, zakladka=80)

    assert ind.liczba_fragmentow() > 2
    tekst = ind.tekst_pliku("d.md")
    for i in range(12):
        assert tekst.count(f"Akapit numer {i}:") == 1
    assert ind.tekst_pliku("../../etc/passwd") is None
    assert ind.tekst_pliku("nie_ma.md") is None


def test_tekst_pliku_zachowuje_akapity_bez_powtorzen(tmp_path):
    from argus.wiedza.embeddingi import EmbedderHash
    from argus.wiedza.indeks import Indeks
    from argus.wiedza.skaner import Plik

    akapity = [f"Akapit {i}. " + "inne słowa tu {} ".format(i) * 12 for i in range(10)]
    sciezka = tmp_path / "d.md"
    sciezka.write_text("\n\n".join(akapity), encoding="utf-8")
    ind = Indeks(":memory:")
    ind.zindeksuj([Plik(sciezka, "d.md", "wiedza", 1, 1.0)], EmbedderHash(), rozmiar=300, zakladka=40)

    tekst = ind.tekst_pliku("d.md")

    assert ind.liczba_fragmentow() > 2
    assert tekst.split("\n\n") == [a.strip() for a in akapity]


def test_sklej_krotka_zakladka_i_brak_zakladki():
    from argus.wiedza.indeks import _sklej

    assert _sklej("Pierwszy akapit kończy się tak.", "tak. Drugi akapit.") == \
        "Pierwszy akapit kończy się tak.\n\nDrugi akapit."
    assert _sklej("Koniec A.", "Zupełnie nowa sekcja.") == "Koniec A.\n\nZupełnie nowa sekcja."


def test_plik_ktory_przestal_sie_czytac_nie_zostawia_starego_tekstu(tmp_path, monkeypatch):
    import argus.wiedza.indeks as modul

    ind = baza(tmp_path)
    p = plik(tmp_path, "a.md", "Stary sekretny akapit o zielonym rowerze.")
    ind.zindeksuj([p], EmbedderHash())
    assert ind._fts_liczba("rowerze") == 1
    p.sciezka.write_text("Nowa treść, której nie da się wyciągnąć.", encoding="utf-8")

    def zly(sciezka):
        raise BladEkstrakcji("a.md: uszkodzony")

    monkeypatch.setattr(modul, "wyciagnij_tekst", zly)
    s = ind.zindeksuj([p], EmbedderHash())

    assert s.bledy == ["a.md: uszkodzony"]
    assert ind._fts_liczba("rowerze") == 0
    assert ind.liczba_fragmentow() == 0
    assert ind.tekst_pliku("folder/a.md") is None
    assert ind.wektory()[0].shape[0] == 0


def test_plik_ktorego_nie_da_sie_otworzyc_tez_znika_z_indeksu(tmp_path):
    ind = baza(tmp_path)
    p = plik(tmp_path, "a.md", "Tekst do zapomnienia.")
    ind.zindeksuj([p], EmbedderHash())
    p.sciezka.unlink()

    s = ind.zindeksuj([p], EmbedderHash())  # plik jest jeszcze na liście skanera, ale znikł z dysku

    assert len(s.bledy) == 1
    assert ind.liczba_plikow() == 0 and ind.liczba_fragmentow() == 0


def test_zmiana_wersji_filtra_reindeksuje(tmp_path, monkeypatch):
    import argus.wiedza.indeks as modul

    ind = baza(tmp_path)
    pliki = [plik(tmp_path, "a.md", "Tekst do zakodowania.")]
    ind.zindeksuj(pliki, EmbedderHash(64))
    assert ind.zindeksuj(pliki, EmbedderHash(64)).bez_zmian == 1

    monkeypatch.setattr(modul, "WERSJA_FILTRA", modul.WERSJA_FILTRA + 1)
    s = ind.zindeksuj(pliki, EmbedderHash(64))

    assert s.nowe == 1 and s.bez_zmian == 0
