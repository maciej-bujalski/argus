"""argus-synchronizuj: wysyła dokumenty z Maca na serwer ARGUS-a w chmurze.

Listę plików wyznacza ten sam skaner, który buduje indeks, więc na serwer trafia dokładnie to,
co ARGUS i tak by przeczytał: bez sekretów z wykluczeń, dowiązań, zdjęć i plików powyżej 5 MB.
Na serwerze folder jest lustrem (plik usunięty na Macu znika też tam). Potem:
nowe ustawienia.toml dla serwera, restart kontenera (indeksacja przyrostowa przy starcie)
i kopia ~/.argus z serwera na Maca (indeks, metryki, notatki agenta), gdyby Oracle odebrał maszynę.

Połączenie idzie przez Tailscale SSH, bez otwartego portu SSH w internecie.
"""

import argparse
import json
import shlex
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from argus.wiedza.skaner import skanuj
from argus.wiedza.ustawienia import Ustawienia, UstawieniaChmury, wczytaj_ustawienia

KATALOG_NA_SERWERZE = "/dane"  # ~/.argus serwera, zamontowane w kontenerze
DOKUMENTY = ".argus/dokumenty"  # to samo z punktu widzenia SSH (katalog domowy użytkownika)
COMPOSE = "argus/deploy/compose.yaml"  # repo sklonowane przez deploy/postaw.sh
UZYTKOWNIK_DOMYSLNY = "ubuntu"  # obraz Ubuntu na Oracle Cloud
ZNAKI_WZORCA = set("*?[\\")


@dataclass
class Wysylka:
    nazwa: str  # nazwa folderu = prefiks ścieżek w indeksie, musi być taka sama na serwerze
    zrodlo: Path
    filtr: str  # reguły dla rsync --include-from
    pominiete: list[str] = field(default_factory=list)


def cel_ssh(chmura: UstawieniaChmury) -> str:
    return chmura.serwer if "@" in chmura.serwer else f"{UZYTKOWNIK_DOMYSLNY}@{chmura.serwer}"


def _filtr(pliki: list[str]) -> tuple[str, list[str]]:
    """Reguły rsync: wpuszczamy katalogi po drodze i same pliki, wszystko inne odrzucamy.

    Nazwy ze znakami wzorca (* ? [ \\) pomijamy: rsync potraktowałby je jak wzorzec, a nie chcę
    zgadywać jego reguł ucieczki. To rzadkie nazwy; lista trafia do komunikatu.
    """
    linie: list[str] = []
    katalogi: set[str] = set()
    pominiete: list[str] = []
    for rel in pliki:
        if ZNAKI_WZORCA & set(rel):
            pominiete.append(rel)
            continue
        czesci = rel.split("/")
        for i in range(1, len(czesci)):
            katalog = "/".join(czesci[:i])
            if katalog not in katalogi:
                katalogi.add(katalog)
                linie.append(f"+ /{katalog}/")
        linie.append(f"+ /{rel}")
    linie.append("- *")
    return "\n".join(linie) + "\n", pominiete


def plan_synchronizacji(u: Ustawienia) -> list[Wysylka]:
    if u.chmura is None:
        raise ValueError("Brak sekcji [chmura] w ustawienia.toml (adres serwera w tailnecie).")
    wysylki = []
    for folder in u.foldery:
        jeden = Ustawienia(foldery=(folder,), wykluczenia=u.wykluczenia, model=u.model, wlasciciel=u.wlasciciel)
        korzen = folder.sciezka.resolve()
        # skaner zwraca ścieżki z nazwą folderu na początku ("Notatki/plan.md")
        pliki = [p.wzgledna.split("/", 1)[1] for p in skanuj(jeden)]
        filtr, pominiete = _filtr(pliki)
        wysylki.append(Wysylka(nazwa=korzen.name, zrodlo=korzen, filtr=filtr, pominiete=pominiete))
    return wysylki


def polecenie_rsync(w: Wysylka, cel: str, plik_filtru: Path) -> list[str]:
    # openrsync z macOS nie ma --protect-args: ścieżka idzie przez zdalną powłokę, stąd cudzysłów
    zdalna = shlex.quote(f"{DOKUMENTY}/{w.nazwa}/")
    return [
        "rsync", "-a", "--delete", "--delete-excluded", f"--include-from={plik_filtru}",
        f"{w.zrodlo}/", f"{cel}:{zdalna}",
    ]


def _toml(tekst: str) -> str:
    # napis JSON jest poprawnym napisem TOML (te same ucieczki, \uXXXX)
    return json.dumps(tekst, ensure_ascii=False)


def ustawienia_serwera(u: Ustawienia) -> str:
    """ustawienia.toml dla serwera: te same foldery, ale z lustra w /dane/dokumenty."""
    if u.chmura is None:
        raise ValueError("Brak sekcji [chmura] w ustawienia.toml.")
    linie = [
        "# Wygenerowane przez argus-synchronizuj na Macu; zmiany rób w ustawieniach na Macu.",
        f"wlasciciel = {_toml(u.wlasciciel)}",
        f"model = {_toml(u.model)}",
        f"wykluczenia = [{', '.join(_toml(w) for w in u.wykluczenia)}]",
        "",
        "[chmura]",
        f"adres = {_toml(u.chmura.adres)}",
        f"serwer = {_toml(u.chmura.serwer)}",
        f"dozwoleni = [{', '.join(_toml(d) for d in u.chmura.dozwoleni)}]",
    ]
    for folder in u.foldery:
        nazwa = folder.sciezka.resolve().name
        linie += ["", "[[folder]]", f"sciezka = {_toml(f'{KATALOG_NA_SERWERZE}/dokumenty/{nazwa}')}",
                  f"obszar = {_toml(folder.obszar)}"]
    return "\n".join(linie) + "\n"


def _uruchom(polecenie: list[str], na_sucho: bool, wejscie: bytes | None = None) -> None:
    print("$ " + shlex.join(polecenie))
    if na_sucho:
        return
    wynik = subprocess.run(polecenie, input=wejscie)
    if wynik.returncode != 0:
        print(f"Błąd (kod {wynik.returncode}). Przerywam: serwer zostaje na poprzednich danych.")
        raise SystemExit(1)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="argus-synchronizuj", description="Dokumenty z Maca na serwer ARGUS-a")
    parser.add_argument("--katalog", type=Path, default=Path.home() / ".argus")
    parser.add_argument("--na-sucho", action="store_true", help="tylko wypisz polecenia")
    parser.add_argument("--bez-kopii", action="store_true", help="bez kopii ~/.argus z serwera na Maca")
    args = parser.parse_args(argv)

    plik = args.katalog / "ustawienia.toml"
    try:
        u = wczytaj_ustawienia(plik)
        wysylki = plan_synchronizacji(u)
    except ValueError as blad:
        print(f"{plik}: {blad}")
        raise SystemExit(2) from None
    cel = cel_ssh(u.chmura)
    katalogi = " ".join(shlex.quote(f"{DOKUMENTY}/{w.nazwa}") for w in wysylki)
    _uruchom(["ssh", cel, f"mkdir -p {katalogi or DOKUMENTY}"], args.na_sucho)
    with tempfile.TemporaryDirectory() as tmp:
        for w in wysylki:
            plik_filtru = Path(tmp) / "filtr.txt"
            plik_filtru.write_text(w.filtr, encoding="utf-8")
            for nazwa in w.pominiete:
                print(f"Pominięto (znaki * ? [ w nazwie): {w.nazwa}/{nazwa}")
            _uruchom(polecenie_rsync(w, cel, plik_filtru), args.na_sucho)
    _uruchom(["ssh", cel, "cat > .argus/ustawienia.toml"], args.na_sucho, ustawienia_serwera(u).encode("utf-8"))
    # restart = indeksacja przyrostowa przy starcie (tylko zmienione pliki)
    _uruchom(["ssh", cel, f"docker compose -f {COMPOSE} restart"], args.na_sucho)
    if not args.bez_kopii:
        kopia = args.katalog / "kopia-chmury"
        _uruchom(["rsync", "-a", "--delete", "--exclude=dokumenty", "--exclude=hf", f"{cel}:.argus/", f"{kopia}/"],
                 args.na_sucho)
    print("Gotowe: serwer ma aktualne dokumenty i przebudowuje indeks.")


if __name__ == "__main__":
    main()
