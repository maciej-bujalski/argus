import stat
from datetime import datetime

import pytest

from argus.metryki import Metryki

DZIEN = 86400
TERAZ = datetime(2026, 12, 11, 15, 0).timestamp()


@pytest.fixture
def m(tmp_path):
    return Metryki(tmp_path / "metryki.sqlite")


def test_plik_tylko_dla_wlasciciela(tmp_path):
    plik = tmp_path / "metryki.sqlite"
    Metryki(plik).zapisz_pytanie(czas=TERAZ, mozg="lokalny", czas_s=1.0, zrodla=2, najlepszy_wynik=0.8,
                                 blad=False, dlugosc_pytania=10, dlugosc_odpowiedzi=50)
    assert stat.S_IMODE(plik.stat().st_mode) == 0o600


def test_puste_podsumowanie(m):
    p = m.podsumowanie(teraz=TERAZ)
    assert p["kpi"] == {"pytania_7d": 0, "mediana_s": None, "p90_s": None, "trafienie": None, "bledy": 0,
                        "zadania_7d": 0, "zadania_wykonane": None}
    assert len(p["pytania_dziennie"]) == 30 and all(d["liczba"] == 0 for d in p["pytania_dziennie"])
    assert p["mozgi"] == [] and p["narzedzia"] == []


def test_kpi_pytan(m):
    for i, (mozg, czas_s, zrodla, blad) in enumerate(
        [("ollama", 10.0, 3, False), ("ollama", 20.0, 0, False), ("lokalny", 1.0, 2, False), ("ollama", None, 0, True)]
    ):
        m.zapisz_pytanie(czas=TERAZ - i * 3600, mozg=mozg, czas_s=czas_s, zrodla=zrodla, najlepszy_wynik=0.5,
                         blad=blad, dlugosc_pytania=5, dlugosc_odpowiedzi=20)
    m.zapisz_pytanie(czas=TERAZ - 10 * DZIEN, mozg="claude", czas_s=5.0, zrodla=1, najlepszy_wynik=0.9,
                     blad=False, dlugosc_pytania=5, dlugosc_odpowiedzi=20)
    p = m.podsumowanie(teraz=TERAZ)
    kpi = p["kpi"]
    assert kpi["pytania_7d"] == 4
    assert kpi["bledy"] == 1
    assert kpi["mediana_s"] == 10.0  # z udanych w 7 dniach: 1, 10, 20
    assert kpi["trafienie"] == pytest.approx(2 / 3)  # udane ze źródłami
    assert p["pytania_dziennie"][-1] == {"data": "2026-12-11", "liczba": 4}
    mozgi = {x["mozg"]: x for x in p["mozgi"]}
    assert mozgi["ollama"]["liczba"] == 3 and mozgi["ollama"]["mediana_s"] == 15.0
    assert mozgi["claude"]["liczba"] == 1  # mózgi z całych 30 dni


def test_zadania_i_narzedzia(m):
    m.zapisz_zadanie(czas=TERAZ, mozg="ollama", czas_s=50.0, wynik="koniec",
                     kroki=[("szukaj_w_dokumentach", "ok"), ("zapisz_notatke", "odmowa")])
    m.zapisz_zadanie(czas=TERAZ, mozg="ollama", czas_s=9.0, wynik="blad", kroki=[("pobierz_strone", "blad")])
    p = m.podsumowanie(teraz=TERAZ)
    assert p["kpi"]["zadania_7d"] == 2 and p["kpi"]["zadania_wykonane"] == 0.5
    narz = {x["narzedzie"]: x for x in p["narzedzia"]}
    assert narz["zapisz_notatke"] == {"narzedzie": "zapisz_notatke", "liczba": 1, "odmowy": 1, "bledy": 0}
    assert narz["pobierz_strone"]["bledy"] == 1


def test_eksport_surowych_tabel(m):
    m.zapisz_pytanie(czas=TERAZ, mozg="ollama", czas_s=2.0, zrodla=1, najlepszy_wynik=0.7, blad=False,
                     dlugosc_pytania=5, dlugosc_odpowiedzi=9)
    m.zapisz_zadanie(czas=TERAZ, mozg="ollama", czas_s=3.0, wynik="koniec", kroki=[("czytaj_dokument", "ok")])
    t = m.tabele()
    assert t["pytania"][0]["mozg"] == "ollama"
    assert t["zadania"][0]["liczba_krokow"] == 1
    assert t["kroki"][0]["zadanie_id"] == t["zadania"][0]["id"] and t["kroki"][0]["nr"] == 1
