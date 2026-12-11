import csv
import statistics
from datetime import date, datetime

import pytest

from argus.eksport import eksportuj, generuj_metryki_demo, main
from argus.metryki import Metryki

TERAZ = datetime(2026, 12, 11, 12, 0).timestamp()
NAGLOWKI = {
    "wymiar_data.csv": ["data", "rok", "miesiac", "miesiac_nazwa", "dzien_tygodnia", "dzien_tygodnia_nr",
                        "tydzien_iso", "weekend"],
    "wymiar_mozg.csv": ["mozg", "etykieta", "opis", "lokalny"],
    "wymiar_narzedzie.csv": ["narzedzie", "etykieta", "wymaga_zgody"],
    "wymiar_obszar.csv": ["obszar", "liczba_plikow"],
    "fakt_pytania.csv": ["id", "data", "godzina", "mozg", "czas_s", "zrodla", "najlepszy_wynik", "trafienie",
                         "blad", "dlugosc_pytania", "dlugosc_odpowiedzi"],
    "fakt_zadania.csv": ["id", "data", "godzina", "mozg", "czas_s", "wynik", "liczba_krokow"],
    "fakt_kroki.csv": ["zadanie_id", "nr", "narzedzie", "status"],
    "fakt_pliki.csv": ["plik_id", "obszar", "rozszerzenie", "fragmenty", "data_modyfikacji", "wiek_dni"],
}
PLIKI = [
    ("Projekty/rowery/README.md", "projekty", 4, datetime(2026, 5, 2, 10).timestamp()),
    ("Notatki/pomysly.TXT", "wiedza", 2, datetime(2026, 11, 20, 9).timestamp()),
    ("Kariera/cv", "kariera", 1, datetime(2026, 12, 1, 9).timestamp()),
]


def czytaj(katalog, nazwa):
    with open(katalog / nazwa, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def pelne_metryki():
    m = Metryki(":memory:")
    generuj_metryki_demo(m, TERAZ)
    return m


@pytest.fixture(scope="module")
def wynik(tmp_path_factory):
    cel = tmp_path_factory.mktemp("eksport") / "nowy"
    return cel, eksportuj(pelne_metryki(), PLIKI, cel, TERAZ), pelne_metryki().tabele()


def test_naglowki_i_bom(wynik):
    cel, _, _ = wynik
    for nazwa, kolumny in NAGLOWKI.items():
        surowe = (cel / nazwa).read_bytes()
        assert surowe.startswith(b"\xef\xbb\xbf")
        assert surowe.decode("utf-8-sig").splitlines()[0] == ",".join(kolumny)


def test_liczby_wierszy(wynik):
    cel, liczby, tabele = wynik
    assert set(liczby) == set(NAGLOWKI)
    for nazwa, n in liczby.items():
        assert len(czytaj(cel, nazwa)) == n
    assert liczby["fakt_pytania.csv"] == len(tabele["pytania"])
    assert liczby["fakt_zadania.csv"] == len(tabele["zadania"])
    assert liczby["fakt_kroki.csv"] == len(tabele["kroki"])
    assert liczby["fakt_pliki.csv"] == 3
    assert liczby["wymiar_obszar.csv"] == 3


def test_integralnosc_kluczy(wynik):
    cel, _, _ = wynik
    daty = {w["data"] for w in czytaj(cel, "wymiar_data.csv")}
    mozgi = {w["mozg"] for w in czytaj(cel, "wymiar_mozg.csv")}
    narzedzia = {w["narzedzie"] for w in czytaj(cel, "wymiar_narzedzie.csv")}
    obszary = {w["obszar"] for w in czytaj(cel, "wymiar_obszar.csv")}
    zadania = czytaj(cel, "fakt_zadania.csv")
    for tabela in ("fakt_pytania.csv", "fakt_zadania.csv"):
        for w in czytaj(cel, tabela):
            assert w["data"] in daty and w["mozg"] in mozgi
    assert {w["zadanie_id"] for w in czytaj(cel, "fakt_kroki.csv")} <= {w["id"] for w in zadania}
    assert {w["narzedzie"] for w in czytaj(cel, "fakt_kroki.csv")} <= narzedzia
    assert {w["obszar"] for w in czytaj(cel, "fakt_pliki.csv")} <= obszary
    assert {w["data_modyfikacji"] for w in czytaj(cel, "fakt_pliki.csv")} <= daty


def test_wymiar_daty(wynik):
    cel, _, _ = wynik
    wiersze = czytaj(cel, "wymiar_data.csv")
    daty = [date.fromisoformat(w["data"]) for w in wiersze]
    assert daty == sorted(set(daty)) and daty[-1] == date(2026, 12, 11)
    assert (daty[-1] - daty[0]).days + 1 == len(daty)
    ostatni = wiersze[-1]
    assert (ostatni["rok"], ostatni["miesiac"], ostatni["miesiac_nazwa"]) == ("2026", "12", "grudzień")
    assert (ostatni["dzien_tygodnia"], ostatni["dzien_tygodnia_nr"], ostatni["weekend"]) == ("piątek", "5", "0")
    assert ostatni["tydzien_iso"] == "50"
    assert {w["dzien_tygodnia"] for w in wiersze if w["weekend"] == "1"} == {"sobota", "niedziela"}


def test_trafienie(wynik):
    cel, _, _ = wynik
    wiersze = czytaj(cel, "fakt_pytania.csv")
    assert any(w["blad"] == "1" for w in wiersze)
    for w in wiersze:
        assert w["trafienie"] == str(int(int(w["zrodla"]) > 0 and w["blad"] == "0"))
        assert w["blad"] in ("0", "1")


def test_pytanie_bez_czasu_ma_pusta_wartosc(tmp_path):
    m = Metryki(":memory:")
    m.zapisz_pytanie(czas=TERAZ, mozg="lokalny", czas_s=None, zrodla=0, najlepszy_wynik=None, blad=True,
                     dlugosc_pytania=5, dlugosc_odpowiedzi=0)
    eksportuj(m, [], tmp_path, TERAZ)
    w = czytaj(tmp_path, "fakt_pytania.csv")[0]
    assert w["czas_s"] == "" and w["najlepszy_wynik"] == "" and w["trafienie"] == "0"
    assert w["godzina"] == "12"


def test_nieznane_nazwy_trafiaja_do_wymiarow(tmp_path):
    m = Metryki(":memory:")
    m.zapisz_zadanie(czas=TERAZ, mozg="nowy_mozg", czas_s=1.0, wynik="koniec", kroki=[("dziwne_narzedzie", "ok")])
    eksportuj(m, [], tmp_path, TERAZ)
    assert "nowy_mozg" in {w["mozg"] for w in czytaj(tmp_path, "wymiar_mozg.csv")}
    assert "dziwne_narzedzie" in {w["narzedzie"] for w in czytaj(tmp_path, "wymiar_narzedzie.csv")}


def test_wymiary_stale(wynik):
    cel, _, _ = wynik
    mozgi = {w["mozg"]: w for w in czytaj(cel, "wymiar_mozg.csv")}
    assert mozgi["router"]["etykieta"] == "Darmowe"
    assert [mozgi[n]["lokalny"] for n in ("lokalny", "ollama", "atrapa", "router", "claude")] == ["1", "1", "1", "0", "0"]
    narzedzia = {w["narzedzie"]: w for w in czytaj(cel, "wymiar_narzedzie.csv")}
    assert len(narzedzia) == 5
    assert narzedzia["zapisz_notatke"]["wymaga_zgody"] == "1" and narzedzia["zapisz_notatke"]["etykieta"] == "Notatka"
    assert narzedzia["czytaj_dokument"]["wymaga_zgody"] == "0"


def test_pliki_bez_sciezek(wynik):
    cel, _, _ = wynik
    wiersze = czytaj(cel, "fakt_pliki.csv")
    assert "wzgledna" not in wiersze[0] and "sciezka" not in wiersze[0]
    assert "rowery" not in (cel / "fakt_pliki.csv").read_text(encoding="utf-8")
    assert [w["rozszerzenie"] for w in wiersze] == ["md", "txt", "brak"]
    assert [w["plik_id"] for w in wiersze] == ["1", "2", "3"]
    assert wiersze[0]["wiek_dni"] == str((date(2026, 12, 11) - date(2026, 5, 2)).days)
    assert wiersze[0]["data_modyfikacji"] == "2026-05-02" and wiersze[0]["fragmenty"] == "4"


def test_generator_deterministyczny():
    a, b = pelne_metryki().tabele(), pelne_metryki().tabele()
    assert a == b
    inne = Metryki(":memory:")
    generuj_metryki_demo(inne, TERAZ, ziarno=8)
    assert inne.tabele() != a


def test_generator_wiarygodny():
    t = pelne_metryki().tabele()
    pytania = t["pytania"]
    assert all(TERAZ - 90 * 86400 <= p["czas"] <= TERAZ for p in pytania)
    ze_zrodlami = sum(p["zrodla"] > 0 for p in pytania) / len(pytania)
    assert 0.6 <= ze_zrodlami <= 0.8
    assert 0.01 <= sum(p["blad"] for p in pytania) / len(pytania) <= 0.06
    assert {p["mozg"] for p in pytania} == {"lokalny", "router", "ollama", "claude"}

    def mediana(mozg):
        return statistics.median(p["czas_s"] for p in pytania if p["mozg"] == mozg and not p["blad"])

    assert mediana("lokalny") < mediana("router") < mediana("claude") < mediana("ollama")
    # dni robocze liczniejsze od weekendów (na dzień)
    dni = {}
    for p in pytania:
        dni[datetime.fromtimestamp(p["czas"]).date()] = dni.get(datetime.fromtimestamp(p["czas"]).date(), 0) + 1
    robocze = [n for d, n in dni.items() if d.weekday() < 5]
    weekendy = [n for d, n in dni.items() if d.weekday() >= 5]
    assert statistics.mean(robocze) > statistics.mean(weekendy)
    # trend wzrostowy
    polowa = TERAZ - 45 * 86400
    assert sum(p["czas"] >= polowa for p in pytania) > sum(p["czas"] < polowa for p in pytania)


def test_generator_zadania():
    t = pelne_metryki().tabele()
    zadania, kroki = t["zadania"], t["kroki"]
    assert 25 <= len(zadania) <= 70
    assert all(1 <= z["liczba_krokow"] <= 6 for z in zadania)
    assert 0.7 <= sum(z["wynik"] == "koniec" for z in zadania) / len(zadania) <= 0.97
    assert {k["narzedzie"] for k in kroki} <= {"szukaj_w_dokumentach", "czytaj_dokument", "szukaj_w_wikipedii",
                                                "pobierz_strone", "zapisz_notatke"}
    assert {k["status"] for k in kroki if k["narzedzie"] == "zapisz_notatke"} >= {"ok", "odmowa"}
    assert len(kroki) == sum(z["liczba_krokow"] for z in zadania)


def test_cli_demo(tmp_path, capsys):
    main(["--demo", "--cel", str(tmp_path / "wyjscie")])
    for nazwa in NAGLOWKI:
        assert (tmp_path / "wyjscie" / nazwa).exists()
    wypisane = capsys.readouterr().out
    assert "fakt_pytania.csv" in wypisane and "demo" in wypisane.lower()
    pliki = czytaj(tmp_path / "wyjscie", "fakt_pliki.csv")
    assert len(pliki) > 10
    assert all(0 <= int(w["wiek_dni"]) <= 730 for w in pliki)


def test_cli_demo_stabilne(tmp_path):
    main(["--demo", "--cel", str(tmp_path / "a")])
    main(["--demo", "--cel", str(tmp_path / "b")])
    for nazwa in NAGLOWKI:
        assert (tmp_path / "a" / nazwa).read_bytes() == (tmp_path / "b" / nazwa).read_bytes()


def test_cli_prywatne_bez_indeksu(tmp_path, capsys):
    katalog = tmp_path / "argus"
    Metryki(katalog / "metryki.sqlite").zapisz_pytanie(
        czas=TERAZ, mozg="lokalny", czas_s=0.3, zrodla=1, najlepszy_wynik=0.7, blad=False,
        dlugosc_pytania=10, dlugosc_odpowiedzi=20)
    main(["--katalog", str(katalog)])
    wypisane = capsys.readouterr().out
    assert "indeks" in wypisane.lower() and "nie commituj" in wypisane.lower()
    assert len(czytaj(katalog / "eksport", "fakt_pytania.csv")) == 1
    assert czytaj(katalog / "eksport", "fakt_pliki.csv") == []
