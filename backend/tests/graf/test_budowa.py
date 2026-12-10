import time

import numpy as np
import pytest

from argus.demo import ustawienia_demo
from argus.graf.budowa import MAKS_BYTOW, podobne_dokumenty, zbuduj_graf
from argus.graf.model import Graf
from argus.wiedza.embeddingi import EmbedderHash
from argus.wiedza.indeks import Indeks
from argus.wiedza.skaner import Plik, skanuj


@pytest.fixture(scope="module")
def indeks_demo():
    ind = Indeks(":memory:")
    ind.zindeksuj(skanuj(ustawienia_demo()), EmbedderHash())
    return ind


def test_graf_demo_spojny(indeks_demo):
    graf = zbuduj_graf(indeks_demo)
    ids = {b.id for b in graf.byty}

    assert len(ids) == len(graf.byty)
    assert all(r.od in ids and r.do in ids for r in graf.relacje)
    rodzaje = {r.rodzaj for r in graf.relacje}
    oczekiwane = {"zawiera", "uzywa", "wspomina", "podobny", "wspolwystepuje"}
    assert oczekiwane <= rodzaje
    assert rodzaje <= oczekiwane | {"odwoluje_sie"}
    assert {b.rodzaj for b in graf.byty} == {"grupa", "dokument", "narzedzie", "pojecie", "nazwa"}
    assert graf.do_json()["statystyki"]["relacje"] == len(graf.relacje)
    assert graf.pominiete_byty == 0


def test_graf_deterministyczny(indeks_demo):
    assert zbuduj_graf(indeks_demo).do_json() == zbuduj_graf(indeks_demo).do_json()


def test_limit_bytow(indeks_demo):
    graf = zbuduj_graf(indeks_demo, maks_bytow=20)
    ids = {b.id for b in graf.byty}
    wszystkie = zbuduj_graf(indeks_demo)

    assert len(graf.byty) <= 20
    assert {b.id for b in wszystkie.byty if b.rodzaj == "grupa"} <= ids
    assert graf.pominiete_byty == len(wszystkie.byty) - len(graf.byty) > 0
    assert all(r.od in ids and r.do in ids for r in graf.relacje)


def test_limit_domyslny():
    assert MAKS_BYTOW == 300


def test_pusty_i_jeden_dokument(tmp_path):
    assert zbuduj_graf(Indeks(":memory:")) == Graf((), (), 0)

    sciezka = tmp_path / "a.md"
    sciezka.write_text("Model LightGBM na danych o rowerach miejskich.", encoding="utf-8")
    ind = Indeks(":memory:")
    ind.zindeksuj([Plik(sciezka, "Notatki/a.md", "wiedza", 1, 1.0)], EmbedderHash())
    graf = zbuduj_graf(ind)

    assert any(b.rodzaj == "dokument" for b in graf.byty)
    assert not any(r.rodzaj == "podobny" for r in graf.relacje)
    # jeden dokument: df = n, więc wynik TF-IDF = 0 i żadne pojęcie nie powstaje
    assert not any(b.rodzaj == "pojecie" for b in graf.byty)


def test_podobne_progi():
    macierz = np.array([[1.0, 0.0, 0.0], [0.99, 0.141, 0.0], [0.0, 0.0, 1.0]], dtype=np.float32)
    macierz /= np.linalg.norm(macierz, axis=1, keepdims=True)

    relacje = podobne_dokumenty(["a", "b", "c"], macierz)

    assert len(relacje) == 1
    r = relacje[0]
    assert (r.od, r.do, r.rodzaj) == ("a", "b", "podobny")
    assert r.waga == round(float(macierz[0] @ macierz[1]), 3)


def test_podobne_najwyzej_trzech_sasiadow_i_bez_duplikatow():
    # sześć dokumentów w jednej płaszczyźnie pod kątami (kosinus = cos różnicy kątów) i 30 ortogonalnych
    # wypełniaczy: wszystkie pary skupiska mają kosinus >= 0,95, więc próg (podłoga 0,5) nikogo nie odcina
    # i o wyniku decyduje wyłącznie limit sąsiadów
    katy = np.radians([0, 1, 3, 7, 12, 18])
    macierz = np.zeros((36, 32), dtype=np.float32)
    macierz[:6, 0], macierz[:6, 1] = np.cos(katy), np.sin(katy)
    macierz[6:, 2:] = np.eye(30)
    nazwy = [f"d{i:02d}" for i in range(36)]

    relacje = podobne_dokumenty(nazwy, macierz)

    pary = {(r.od, r.do) for r in relacje}
    assert len(pary) == len(relacje)
    # każdy bierze 3 najbliższych kątem: d0 {1,2,3}, d1 {0,2,3}, d2 {0,1,3}, d3 {1,2,4}, d4 {2,3,5}, d5 {2,3,4}
    oczekiwane = {(0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3), (3, 4), (2, 4), (4, 5), (3, 5), (2, 5)}
    assert pary == {(f"d{i:02d}", f"d{j:02d}") for i, j in oczekiwane}
    assert len(pary) < 15  # bez limitu byłyby wszystkie 15 par skupiska


def test_podobne_podloga_odcina_szum():
    macierz = np.eye(4, dtype=np.float32)  # wszystkie pary ortogonalne
    assert podobne_dokumenty(list("abcd"), macierz) == []
    assert podobne_dokumenty(["a"], np.eye(1, dtype=np.float32)) == []


def test_wektory_plikow(indeks_demo):
    wzgledne, macierz = indeks_demo.wektory_plikow()

    assert wzgledne == sorted(wzgledne)
    assert len(wzgledne) == indeks_demo.liczba_plikow()
    assert macierz.shape[0] == len(wzgledne)
    assert np.allclose(np.linalg.norm(macierz, axis=1), 1.0, atol=1e-5)


def test_wektory_plikow_pusty_indeks():
    wzgledne, macierz = Indeks(":memory:").wektory_plikow()
    assert wzgledne == [] and macierz.shape[0] == 0


def test_graf_szybki(indeks_demo):
    start = time.perf_counter()
    zbuduj_graf(indeks_demo)
    assert time.perf_counter() - start < 1.0
