"""Eksport metryk ARGUS-a do CSV w modelu gwiazdy (pod Power BI) oraz generator syntetycznych danych demo.

Uruchomienie: uv run python -m argus.eksport [--demo] [--katalog ~/.argus] [--cel KATALOG]

Pliki mają UTF-8 z BOM, przecinek jako separator, kropkę dziesiętną, daty ISO i flagi 0/1, więc Power BI
wczytuje je bez ustawień regionalnych. Ścieżek plików z indeksu nie zapisujemy: tylko obszar, rozszerzenie i liczby.
"""

import argparse
import csv
import math
import random
from datetime import date, datetime, timedelta
from pathlib import Path

from argus.metryki import Metryki
from argus.wybor_mozgu import OPISY

MIESIACE = ["styczeń", "luty", "marzec", "kwiecień", "maj", "czerwiec", "lipiec", "sierpień", "wrzesień",
            "październik", "listopad", "grudzień"]
DNI_TYGODNIA = ["poniedziałek", "wtorek", "środa", "czwartek", "piątek", "sobota", "niedziela"]
MAKS_LAT_WSTECZ = 3
LOKALNE_MOZGI = {"lokalny", "ollama", "atrapa"}

# nazwa: (etykieta, wymaga zgody); etykiety jak w HUD-zie (frontend/src/live/Live.tsx)
NARZEDZIA = {
    "szukaj_w_dokumentach": ("Dokumenty", False),
    "czytaj_dokument": ("Czytanie", False),
    "szukaj_w_wikipedii": ("Wikipedia", False),
    "pobierz_strone": ("Strona WWW", False),
    "zapisz_notatke": ("Notatka", True),
}

# data demo jest stała, żeby pliki w repo nie zmieniały się przy każdym uruchomieniu
TERAZ_DEMO = datetime(2026, 12, 11, 12, 0).timestamp()
DNI_DEMO = 730


# --- generator danych demo -------------------------------------------------------------------------------------

# mózg: (waga, mediana czasu odpowiedzi w s)
MOZGI_PYTAN = {"lokalny": (0.42, 0.3), "router": (0.28, 2.0), "ollama": (0.15, 14.0), "claude": (0.15, 6.0)}
MOZGI_ZADAN = {"router": (0.45, 12.0), "ollama": (0.2, 40.0), "claude": (0.35, 20.0)}
# godzina: waga (rano i wieczorem częściej, w nocy prawie cisza)
WAGI_GODZIN = [1, 0, 0, 0, 0, 1, 3, 8, 10, 9, 8, 7, 7, 6, 6, 7, 8, 9, 12, 14, 14, 11, 6, 3]
WAGI_NARZEDZI = {"szukaj_w_dokumentach": 35, "czytaj_dokument": 25, "szukaj_w_wikipedii": 15,
                 "pobierz_strone": 10, "zapisz_notatke": 15}
WAGI_KROKOW = [15, 25, 25, 15, 12, 8]  # po kolei 1..6 kroków


def _losuj(rng: random.Random, wagi: dict[str, tuple]) -> str:
    return rng.choices(list(wagi), weights=[w[0] for w in wagi.values()])[0]


def _czas_odpowiedzi(rng: random.Random, mediana: float, rozrzut: float = 0.5) -> float:
    return round(max(0.05, mediana * math.exp(rng.gauss(0, rozrzut))), 2)


def _znacznik(dzien: date, rng: random.Random) -> float:
    godzina = rng.choices(range(24), weights=WAGI_GODZIN)[0]
    return datetime(dzien.year, dzien.month, dzien.day, godzina, rng.randrange(60), rng.randrange(60)).timestamp()


def _pytanie(rng: random.Random, czas: float, metryki: Metryki) -> None:
    mozg = _losuj(rng, MOZGI_PYTAN)
    blad = rng.random() < 0.03
    zrodla = 0 if blad or rng.random() >= 0.72 else rng.choice([1, 2, 3, 3, 4, 5])
    metryki.zapisz_pytanie(
        czas=czas, mozg=mozg,
        # błąd nie ma czasu odpowiedzi, tak jak w prawdziwych metrykach (mediana liczy tylko udane)
        czas_s=None if blad else _czas_odpowiedzi(rng, MOZGI_PYTAN[mozg][1], 0.35 if mozg == "lokalny" else 0.5),
        zrodla=zrodla, najlepszy_wynik=round(rng.uniform(0.45, 0.92), 2) if zrodla else None,
        blad=blad, dlugosc_pytania=int(rng.lognormvariate(math.log(60), 0.5)),
        dlugosc_odpowiedzi=0 if blad else int(rng.lognormvariate(math.log(250 if mozg == "lokalny" else 700), 0.5)),
    )


def _zadanie(rng: random.Random, czas: float, metryki: Metryki) -> None:
    mozg = _losuj(rng, MOZGI_ZADAN)
    liczba = rng.choices(range(1, 7), weights=WAGI_KROKOW)[0]
    kroki = []
    for _ in range(liczba):
        narzedzie = rng.choices(list(WAGI_NARZEDZI), weights=list(WAGI_NARZEDZI.values()))[0]
        if narzedzie == "zapisz_notatke":
            status = "odmowa" if rng.random() < 0.3 else "ok"
        else:
            status = "blad" if rng.random() < 0.06 else "ok"
        kroki.append((narzedzie, status))
    metryki.zapisz_zadanie(
        czas=czas, mozg=mozg, czas_s=_czas_odpowiedzi(rng, MOZGI_ZADAN[mozg][1] * liczba / 3),
        wynik="koniec" if rng.random() < 0.85 else "blad", kroki=kroki)


def generuj_metryki_demo(metryki: Metryki, teraz: float, dni: int = 90, ziarno: int = 7) -> None:
    """Syntetyczne użycie fikcyjnej właścicielki demo: dni robocze, wieczory i rosnący trend.

    Deterministyczne dla danego ziarna; zapisuje tylko zdarzenia z ostatnich `dni` dni do chwili `teraz`.
    """
    rng = random.Random(ziarno)
    dzis = datetime.fromtimestamp(teraz).date()
    for i in range(dni):
        dzien = dzis - timedelta(days=dni - 1 - i)
        trend = 0.6 + 0.8 * i / max(dni - 1, 1)  # od 60% do 140% średniego dnia
        srednia = (4.5 if dzien.weekday() >= 5 else 8.0) * trend
        liczba_pytan = max(0, round(rng.gauss(srednia, srednia * 0.35)))
        liczba_zadan = 1 if rng.random() < 0.5 * trend else 0  # ok. 15 zadań na miesiąc
        zdarzenia = [(_znacznik(dzien, rng), _pytanie) for _ in range(liczba_pytan)]
        zdarzenia += [(_znacznik(dzien, rng), _zadanie) for _ in range(liczba_zadan)]
        for czas, zapisz in sorted(zdarzenia, key=lambda z: z[0]):
            if czas <= teraz:
                zapisz(rng, czas, metryki)


# --- eksport ---------------------------------------------------------------------------------------------------

def _data(czas: float) -> date:
    return datetime.fromtimestamp(czas).date()


def _pole(wartosc):
    return "" if wartosc is None else wartosc


def _zapisz_csv(cel: Path, nazwa: str, kolumny: list[str], wiersze: list[list]) -> int:
    with open(cel / nazwa, "w", encoding="utf-8-sig", newline="") as f:
        zapis = csv.writer(f, delimiter=",", lineterminator="\n")
        zapis.writerow(kolumny)
        zapis.writerows([[_pole(x) for x in w] for w in wiersze])
    return len(wiersze)


def _rozszerzenie(wzgledna: str) -> str:
    return Path(wzgledna).suffix.lstrip(".").lower() or "brak"


def eksportuj(metryki: Metryki, pliki: list[tuple[str, str, int, float]], cel: Path, teraz: float) -> dict[str, int]:
    """Zapisuje model gwiazdy jako CSV w `cel` i zwraca liczbę wierszy każdego pliku."""
    cel = Path(cel)
    cel.mkdir(parents=True, exist_ok=True)
    tabele = metryki.tabele()
    dzis = _data(teraz)

    daty_zdarzen = [_data(w["czas"]) for t in ("pytania", "zadania") for w in tabele[t]]
    daty_plikow = [_data(mtime) for _, _, _, mtime in pliki]
    najstarsza = min(daty_zdarzen + daty_plikow + [dzis])
    poczatek = max(najstarsza, dzis - timedelta(days=MAKS_LAT_WSTECZ * 365))
    koniec = max(daty_zdarzen + [dzis])

    def w_wymiarze(czas: float) -> date:
        # daty spoza wymiaru (bardzo stare albo z przyszłości) przypinamy do jego krańców, żeby relacja działała
        return min(max(_data(czas), poczatek), koniec)

    liczby: dict[str, int] = {}

    dni = [poczatek + timedelta(days=i) for i in range((koniec - poczatek).days + 1)]
    liczby["wymiar_data.csv"] = _zapisz_csv(
        cel, "wymiar_data.csv",
        ["data", "rok", "miesiac", "miesiac_nazwa", "dzien_tygodnia", "dzien_tygodnia_nr", "tydzien_iso", "weekend"],
        [[d.isoformat(), d.year, d.month, MIESIACE[d.month - 1], DNI_TYGODNIA[d.weekday()], d.weekday() + 1,
          d.isocalendar()[1], int(d.weekday() >= 5)] for d in dni])

    mozgi = dict(OPISY)
    for t in ("pytania", "zadania"):
        for w in tabele[t]:
            mozgi.setdefault(w["mozg"], (w["mozg"], ""))
    liczby["wymiar_mozg.csv"] = _zapisz_csv(
        cel, "wymiar_mozg.csv", ["mozg", "etykieta", "opis", "lokalny"],
        [[nazwa, etykieta, opis, int(nazwa in LOKALNE_MOZGI)] for nazwa, (etykieta, opis) in mozgi.items()])

    narzedzia = dict(NARZEDZIA)
    for k in tabele["kroki"]:
        narzedzia.setdefault(k["narzedzie"], (k["narzedzie"], False))
    liczby["wymiar_narzedzie.csv"] = _zapisz_csv(
        cel, "wymiar_narzedzie.csv", ["narzedzie", "etykieta", "wymaga_zgody"],
        [[nazwa, etykieta, int(zgoda)] for nazwa, (etykieta, zgoda) in narzedzia.items()])

    obszary: dict[str, int] = {}
    for _, obszar, _, _ in pliki:
        obszary[obszar] = obszary.get(obszar, 0) + 1
    liczby["wymiar_obszar.csv"] = _zapisz_csv(
        cel, "wymiar_obszar.csv", ["obszar", "liczba_plikow"], sorted(obszary.items()))

    liczby["fakt_pytania.csv"] = _zapisz_csv(
        cel, "fakt_pytania.csv",
        ["id", "data", "godzina", "mozg", "czas_s", "zrodla", "najlepszy_wynik", "trafienie", "blad",
         "dlugosc_pytania", "dlugosc_odpowiedzi"],
        [[w["id"], w_wymiarze(w["czas"]).isoformat(), datetime.fromtimestamp(w["czas"]).hour, w["mozg"],
          w["czas_s"], w["zrodla"], w["najlepszy_wynik"], int(w["zrodla"] > 0 and not w["blad"]), w["blad"],
          w["dlugosc_pytania"], w["dlugosc_odpowiedzi"]] for w in tabele["pytania"]])

    liczby["fakt_zadania.csv"] = _zapisz_csv(
        cel, "fakt_zadania.csv", ["id", "data", "godzina", "mozg", "czas_s", "wynik", "liczba_krokow"],
        [[w["id"], w_wymiarze(w["czas"]).isoformat(), datetime.fromtimestamp(w["czas"]).hour, w["mozg"],
          w["czas_s"], w["wynik"], w["liczba_krokow"]] for w in tabele["zadania"]])

    liczby["fakt_kroki.csv"] = _zapisz_csv(
        cel, "fakt_kroki.csv", ["zadanie_id", "nr", "narzedzie", "status"],
        [[k["zadanie_id"], k["nr"], k["narzedzie"], k["status"]] for k in tabele["kroki"]])

    liczby["fakt_pliki.csv"] = _zapisz_csv(
        cel, "fakt_pliki.csv", ["plik_id", "obszar", "rozszerzenie", "fragmenty", "data_modyfikacji", "wiek_dni"],
        [[nr, obszar, _rozszerzenie(wzgledna), fragmenty, w_wymiarze(mtime).isoformat(), (dzis - _data(mtime)).days]
         for nr, (wzgledna, obszar, fragmenty, mtime) in enumerate(pliki, start=1)])
    return liczby


# --- wiersz poleceń --------------------------------------------------------------------------------------------

def _pliki_demo(ziarno: int = 7) -> list[tuple[str, str, int, float]]:
    """Statystyki plików z korpusu demo zindeksowanego w pamięci; daty modyfikacji sztuczne i stabilne."""
    from argus.demo import ustawienia_demo
    from argus.wiedza.embeddingi import EmbedderHash
    from argus.wiedza.indeks import Indeks
    from argus.wiedza.skaner import skanuj

    indeks = Indeks(":memory:")
    try:
        indeks.zindeksuj(skanuj(ustawienia_demo()), EmbedderHash())
        statystyki = indeks.pliki_statystyki()
    finally:
        indeks.zamknij()
    rng = random.Random(ziarno)
    return [(wzgledna, obszar, fragmenty, TERAZ_DEMO - rng.uniform(0, (DNI_DEMO - 5) * 86400))
            for wzgledna, obszar, fragmenty, _ in statystyki]


def _pliki_z_indeksu(katalog: Path) -> list[tuple[str, str, int, float]]:
    from argus.wiedza.indeks import Indeks

    kandydaci = [p for p in katalog.glob("indeks-*.sqlite") if not p.name.startswith("indeks-demo")]
    if not kandydaci:
        print(f"Ostrzeżenie: brak indeksu w {katalog} (indeks-*.sqlite): tabela fakt_pliki będzie pusta. "
              "Uruchom najpierw ARGUS-a z --no-demo.")
        return []
    indeks = Indeks(max(kandydaci, key=lambda p: p.stat().st_mtime))
    try:
        return indeks.pliki_statystyki()
    finally:
        indeks.zamknij()


def parsuj_argumenty(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="argus.eksport", description="Eksport metryk ARGUS-a do CSV (Power BI)")
    parser.add_argument("--demo", action="store_true",
                        help="syntetyczne dane demo (stałe, do repozytorium) zamiast Twoich metryk")
    parser.add_argument("--katalog", type=Path, default=Path.home() / ".argus",
                        help="gdzie leżą metryki.sqlite i indeksy (domyślnie ~/.argus)")
    parser.add_argument("--cel", type=Path, default=None,
                        help="katalog wyjściowy (domyślnie ~/.argus/eksport, a z --demo <repo>/powerbi/dane)")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parsuj_argumenty(argv)
    if args.demo:
        # <repo>/backend/argus/eksport.py -> <repo>/powerbi/dane
        cel = args.cel or Path(__file__).resolve().parents[2] / "powerbi" / "dane"
        metryki = Metryki(":memory:")
        generuj_metryki_demo(metryki, TERAZ_DEMO)
        pliki = _pliki_demo()
        teraz = TERAZ_DEMO
    else:
        plik = args.katalog / "metryki.sqlite"
        if not plik.exists():
            print(f"Brak pliku {plik}: najpierw uruchom ARGUS-a i zadaj kilka pytań, żeby zebrać metryki.")
            raise SystemExit(2)
        cel = args.cel or args.katalog / "eksport"
        metryki = Metryki(plik)
        pliki = _pliki_z_indeksu(args.katalog)
        teraz = datetime.now().timestamp()
    liczby = eksportuj(metryki, pliki, cel, teraz)
    print(f"Zapisano {'dane demo' if args.demo else 'eksport'} do {cel}:")
    for nazwa, n in liczby.items():
        print(f"  {nazwa}: {n} wierszy")
    if args.demo:
        print("To syntetyczne dane demo (fikcyjna Ada Nowak), bezpieczne do repozytorium.")
    else:
        print("Uwaga: ten katalog zawiera Twoje prywatne dane o użyciu. Nie commituj go do repozytorium.")


if __name__ == "__main__":
    main()
