from argus.demo import generuj_swiat_demo
from argus.swiat import dobierz_fokus


def test_fokus_po_nazwie():
    swiat = generuj_swiat_demo()
    assert dobierz_fokus("co nowego w rowerach miejskich?", swiat) == "rowery"


def test_fokus_bez_ogonkow():
    swiat = generuj_swiat_demo()
    assert dobierz_fokus("herbaciarnie", swiat) == "herbaciarnia"


def test_fokus_ogonki_w_tekscie():
    swiat = generuj_swiat_demo()
    assert dobierz_fokus("Pokaż mi SAD", swiat) == "sad"


def test_fokus_domyslny_internet():
    swiat = generuj_swiat_demo()
    assert dobierz_fokus("zupełnie nic", swiat) == "internet"


def test_do_json_klucze():
    dane = generuj_swiat_demo().do_json()
    assert set(dane) == {
        "wlasciciel", "wezly", "liczba_wezlow", "liczba_polaczen", "aktywnosc_24h",
    }
    assert set(dane["wezly"][0]) == {"id", "nazwa", "opis", "obszar"}
