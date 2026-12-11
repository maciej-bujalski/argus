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


def _chmura(tmp_path, tresc: str):
    plik = tmp_path / "ustawienia.toml"
    plik.write_text(tresc, encoding="utf-8")
    return wczytaj_ustawienia(plik)


def test_chmura_wczytana(tmp_path):
    u = _chmura(tmp_path, '[chmura]\nadres = "argus.twoj-tailnet.ts.net"\nserwer = "argus-oci"\ndozwoleni = ["ty@example.com"]\n')
    assert u.chmura is not None
    assert u.chmura.adres == "argus.twoj-tailnet.ts.net"
    assert u.chmura.serwer == "argus-oci"
    assert u.chmura.dozwoleni == ("ty@example.com",)


def test_serwer_domyslnie_z_adresu(tmp_path):
    u = _chmura(tmp_path, '[chmura]\nadres = "argus.twoj-tailnet.ts.net"\ndozwoleni = ["ty@example.com"]\n')
    assert u.chmura.serwer == "argus"


def test_bez_sekcji_chmura_none(tmp_path):
    assert _chmura(tmp_path, 'model = "x"\n').chmura is None


def test_dozwoleni_musi_byc_lista_tekstow(tmp_path):
    with pytest.raises(ValueError, match="dozwoleni"):
        _chmura(tmp_path, '[chmura]\nadres = "argus.x.ts.net"\ndozwoleni = "ty@example.com"\n')


def test_adres_bez_schematu(tmp_path):
    with pytest.raises(ValueError, match="sama nazwa"):
        _chmura(tmp_path, '[chmura]\nadres = "https://argus.x.ts.net"\ndozwoleni = ["ty@example.com"]\n')


def test_loginy_male_litery(tmp_path):
    u = _chmura(tmp_path, '[chmura]\nadres = "argus.x.ts.net"\ndozwoleni = [" Ty@Example.com "]\n')
    assert u.chmura.dozwoleni == ("ty@example.com",)
