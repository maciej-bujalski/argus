from argus.demo import generuj_swiat_demo


def test_demo_deterministyczne():
    assert generuj_swiat_demo(7).do_json() == generuj_swiat_demo(7).do_json()
    a, b = generuj_swiat_demo(7), generuj_swiat_demo(8)
    assert (a.liczba_wezlow, a.liczba_polaczen, a.aktywnosc_24h) != (
        b.liczba_wezlow, b.liczba_polaczen, b.aktywnosc_24h)


def test_demo_ma_wszystkie_obszary():
    swiat = generuj_swiat_demo()
    assert len(swiat.wezly) == 7
    assert {w.obszar for w in swiat.wezly} == {"projekty", "wiedza", "kariera", "internet"}
    assert swiat.wlasciciel == "Ada Nowak"
    assert any(w.id == "internet" for w in swiat.wezly)


def test_liczby_realistyczne():
    swiat = generuj_swiat_demo()
    assert 800 <= swiat.liczba_wezlow <= 1500
    assert swiat.liczba_polaczen > swiat.liczba_wezlow


def test_aktywnosc_ma_24_godziny():
    swiat = generuj_swiat_demo()
    assert len(swiat.aktywnosc_24h) == 24
    noc = sum(swiat.aktywnosc_24h[:7]) / 7
    dzien = sum(swiat.aktywnosc_24h[8:20]) / 12
    assert noc < dzien
