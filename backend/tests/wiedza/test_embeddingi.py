import sys

import numpy as np
import pytest

from argus.wiedza.embeddingi import EmbedderHash, EmbedderST


def test_hash_deterministyczny_i_znormalizowany():
    e = EmbedderHash(128)
    a = e.zakoduj(["Zażółć gęślą jaźń", "inny tekst"], "dokument")
    b = e.zakoduj(["Zażółć gęślą jaźń", "inny tekst"], "zapytanie")
    assert a.dtype == np.float32 and a.shape == (2, 128)
    assert np.array_equal(a, b)
    assert np.allclose(np.linalg.norm(a, axis=1), 1.0, atol=1e-5)
    assert e.nazwa == "hash-128" and e.wymiar == 128


def test_hash_pusty_tekst_to_zera_bez_nan():
    w = EmbedderHash().zakoduj(["", "!!!"], "dokument")
    assert not np.isnan(w).any()
    assert not w.any()


def test_hash_podobne_teksty_blizej():
    e = EmbedderHash()
    q, bliski, daleki = e.zakoduj(
        ["umowa o pracę wynagrodzenie", "wynagrodzenie z umowy o pracę", "przepis na szarlotkę z jabłkami"],
        "dokument",
    )
    assert q @ bliski > q @ daleki


def test_st_bez_biblioteki_daje_czytelny_blad(monkeypatch):
    monkeypatch.setitem(sys.modules, "sentence_transformers", None)
    with pytest.raises(RuntimeError, match="uv sync --extra ml"):
        EmbedderST("intfloat/multilingual-e5-small").zakoduj(["x"], "zapytanie")


@pytest.mark.model
def test_e5_small_polskie_synonimy():
    e = EmbedderST("intfloat/multilingual-e5-small")
    q, trafny, nietrafny = e.zakoduj(["samochód"], "zapytanie")[0], *e.zakoduj(
        ["auto osobowe do jazdy po mieście", "zupa pomidorowa z makaronem"], "dokument")
    assert q @ trafny > q @ nietrafny


def test_hash_pusta_lista():
    assert EmbedderHash(32).zakoduj([], "dokument").shape == (0, 32)
