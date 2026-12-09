from pathlib import Path

import pytest

from argus.wiedza.ustawienia import WYKLUCZENIA_DOMYSLNE, wczytaj_ustawienia


def test_brak_pliku_ustawien_daje_pusty_swiat(tmp_path):
    u = wczytaj_ustawienia(tmp_path / "nie_ma.toml")
    assert u.foldery == ()
    assert u.wykluczenia == ()


def test_wczytuje_foldery_i_rozwija_tylde(tmp_path):
    plik = tmp_path / "ustawienia.toml"
    plik.write_text(
        'model = "inny/model"\n'
        'wykluczenia = ["**/praca/**"]\n'
        '[[folder]]\nsciezka = "~/Dokumenty/Notatki"\nobszar = "wiedza"\n'
        '[[folder]]\nsciezka = "/tmp/kod"\nobszar = "projekty"\n',
        encoding="utf-8",
    )
    u = wczytaj_ustawienia(plik)
    assert u.model == "inny/model"
    assert u.wykluczenia == ("**/praca/**",)
    assert u.foldery[0].sciezka == Path.home() / "Dokumenty" / "Notatki"
    assert u.foldery[0].obszar == "wiedza"
    assert u.foldery[1].obszar == "projekty"


def test_nieznany_obszar_to_blad(tmp_path):
    plik = tmp_path / "ustawienia.toml"
    plik.write_text('[[folder]]\nsciezka = "/tmp/x"\nobszar = "internet"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="internet"):
        wczytaj_ustawienia(plik)


def test_wykluczenia_domyslne_zawieraja_sekrety():
    for wzorzec in (".env", "*.key", "*.pem", "id_rsa*", "node_modules", ".git"):
        assert wzorzec in WYKLUCZENIA_DOMYSLNE


def test_brak_sciezki_w_folderze_to_blad(tmp_path):
    plik = tmp_path / "u.toml"
    plik.write_text('[[folder]]\nobszar = "wiedza"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="sciezka"):
        wczytaj_ustawienia(plik)


def test_wykluczenia_musza_byc_lista_napisow(tmp_path):
    plik = tmp_path / "u.toml"
    plik.write_text('wykluczenia = "praca"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="wykluczenia"):
        wczytaj_ustawienia(plik)
    plik.write_text("wykluczenia = [1, 2]\n", encoding="utf-8")
    with pytest.raises(ValueError, match="wykluczenia"):
        wczytaj_ustawienia(plik)


def test_wlasciciel_z_ustawien(tmp_path):
    plik = tmp_path / "u.toml"
    plik.write_text('wlasciciel = "Jan Kowalski"\n', encoding="utf-8")

    assert wczytaj_ustawienia(plik).wlasciciel == "Jan Kowalski"
    assert wczytaj_ustawienia(tmp_path / "brak.toml").wlasciciel == "Właściciel"


def test_dwa_foldery_o_tej_samej_nazwie_sa_odrzucone(tmp_path):
    plik = tmp_path / "ustawienia.toml"
    plik.write_text(
        '[[folder]]\nsciezka = "~/a/docs"\nobszar = "wiedza"\n'
        '[[folder]]\nsciezka = "~/b/docs"\nobszar = "projekty"\n',
        encoding="utf-8",
    )
    with pytest.raises(ValueError) as e:
        wczytaj_ustawienia(plik)
    komunikat = str(e.value)
    assert str(Path.home() / "a" / "docs") in komunikat
    assert str(Path.home() / "b" / "docs") in komunikat
    assert "docs" in komunikat


def test_ta_sama_nazwa_folderu_bez_wzgledu_na_wielkosc_liter(tmp_path):
    plik = tmp_path / "ustawienia.toml"
    plik.write_text(
        '[[folder]]\nsciezka = "/x/Docs"\nobszar = "wiedza"\n'
        '[[folder]]\nsciezka = "/y/docs"\nobszar = "wiedza"\n',
        encoding="utf-8",
    )
    with pytest.raises(ValueError):
        wczytaj_ustawienia(plik)
