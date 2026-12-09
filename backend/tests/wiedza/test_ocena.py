import json

import numpy as np
import pytest

from argus.demo import KORPUS_DEMO
from argus.wiedza.embeddingi import EmbedderHash, EmbedderST
from argus.wiedza.ocena import (
    PYTANIA, mrr, ocen_wariant, recall_at_k, wczytaj_pytania, zloz_raport)


def test_recall_at_k():
    znalezione = ["a.md", "b.md", "c.md", "d.md"]
    assert recall_at_k(znalezione, ["a.md"], 1) == 1.0
    assert recall_at_k(znalezione, ["a.md", "d.md"], 3) == 0.5
    assert recall_at_k(znalezione, ["x.md"], 5) == 0.0
    assert recall_at_k([], ["a.md"], 5) == 0.0


def test_mrr():
    assert mrr(["a.md", "b.md"], ["a.md"]) == 1.0
    assert mrr(["a.md", "b.md", "c.md"], ["c.md", "b.md"]) == 0.5
    assert mrr(["a.md"], ["x.md"]) == 0.0


def test_deduplikacja_plikow():
    # kilka fragmentów tego samego pliku zajmuje jedną pozycję
    znalezione = ["a.md", "a.md", "b.md", "a.md", "c.md"]
    assert mrr(znalezione, ["b.md"]) == 0.5
    assert recall_at_k(znalezione, ["c.md"], 2) == 0.0
    assert recall_at_k(znalezione, ["c.md"], 3) == 1.0


def test_ocena_hash_na_korpusie():
    pytania = wczytaj_pytania(PYTANIA)
    assert len(pytania) == 40
    w = ocen_wariant(pytania, KORPUS_DEMO, EmbedderHash(), 800, "hybryda")
    assert w.liczba_pytan == 40
    for wartosc in (w.recall1, w.recall3, w.recall5, w.mrr, w.spoza):
        assert 0.0 <= wartosc <= 1.0
    assert w.recall1 <= w.recall3 <= w.recall5
    assert w.fragmenty > 30 and w.czas_indeksacji >= 0
    assert {r.rodzaj for r in w.pytania} == {"dokladne", "parafraza", "spoza"}


def test_wiecej_fragmentow_dla_mniejszego_rozmiaru():
    pytania = wczytaj_pytania(PYTANIA)[:2]
    maly = ocen_wariant(pytania, KORPUS_DEMO, EmbedderHash(), 400, "bm25")
    duzy = ocen_wariant(pytania, KORPUS_DEMO, EmbedderHash(), 1200, "bm25")
    assert maly.fragmenty > duzy.fragmenty


def test_raport_zawiera_tabele_i_nietrafione():
    pytania = wczytaj_pytania(PYTANIA)
    wyniki = [ocen_wariant(pytania, KORPUS_DEMO, EmbedderHash(), 800, t)
              for t in ("bm25", "hybryda")]
    tekst = zloz_raport(wyniki, pominiete=["bge-m3: brak sieci"], wersje={"sentence-transformers": "x"})
    assert "| hash-256 | 800 | bm25 |" in tekst
    assert "Parafrazy" in tekst and "bge-m3: brak sieci" in tekst
    assert "Pytania nietrafione" in tekst


class _FalszywyModel:
    def __init__(self):
        self.teksty = []

    def get_sentence_embedding_dimension(self):
        return 3

    def encode(self, teksty, normalize_embeddings=True):
        self.teksty = list(teksty)
        return np.ones((len(teksty), 3), dtype=np.float32)


@pytest.mark.parametrize("model,prefiks_q,prefiks_d", [
    ("intfloat/multilingual-e5-small", "query: ", "passage: "),
    ("BAAI/bge-m3", "", ""),
])
def test_prefiksy_zaleza_od_modelu(model, prefiks_q, prefiks_d):
    e = EmbedderST(model)
    e._model = _FalszywyModel()
    e.zakoduj(["x"], "zapytanie")
    assert e._model.teksty == [prefiks_q + "x"]
    e.zakoduj(["y"], "dokument")
    assert e._model.teksty == [prefiks_d + "y"]


def test_prog_wektora_dla_modelu_z_tabeli_i_domyslny():
    from argus.wiedza.szukaj import PROG_DOMYSLNY, PROG_WEKTOR
    assert PROG_DOMYSLNY < PROG_WEKTOR["intfloat/multilingual-e5-small"]


def test_model_domyslny_ma_skalibrowany_prog():
    from argus.wiedza.szukaj import PROG_WEKTOR
    from argus.wiedza.ustawienia import MODEL_DOMYSLNY
    assert MODEL_DOMYSLNY in PROG_WEKTOR


def test_recall_dla_pustych_oczekiwanych_rzuca_blad():
    with pytest.raises(ValueError, match="oczekiwane"):
        recall_at_k(["a.md"], [], 3)


def test_zbior_kontrolny_nie_nachodzi_na_glowny():
    from argus.wiedza.ocena import PYTANIA_KONTROLNE
    glowne = wczytaj_pytania(PYTANIA)
    kontrolne = wczytaj_pytania(PYTANIA_KONTROLNE)
    assert sum(1 for p in kontrolne if p.rodzaj == "spoza") >= 10
    assert not {p.tekst for p in kontrolne} & {p.tekst for p in glowne}
    sciezki = {str(p.relative_to(KORPUS_DEMO)).replace("\\", "/") for p in KORPUS_DEMO.rglob("*") if p.is_file()}
    for p in kontrolne:
        assert set(p.oczekiwane) <= sciezki
        assert (p.rodzaj == "spoza") == (not p.oczekiwane)


def test_kontrola_hash_i_raport_ma_sekcje():
    from argus.wiedza.ocena import PYTANIA_KONTROLNE, ocen_kontrolne, zindeksuj_korpus
    z = zindeksuj_korpus(KORPUS_DEMO, EmbedderHash(), 800)
    k = ocen_kontrolne(wczytaj_pytania(PYTANIA_KONTROLNE), z)
    assert 0.0 <= k.spoza <= 1.0 and 0.0 <= k.odrzucone <= 1.0 and k.liczba_spoza >= 10
    pytania = wczytaj_pytania(PYTANIA)
    w = [ocen_wariant(pytania, KORPUS_DEMO, EmbedderHash(), 800, "bm25")]
    tekst = zloz_raport(w, [], {"x": "y"}, kontrolne=[k])
    for naglowek in ("## Zbiór kontrolny", "## Odrzucanie pytań spoza korpusu",
                     "## Pytania dokładne", "## Ustawienie aplikacji", "ten sam indeks"):
        assert naglowek in tekst


def test_wniosek_kontrolny_liczy_z_wynikow():
    from argus.wiedza.ocena import WynikKontrolny, WynikWariantu, _wniosek_kontrolny
    import dataclasses
    z_hasha = ocen_wariant(wczytaj_pytania(PYTANIA), KORPUS_DEMO, EmbedderHash(), 800, "bm25")
    w = dataclasses.replace(z_hasha, spoza=1.0)
    k = WynikKontrolny("hash-256", 800, 10, 0.3, 5, 0.0)
    tekst = " ".join(_wniosek_kontrolny([w], [k], "hash-256", 800))
    assert "tylko 3 z 10" in tekst and "0,300" in tekst and "1,000" in tekst
    assert _wniosek_kontrolny([w], [dataclasses.replace(k, spoza=1.0)], "hash-256", 800) == []
