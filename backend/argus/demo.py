"""Fikcyjny świat demo (Ada Nowak), deterministyczny dla danego ziarna."""
import random
from pathlib import Path

from argus.swiat import Swiat, Wezel
from argus.wiedza.ustawienia import FolderSwiata, Ustawienia


def _wezly(rng: random.Random) -> tuple[Wezel, ...]:
    return (
        Wezel("rowery", "Rowery miejskie", f"prognoza · {rng.randint(2, 4)} modele",
              "projekty", ("rower", "rowery", "stacje")),
        Wezel("sad", "Sad i pogoda", f"{rng.randint(3, 6)} czujników · przymrozki",
              "projekty", ("sad", "pogod", "przymroz")),
        Wezel("herbaciarnia", "Herbaciarnia", f"{rng.randint(40, 90)} gatunków · sprzedaż",
              "projekty", ("herbac", "herbat", "sklep")),
        Wezel("notatki", "Notatki", f"{rng.randint(300, 600)} notatek", "wiedza",
              ("notat", "zapisk", "pomysl")),
        Wezel("cv", "CV", "życiorys · wersja PL", "kariera", ("cv", "zyciorys")),
        Wezel("kariera", "Kariera", f"{rng.randint(3, 8)} otwartych rozmów", "kariera",
              ("kariera", "praca", "pracy", "rekrut", "oferty")),
        Wezel("internet", "Internet", "wiedza spoza Twojego świata", "internet",
              ("internet", "wiadomosci", "szukaj")),
    )


def _aktywnosc(rng: random.Random) -> tuple[int, ...]:
    wynik = []
    for godzina in range(24):
        if godzina < 7:
            baza = rng.randint(0, 6)       # noc: prawie cisza
        elif godzina < 9 or godzina >= 21:
            baza = rng.randint(10, 30)     # rano i wieczorem
        else:
            baza = rng.randint(30, 70)     # w ciągu dnia
        wynik.append(baza)
    return tuple(wynik)


def generuj_swiat_demo(ziarno: int = 7) -> Swiat:
    rng = random.Random(ziarno)
    liczba_wezlow = rng.randint(800, 1500)
    return Swiat(
        wlasciciel="Ada Nowak",
        wezly=_wezly(rng),
        liczba_wezlow=liczba_wezlow,
        liczba_polaczen=int(liczba_wezlow * rng.uniform(2.0, 4.0)),
        aktywnosc_24h=_aktywnosc(rng),
    )


KORPUS_DEMO = Path(__file__).parent / "dane_demo" / "swiat"


def ustawienia_demo() -> Ustawienia:
    """Ustawienia wskazujące na wbudowany korpus dokumentów Ady (trzy foldery = trzy obszary)."""
    return Ustawienia(
        foldery=(
            FolderSwiata(KORPUS_DEMO / "Projekty", "projekty"),
            FolderSwiata(KORPUS_DEMO / "Notatki", "wiedza"),
            FolderSwiata(KORPUS_DEMO / "Kariera", "kariera"),
        ),
        wykluczenia=(),
    )
