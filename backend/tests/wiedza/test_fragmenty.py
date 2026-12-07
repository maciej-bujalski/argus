import pytest

from argus.wiedza.fragmenty import Fragment, podziel


def test_krotki_tekst_jeden_fragment():
    wynik = podziel("Krotki tekst.")
    assert wynik == [Fragment(nr=0, tekst="Krotki tekst.", naglowek="")]


def test_pusty_tekst():
    assert podziel("") == []
    assert podziel("  \n\n \t ") == []


def test_numeracja_od_zera():
    tekst = "\n\n".join(f"Akapit numer {i} " + "slowo " * 20 for i in range(10))
    wynik = podziel(tekst, rozmiar=100, zakladka=20)
    assert len(wynik) > 2
    assert [f.nr for f in wynik] == list(range(len(wynik)))


def test_nie_przekracza_rozmiaru():
    akapity = ["Zdanie pierwsze jest tu. Zdanie drugie tez. " * 8, "x" * 500, "a b c " * 90]
    wynik = podziel("\n\n".join(akapity), rozmiar=120, zakladka=30)
    assert wynik
    assert all(0 < len(f.tekst) <= 150 for f in wynik)


def test_zakladka_z_pelnych_slow():
    tekst = "\n\n".join(f"alfa{i} beta{i} gamma{i} delta{i} epsilon{i}" for i in range(12))
    wynik = podziel(tekst, rozmiar=80, zakladka=25)
    assert len(wynik) > 2
    for poprz, nast in zip(wynik, wynik[1:]):
        slowa = nast.tekst.split()
        # poczatek nastepnego fragmentu to koncowka poprzedniego z pelnych slow
        wspolne = []
        for s in slowa:
            wspolne.append(s)
            if " ".join(wspolne) not in " ".join(poprz.tekst.split()):
                wspolne.pop()
                break
        assert wspolne, "brak zakladki"
        zakladka = " ".join(wspolne)
        assert " ".join(poprz.tekst.split()).endswith(zakladka)
        assert len(zakladka) <= 25


def test_naglowek_zaczyna_fragment_i_trafia_do_sciezki():
    tekst = (
        "Wstep bez naglowka.\n\n"
        "# Rowery miejskie\n\nOpis systemu.\n\n"
        "## Model\n\nTekst o modelu.\n\n"
        "## Cennik\n\nTekst o cenach.\n\n"
        "# Inne\n\nCos innego."
    )
    wynik = podziel(tekst, rozmiar=800, zakladka=100)
    assert [f.naglowek for f in wynik] == [
        "",
        "Rowery miejskie",
        "Rowery miejskie > Model",
        "Rowery miejskie > Cennik",
        "Inne",
    ]
    assert wynik[2].tekst.startswith("## Model")
    assert "Tekst o modelu." in wynik[2].tekst
    assert "Cennik" not in wynik[2].tekst


def test_brak_zakladki_na_granicy_naglowka():
    tekst = "# A\n\n" + "slowo " * 50 + "\n\n# B\n\nkoniec"
    wynik = podziel(tekst, rozmiar=100, zakladka=30)
    assert wynik[-1].tekst.startswith("# B")


def test_dlugie_zdanie_dzielone_twardo():
    tekst = "slowo " * 100
    wynik = podziel(tekst, rozmiar=50, zakladka=10)
    assert len(wynik) > 5
    assert all(len(f.tekst) <= 60 for f in wynik)
    # bez slowa polamanego w pol
    assert all(s == "slowo" for f in wynik for s in f.tekst.split())


def test_slowo_dluzsze_niz_rozmiar_ciete_na_rozmiarze():
    wynik = podziel("x" * 250, rozmiar=100, zakladka=10)
    assert len(wynik) >= 3
    assert all(len(f.tekst) <= 110 for f in wynik)
    assert "".join(f.tekst for f in wynik).count("x") >= 250


def test_zdania_dzielone_na_granicy_zdania():
    tekst = "Pierwsze zdanie tutaj. Drugie zdanie tutaj! Trzecie zdanie tutaj? Czwarte zdanie tutaj."
    wynik = podziel(tekst, rozmiar=50, zakladka=0)
    assert len(wynik) >= 2
    assert wynik[0].tekst.endswith(("tutaj.", "tutaj!"))


def test_tresc_zachowana():
    tekst = (
        "# Tytul\n\n" + " ".join(f"s{i}" for i in range(300)) + ". Koniec zdania.\n\n"
        "## Pod\n\n" + "Zdanie " * 80 + "\n\n" + "z" * 300
    )
    wynik = podziel(tekst, rozmiar=90, zakladka=20)
    zebrane = set(" ".join(f.tekst for f in wynik).split())
    for slowo in tekst.split():
        if len(slowo) <= 90:
            assert slowo in zebrane
    assert all(f.tekst.strip() for f in wynik)


@pytest.mark.parametrize("rozmiar,zakladka", [(0, 0), (-5, 0), (100, 100), (50, 80)])
def test_bledne_parametry(rozmiar, zakladka):
    with pytest.raises(ValueError):
        podziel("tekst", rozmiar=rozmiar, zakladka=zakladka)


def test_komentarz_w_bloku_kodu_nie_jest_naglowkiem():
    tekst = "# Skrypt\n\nOpis.\n\n```python\n# komentarz\nprint(1)\n```\n\n~~~\n# inny\n~~~\n\nKoniec."
    wynik = podziel(tekst)
    assert [f.naglowek for f in wynik] == ["Skrypt"]
    assert "# komentarz" in wynik[0].tekst and "# inny" in wynik[0].tekst


def test_naglowki_wylaczone():
    tekst = "# komentarz\nx = 1\n\n## drugi\ny = 2"
    wynik = podziel(tekst, naglowki=False)
    assert all(f.naglowek == "" for f in wynik)
    assert "# komentarz" in wynik[0].tekst and "## drugi" in " ".join(f.tekst for f in wynik)


def test_pierwszy_fragment_zaczyna_sie_od_naglowka_przy_akapicie_tuz_pod():
    wynik = podziel("# Tytul\nTekst zaraz pod naglowkiem.\n\nDruga czesc.")
    assert wynik[0].tekst.startswith("# Tytul")
    assert wynik[0].naglowek == "Tytul"
