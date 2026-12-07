import os

from argus.wiedza.skaner import skanuj
from argus.wiedza.ustawienia import FolderSwiata, Ustawienia


def _ust(folder, wykluczenia=()):
    return Ustawienia(foldery=(FolderSwiata(folder, "wiedza"),), wykluczenia=wykluczenia)


def _zapisz(sciezka, tresc="x"):
    sciezka.parent.mkdir(parents=True, exist_ok=True)
    sciezka.write_text(tresc, encoding="utf-8")


def _wzgledne(ust):
    return [p.wzgledna for p in skanuj(ust)]


def test_skanuje_tylko_znane_rozszerzenia(tmp_path):
    f = tmp_path / "Notatki"
    _zapisz(f / "a.md")
    _zapisz(f / "b.exe")
    _zapisz(f / "c.png")
    assert _wzgledne(_ust(f)) == ["Notatki/a.md"]


def test_zwraca_metadane(tmp_path):
    f = tmp_path / "Notatki"
    _zapisz(f / "2026" / "plan.md", "abc")
    (p,) = list(skanuj(_ust(f)))
    assert p.wzgledna == "Notatki/2026/plan.md"
    assert p.obszar == "wiedza"
    assert p.rozmiar == 3
    assert p.mtime > 0
    assert p.sciezka == f / "2026" / "plan.md"


def test_pomija_wykluczenia_domyslne(tmp_path):
    f = tmp_path / "k"
    _zapisz(f / "ok.md")
    _zapisz(f / ".env")
    _zapisz(f / ".env.local")
    _zapisz(f / "id_rsa")
    _zapisz(f / "klucz.pem")
    _zapisz(f / "moje_haslo.txt")
    _zapisz(f / "node_modules" / "x.js")
    _zapisz(f / ".git" / "config")
    _zapisz(f / "sub" / "__pycache__" / "m.py")
    assert _wzgledne(_ust(f)) == ["k/ok.md"]


def test_pomija_wykluczenia_uzytkownika(tmp_path):
    f = tmp_path / "k"
    _zapisz(f / "ok.md")
    _zapisz(f / "praca" / "tajne.md")
    _zapisz(f / "a" / "praca" / "b" / "tajne2.md")
    assert _wzgledne(_ust(f, ("**/praca/**",))) == ["k/ok.md"]


def test_wzorzec_bez_ukosnika_dziala_na_nazwie_pliku(tmp_path):
    f = tmp_path / "k"
    _zapisz(f / "ok.md")
    _zapisz(f / "szkic.md")
    assert _wzgledne(_ust(f, ("szkic*",))) == ["k/ok.md"]


def test_pomija_duze_pliki(tmp_path):
    f = tmp_path / "k"
    _zapisz(f / "maly.md")
    (f / "duzy.md").write_bytes(b"a" * (5 * 1024 * 1024 + 1))
    assert _wzgledne(_ust(f)) == ["k/maly.md"]


def test_pomija_symlink_poza_folder(tmp_path):
    f = tmp_path / "k"
    _zapisz(f / "ok.md")
    _zapisz(tmp_path / "poza.md")
    os.symlink(tmp_path / "poza.md", f / "link.md")
    os.symlink(tmp_path, f / "katalog_link")
    assert _wzgledne(_ust(f)) == ["k/ok.md"]


def test_kolejnosc_deterministyczna(tmp_path):
    f = tmp_path / "k"
    for nazwa in ("c.md", "a.md", "b/z.md", "b/a.md"):
        _zapisz(f / nazwa)
    assert _wzgledne(_ust(f)) == ["k/a.md", "k/b/a.md", "k/b/z.md", "k/c.md"]


def test_brak_folderu_nie_psuje_skanu(tmp_path):
    assert _wzgledne(_ust(tmp_path / "nie_ma")) == []
