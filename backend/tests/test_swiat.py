from argus.demo import generuj_swiat_demo
from argus.swiat import Swiat, Wezel, dobierz_fokus


def test_fokus_po_nazwie():
    swiat = generuj_swiat_demo()
    assert dobierz_fokus("co nowego w rowerach miejskich?", swiat) == "rowery"


def test_fokus_bez_ogonkow():
    swiat = generuj_swiat_demo()
    assert dobierz_fokus("herbaciarnie", swiat) == "herbaciarnia"


def test_fokus_ogonki_w_tekscie():
    swiat = generuj_swiat_demo()
    assert dobierz_fokus("Pokaż mi SAD", swiat) == "sad"


def test_fokus_brak_dopasowania_to_none():
    swiat = generuj_swiat_demo()
    assert dobierz_fokus("zupełnie nic", swiat) is None
    assert dobierz_fokus("Jak się masz?", swiat) is None
    assert dobierz_fokus("Jak wygląda mój dzień?", swiat) is None


def test_fokus_pusty_tekst():
    assert dobierz_fokus("", generuj_swiat_demo()) is None
    assert dobierz_fokus("   ", generuj_swiat_demo()) is None


def test_fokus_po_obszarze_daje_pierwszy_wezel_obszaru():
    swiat = generuj_swiat_demo()
    assert dobierz_fokus("Co mam w projektach?", swiat) == "rowery"
    assert dobierz_fokus("Pokaż projekt", swiat) == "rowery"
    assert dobierz_fokus("Co mam w wiedzy?", swiat) == "notatki"
    assert dobierz_fokus("Jak idzie kariera?", swiat) == "kariera"
    assert dobierz_fokus("Co nowego w internecie?", swiat) == "internet"


def test_fokus_wezel_wygrywa_z_obszarem():
    swiat = generuj_swiat_demo()
    # "projekt" wskazuje obszar, ale "herbaciarnia" to konkretny węzeł
    assert dobierz_fokus("projekt herbaciarnia", swiat) == "herbaciarnia"


def test_fokus_praca_to_nie_pracuje():
    swiat = generuj_swiat_demo()
    assert dobierz_fokus("Nad czym pracuję?", swiat) is None
    assert dobierz_fokus("Szukam nowej pracy", swiat) == "kariera"


def test_fokus_polskie_litery_wielkie_i_male():
    swiat = generuj_swiat_demo()
    assert dobierz_fokus("ŻYCIORYS", swiat) == "cv"
    assert dobierz_fokus("Ł", swiat) is None
    swiat_pl = Swiat(
        wlasciciel="X",
        wezly=(Wezel("lodz", "Łódź", "", "projekty"), Wezel("zrodla", "Źródła", "", "wiedza")),
        liczba_wezlow=2, liczba_polaczen=1, aktywnosc_24h=(),
    )
    assert dobierz_fokus("jedziemy do łodzi", swiat_pl) == "lodz"
    assert dobierz_fokus("ŹRÓDŁA", swiat_pl) == "zrodla"


def test_do_json_klucze():
    dane = generuj_swiat_demo().do_json()
    assert set(dane) == {
        "wlasciciel", "wezly", "liczba_wezlow", "liczba_polaczen", "aktywnosc_24h",
    }
    assert set(dane["wezly"][0]) == {"id", "nazwa", "opis", "obszar"}


def test_zrodlo_trafia_do_najdluzszego_prefiksu():
    from argus.swiat import Swiat, Wezel, wezel_zrodla
    ogolny = Wezel("notatki", "Notatki", "", "wiedza", (), "Notatki/")
    kursy = Wezel("kursy", "Kursy", "", "wiedza", (), "Notatki/Kursy/")
    swiat = Swiat("x", (ogolny, kursy), 0, 0, (0,) * 24)

    assert wezel_zrodla("Notatki/Kursy/sql.md", swiat) == "kursy"
    assert wezel_zrodla("Notatki/plan.md", swiat) == "notatki"
    assert wezel_zrodla("Inne/a.md", swiat) is None
