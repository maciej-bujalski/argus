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


def test_pomija_symlinki_do_plikow_i_katalogow_wewnatrz(tmp_path):
    f = tmp_path / "k"
    _zapisz(f / "ok.md")
    _zapisz(f / ".env", "SEKRET")
    os.symlink(f / ".env", f / "notatka.md")
    _zapisz(f / "prawdziwy" / "a.md")
    os.symlink(f / "prawdziwy", f / "alias")
    assert _wzgledne(_ust(f)) == ["k/ok.md", "k/prawdziwy/a.md"]


def test_wykluczenia_ignoruja_wielkosc_liter_i_polskie_znaki(tmp_path):
    f = tmp_path / "k"
    _zapisz(f / "ok.md")
    for nazwa in (".ENV", "ID_RSA", "Secret.md", "hasło.txt", "Hasła.md", "PESEL.txt", "baza.KDBX", "Klucz.PEM"):
        _zapisz(f / nazwa)
    assert _wzgledne(_ust(f)) == ["k/ok.md"]


def test_wykluczenia_uzytkownika_ignoruja_wielkosc_liter(tmp_path):
    f = tmp_path / "k"
    _zapisz(f / "ok.md")
    _zapisz(f / "Praca" / "a.md")
    assert _wzgledne(_ust(f, ("**/praca/**",))) == ["k/ok.md"]


def test_wzorzec_z_koncowym_ukosnikiem_to_katalog(tmp_path):
    f = tmp_path / "k"
    _zapisz(f / "ok.md")
    _zapisz(f / "x" / "praca" / "a.md")
    assert _wzgledne(_ust(f, ("praca/",))) == ["k/ok.md"]


def test_wzorzec_z_ukosnikiem_moze_zawierac_nazwe_folderu(tmp_path):
    f = tmp_path / "Notatki"
    _zapisz(f / "ok.md")
    _zapisz(f / "praca" / "a.md")
    assert _wzgledne(_ust(f, ("Notatki/praca/**",))) == ["Notatki/ok.md"]


def test_plik_znikajacy_podczas_skanu_jest_pomijany(tmp_path, monkeypatch):
    f = tmp_path / "k"
    _zapisz(f / "ok.md")
    _zapisz(f / "zly.md")
    oryginal = os.lstat

    def lstat(p, *a, **kw):
        if str(p).endswith("zly.md"):
            raise PermissionError("brak dostepu")
        return oryginal(p, *a, **kw)

    monkeypatch.setattr("argus.wiedza.skaner.os.lstat", lstat)
    assert _wzgledne(_ust(f)) == ["k/ok.md"]


def test_pomija_wykluczenia_domyslne_sekretow(tmp_path):
    f = tmp_path / "k"
    _zapisz(f / "ok.md")
    _zapisz(f / "credentials.json")
    _zapisz(f / "credentials-prod.yaml")
    _zapisz(f / "cert.pfx.md")  # tylko rozszerzenie .pfx jest wykluczone, ten plik zostaje
    _zapisz(f / "cert.pfx")
    _zapisz(f / "cert.p12")
    _zapisz(f / "cert.pem")
    _zapisz(f / ".ssh" / "config")
    _zapisz(f / "dom" / ".ssh" / "notatka.md")
    _zapisz(f / ".aws" / "config.toml")
    _zapisz(f / ".netrc")
    _zapisz(f / "projekt-service-account-1a2b.json")
    _zapisz(f / "github_token.txt")
    assert _wzgledne(_ust(f)) == ["k/cert.pfx.md", "k/ok.md"]


def test_wzorzec_z_poczatkowym_ukosnikiem_dotyczy_korzenia(tmp_path):
    f = tmp_path / "k"
    _zapisz(f / "ok.md")
    _zapisz(f / "prywatne" / "a.md")
    _zapisz(f / "inne" / "prywatne" / "b.md")
    _zapisz(f / "root.txt")
    _zapisz(f / "inne" / "root.txt")
    wynik = _wzgledne(_ust(f, ("/prywatne", "/*.txt")))
    assert wynik == ["k/inne/prywatne/b.md", "k/inne/root.txt", "k/ok.md"]


def test_wzorzec_z_poczatkowym_ukosnikiem_i_katalogiem(tmp_path):
    f = tmp_path / "k"
    _zapisz(f / "ok.md")
    _zapisz(f / "praca" / "a.md")
    _zapisz(f / "x" / "praca" / "b.md")
    assert _wzgledne(_ust(f, ("/praca/",))) == ["k/ok.md", "k/x/praca/b.md"]


def test_liczy_pominiete_duze_pliki(tmp_path, monkeypatch):
    import argus.wiedza.skaner as skaner
    from argus.wiedza.skaner import Pominiete

    monkeypatch.setattr(skaner, "MAKS_ROZMIAR", 10)
    f = tmp_path / "k"
    _zapisz(f / "ok.md", "ok")
    _zapisz(f / "duzy.md", "x" * 50)
    _zapisz(f / "duzy.mp4", "x" * 50)  # nieznane rozszerzenie: nie liczymy
    pominiete = Pominiete()

    assert [p.wzgledna for p in skanuj(_ust(f), pominiete)] == ["k/ok.md"]
    assert pominiete == Pominiete(duze=1, bez_dostepu=0)


def test_liczy_pominiete_bez_uprawnien(tmp_path):
    from argus.wiedza.skaner import Pominiete

    f = tmp_path / "k"
    _zapisz(f / "ok.md")
    _zapisz(f / "zamkniety" / "a.md")
    _zapisz(f / "zamkniety" / "b.md")
    zamkniety = f / "zamkniety"
    pominiete = Pominiete()
    zamkniety.chmod(0o000)
    try:
        wynik = [p.wzgledna for p in skanuj(_ust(f), pominiete)]
    finally:
        zamkniety.chmod(0o755)

    if os.geteuid() == 0:  # root czyta wszystko
        return
    assert wynik == ["k/ok.md"]
    assert pominiete.bez_dostepu == 1


def test_wykluczenia_tokenow_precyzyjne(tmp_path):
    from argus.wiedza.skaner import _wykluczony
    from argus.wiedza.ustawienia import WYKLUCZENIA_DOMYSLNE

    for nazwa in ("token.json", "access_token.txt", "hf-token.txt", "gh.token", "tokens.json",
                  "x/my_tokens.yaml", ".git-credentials", ".npmrc", ".pypirc"):
        assert _wykluczony(nazwa, WYKLUCZENIA_DOMYSLNE), nazwa
    for nazwa in ("tokenizacja.md", "my_tokenizer.py", "notatki/tokeny-w-nlp.md"):
        assert not _wykluczony(nazwa, WYKLUCZENIA_DOMYSLNE), nazwa


def test_skaner_zostawia_pliki_o_tokenizacji(tmp_path):
    f = tmp_path / "k"
    _zapisz(f / "tokenizacja.md")
    _zapisz(f / "my_tokenizer.py")
    _zapisz(f / "token.json")
    assert _wzgledne(_ust(f)) == ["k/my_tokenizer.py", "k/tokenizacja.md"]
