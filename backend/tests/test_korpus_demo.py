"""Korpus demo: wystarczająco duży, czytelny dla ekstrakcji, spójny ze zbiorem pytań."""
import json
import re
from pathlib import Path

import pytest

from argus.demo import KORPUS_DEMO, ustawienia_demo
from argus.wiedza.ekstrakcja import wyciagnij_tekst
from argus.wiedza.filtr import maskuj_wrazliwe
from argus.wiedza.skaner import skanuj
from argus.wiedza.szukaj import STOP

PYTANIA = Path(__file__).parent.parent / "argus" / "dane_demo" / "pytania.jsonl"


@pytest.fixture(scope="module")
def pliki():
    return list(skanuj(ustawienia_demo()))


@pytest.fixture(scope="module")
def pytania():
    return [json.loads(l) for l in PYTANIA.read_text(encoding="utf-8").splitlines() if l.strip()]


def test_korpus_demo_ma_wystarczajaco_plikow(pliki):
    assert len(pliki) >= 30
    assert {p.obszar for p in pliki} == {"projekty", "wiedza", "kariera"}


def test_kazdy_plik_sie_ekstrahuje(pliki):
    for p in pliki:
        assert wyciagnij_tekst(p.sciezka).strip(), p.wzgledna


def test_dlugosc_plikow(pliki):
    for p in pliki:
        slowa = len(wyciagnij_tekst(p.sciezka).split())
        assert 150 <= slowa <= 900, (p.wzgledna, slowa)


def test_pytania_poprawne(pytania, pliki):
    assert len(pytania) == 40
    znane = {p.wzgledna for p in pliki}
    for q in pytania:
        assert set(q) == {"pytanie", "oczekiwane", "rodzaj"}
        assert q["rodzaj"] in {"dokladne", "parafraza", "spoza"}
        assert q["pytanie"].strip()
        assert set(q["oczekiwane"]) <= znane, q
    assert sum(q["rodzaj"] == "parafraza" for q in pytania) >= 15
    spoza = [q for q in pytania if q["rodzaj"] == "spoza"]
    assert len(spoza) == 5 and all(q["oczekiwane"] == [] for q in spoza)
    assert all(q["oczekiwane"] for q in pytania if q["rodzaj"] != "spoza")


def test_korpus_ma_dane_do_maskowania(pliki):
    razem: dict[str, int] = {}
    for p in pliki:
        _, maski = maskuj_wrazliwe(wyciagnij_tekst(p.sciezka))
        for k, v in maski.items():
            razem[k] = razem.get(k, 0) + v
    for rodzaj in ("pesel", "telefon", "iban"):
        assert razem.get(rodzaj, 0) >= 1, rodzaj


def test_korpus_demo_istnieje():
    assert KORPUS_DEMO.is_dir()


_OGONKI = str.maketrans("ąćęłńóśźż", "acelnoszz")


def _rdzenie(tekst: str) -> set[str]:
    """Rdzenie jak w EmbedderHash: małe litery, bez ogonków, 5 znaków, słowa od 4 znaków, bez stop-słów."""
    slowa = re.findall(r"\w+", tekst.lower().translate(_OGONKI))
    return {w[:5] for w in slowa if len(w) >= 4 and w not in STOP}


def test_parafrazy_nie_dziela_rzadkich_rdzeni_z_oczekiwanym(pliki, pytania):
    teksty = {p.wzgledna: wyciagnij_tekst(p.sciezka) for p in pliki}
    rdzenie = {w: _rdzenie(t) for w, t in teksty.items()}
    df: dict[str, int] = {}
    for r in rdzenie.values():
        for x in r:
            df[x] = df.get(x, 0) + 1
    for q in pytania:
        if q["rodzaj"] != "parafraza":
            continue
        moje = _rdzenie(q["pytanie"])
        liczby = set(re.findall(r"\d[\d,.]*", q["pytanie"]))
        for w in q["oczekiwane"]:
            wspolne = {x for x in moje & rdzenie[w] if df[x] <= 3}
            assert not wspolne, (q["pytanie"], w, wspolne)
            assert not {l for l in liczby if l in teksty[w]}, (q["pytanie"], w)
