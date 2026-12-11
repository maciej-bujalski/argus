"""argus-synchronizuj: dokumenty z Maca na serwer w chmurze (tylko to, co i tak trafiłoby do indeksu)."""

from pathlib import Path

import pytest

from argus import synchronizacja as sync
from argus.wiedza.ustawienia import FolderSwiata, Ustawienia, UstawieniaChmury, wczytaj_ustawienia

CHMURA = UstawieniaChmury(adres="argus.twoj-tailnet.ts.net", serwer="argus", dozwoleni=("ty@example.com",))


def _folder(tmp_path: Path, nazwa: str = "Aplikacja moje") -> Path:
    korzen = tmp_path / nazwa
    (korzen / "projekt" / "dane").mkdir(parents=True)
    (korzen / "notatka.md").write_text("# Notatka", encoding="utf-8")
    (korzen / "projekt" / "README.md").write_text("opis", encoding="utf-8")
    (korzen / "projekt" / "dane" / "wynik.sql").write_text("select 1", encoding="utf-8")
    (korzen / ".env").write_text("SEKRET=1", encoding="utf-8")
    (korzen / "moje_hasła.txt").write_text("x", encoding="utf-8")
    (korzen / "projekt" / "prywatne.md").write_text("x", encoding="utf-8")
    (korzen / "zdjecie.jpg").write_bytes(b"\xff\xd8")
    return korzen


def _ustawienia(tmp_path: Path, **kw) -> Ustawienia:
    korzen = _folder(tmp_path)
    return Ustawienia(foldery=(FolderSwiata(korzen, "projekty"),), wykluczenia=("prywatne.md",), chmura=CHMURA, **kw)


def test_filtr_tylko_pliki_z_indeksu(tmp_path):
    (wysylka,) = sync.plan_synchronizacji(_ustawienia(tmp_path))
    linie = wysylka.filtr.splitlines()
    assert "+ /notatka.md" in linie
    assert "+ /projekt/" in linie and "+ /projekt/dane/" in linie
    assert "+ /projekt/dane/wynik.sql" in linie
    assert linie[-1] == "- *"  # reszta nie wychodzi z Maca
    tekst = wysylka.filtr
    for nie in (".env", "hasła", "prywatne.md", "zdjecie.jpg"):
        assert nie not in tekst


def test_cel_w_dokumentach_serwera(tmp_path):
    (wysylka,) = sync.plan_synchronizacji(_ustawienia(tmp_path))
    assert wysylka.nazwa == "Aplikacja moje"
    assert wysylka.zrodlo == (tmp_path / "Aplikacja moje").resolve()


def test_rsync_lustro_z_odstepem(tmp_path):
    (wysylka,) = sync.plan_synchronizacji(_ustawienia(tmp_path))
    polecenie = sync.polecenie_rsync(wysylka, "ubuntu@argus", Path("/tmp/filtr.txt"))
    # zawsze systemowy rsync (openrsync): Homebrew rsync >= 3.2.4 sam cytuje ścieżki i cudzysłów by się zdublował
    assert polecenie[0] == "/usr/bin/rsync"
    assert "-a" in polecenie and "--delete" in polecenie and "--delete-excluded" in polecenie
    assert "--include-from=/tmp/filtr.txt" in polecenie
    zrodlo, cel = polecenie[-2:]
    assert zrodlo.endswith("Aplikacja moje/")  # ukośnik: zawartość folderu, nie sam folder
    # openrsync przekazuje ścieżkę przez zdalną powłokę, więc odstęp jest w cudzysłowie
    assert cel == "ubuntu@argus:'.argus/dokumenty/Aplikacja moje/'"


def test_cel_ssh_z_uzytkownikiem():
    assert sync.cel_ssh(CHMURA) == "ubuntu@argus"
    inny = UstawieniaChmury(adres="a.x.ts.net", serwer="maciej@serwer", dozwoleni=())
    assert sync.cel_ssh(inny) == "maciej@serwer"


def test_nazwa_z_gwiazdka_pominieta(tmp_path, capsys):
    u = _ustawienia(tmp_path)
    (u.foldery[0].sciezka / "dziwny*plik.md").write_text("x", encoding="utf-8")
    (wysylka,) = sync.plan_synchronizacji(u)
    assert "dziwny" not in wysylka.filtr
    assert wysylka.pominiete == ["dziwny*plik.md"]


def test_ustawienia_serwera_wczytywalne(tmp_path):
    u = _ustawienia(tmp_path, model="intfloat/multilingual-e5-small", wlasciciel="Maciej \"M\" B")
    tekst = sync.ustawienia_serwera(u)
    plik = tmp_path / "serwer.toml"
    plik.write_text(tekst, encoding="utf-8")
    na_serwerze = wczytaj_ustawienia(plik)
    assert na_serwerze.foldery[0].sciezka == Path("/dane/dokumenty/Aplikacja moje")
    assert na_serwerze.foldery[0].obszar == "projekty"
    assert na_serwerze.wykluczenia == ("prywatne.md",)
    assert na_serwerze.model == "intfloat/multilingual-e5-small"
    assert na_serwerze.wlasciciel == "Maciej \"M\" B"
    assert na_serwerze.chmura == CHMURA


def test_bez_sekcji_chmura_blad(tmp_path):
    u = Ustawienia(foldery=(), wykluczenia=())
    with pytest.raises(ValueError, match=r"\[chmura\]"):
        sync.plan_synchronizacji(u)


def test_na_sucho_nic_nie_uruchamia(tmp_path, monkeypatch, capsys):
    u = _ustawienia(tmp_path)
    katalog = tmp_path / "argus"
    katalog.mkdir()
    monkeypatch.setattr(sync, "wczytaj_ustawienia", lambda plik: u)
    wywolania = []
    monkeypatch.setattr(sync.subprocess, "run", lambda *a, **k: wywolania.append(a))
    sync.main(["--katalog", str(katalog), "--na-sucho"])
    assert wywolania == []
    assert "rsync" in capsys.readouterr().out


def test_kolejnosc_krokow(tmp_path, monkeypatch):
    u = _ustawienia(tmp_path)
    katalog = tmp_path / "argus"
    katalog.mkdir()
    monkeypatch.setattr(sync, "wczytaj_ustawienia", lambda plik: u)
    wywolania = []

    class Wynik:
        returncode = 0

    def run(polecenie, **kw):
        wywolania.append((polecenie, kw.get("input")))
        return Wynik()

    monkeypatch.setattr(sync.subprocess, "run", run)
    sync.main(["--katalog", str(katalog)])
    pierwsze = [p[0] if p[0] != "ssh" else "ssh:" + p[-1].split()[0] for p, _ in wywolania]
    # kopia przed restartem (serwer nie indeksuje w trakcie kopiowania), ustawienia na końcu przed restartem
    assert pierwsze == ["ssh:mkdir", "/usr/bin/rsync", "/usr/bin/rsync", "ssh:cat", "ssh:docker"]
    kopia = wywolania[2][0]
    assert "--exclude=dokumenty" in kopia and "--exclude=hf" in kopia
    assert "--delete" not in kopia  # kopia nigdy nie kasuje: pusty nowy serwer nie zniszczy starej kopii
    assert kopia[-1].startswith(str(katalog / "kopia-chmury") + "/20")  # osobny katalog na dzień
    ustawienia, toml = wywolania[3]
    assert b"/dane/dokumenty/Aplikacja moje" in toml
    # zapis atomowy: przerwane połączenie nie zostawi uciętego pliku
    assert ".tmp && mv" in ustawienia[-1]


def test_blad_rsync_przerywa(tmp_path, monkeypatch):
    u = _ustawienia(tmp_path)
    katalog = tmp_path / "argus"
    katalog.mkdir()
    monkeypatch.setattr(sync, "wczytaj_ustawienia", lambda plik: u)

    class Wynik:
        returncode = 0

    class Blad:
        returncode = 23

    wywolania = []

    def run(polecenie, **kw):
        wywolania.append(polecenie[0])
        return Blad() if polecenie[0] == "/usr/bin/rsync" else Wynik()

    monkeypatch.setattr(sync.subprocess, "run", run)
    with pytest.raises(SystemExit) as wyjscie:
        sync.main(["--katalog", str(katalog)])
    assert wyjscie.value.code == 1
    assert wywolania == ["ssh", "/usr/bin/rsync"]  # bez restartu serwera na niepełnych danych


def test_pusta_lista_dozwolonych_blad(tmp_path):
    """Serwer z pustą listą nie wystartuje, więc nie wysyłamy takich ustawień."""
    u = _ustawienia(tmp_path)
    bez = Ustawienia(foldery=u.foldery, wykluczenia=(), chmura=UstawieniaChmury("argus.x.ts.net", "argus", ()))
    with pytest.raises(ValueError, match="dozwoleni"):
        sync.plan_synchronizacji(bez)


def test_mkdir_usuwa_foldery_spoza_ustawien(tmp_path):
    """Folder usunięty z ustawień na Macu znika też z serwera (prywatność)."""
    (wysylka,) = sync.plan_synchronizacji(_ustawienia(tmp_path))
    polecenie = sync.polecenie_porzadkow([wysylka])
    assert polecenie.startswith("mkdir -p '.argus/dokumenty/Aplikacja moje' && cd .argus/dokumenty && ")
    assert "case \"$d\" in 'Aplikacja moje') ;; *) rm -rf -- \"$d\" ;; esac" in polecenie


def test_kopie_starsze_niz_tydzien_usuwane(tmp_path):
    kopie = tmp_path / "kopia-chmury"
    for dzien in ("2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04", "2026-12-05", "2026-12-06",
                  "2026-12-07", "2026-12-08", "2026-12-09"):
        (kopie / dzien).mkdir(parents=True)
    (kopie / "inny").mkdir()
    sync.przytnij_kopie(kopie, zostaw=7)
    assert sorted(p.name for p in kopie.iterdir()) == [
        "2026-12-03", "2026-12-04", "2026-12-05", "2026-12-06", "2026-12-07", "2026-12-08", "2026-12-09", "inny"]


def test_plist_harmonogramu(tmp_path):
    import plistlib

    dane = plistlib.loads(sync.plist_harmonogramu("/sciezka/argus-synchronizuj", tmp_path / "argus"))
    assert dane["Label"] == sync.ETYKIETA_LAUNCHD
    assert dane["ProgramArguments"] == ["/sciezka/argus-synchronizuj", "--katalog", str(tmp_path / "argus")]
    assert dane["StartInterval"] == 3600
    assert dane["RunAtLoad"] is True
    assert dane["StandardOutPath"] == dane["StandardErrorPath"] == str(tmp_path / "argus" / "synchronizacja.log")


def test_harmonogram_zapisuje_plik_i_nic_nie_wysyla(tmp_path, monkeypatch, capsys):
    katalog = tmp_path / "argus"
    katalog.mkdir()
    agenci = tmp_path / "LaunchAgents"
    monkeypatch.setattr(sync, "KATALOG_LAUNCHD", agenci)
    monkeypatch.setattr(sync.subprocess, "run", lambda *a, **k: pytest.fail("nic nie powinno się uruchomić"))
    sync.main(["--katalog", str(katalog), "--harmonogram"])
    plik = agenci / f"{sync.ETYKIETA_LAUNCHD}.plist"
    assert plik.exists()
    wyjscie = capsys.readouterr().out
    assert f"launchctl bootstrap gui/$(id -u) {plik}" in wyjscie
    assert "launchctl bootout" in wyjscie  # jak wyłączyć
