from argus.mozg import MozgLokalny
from argus.rozmowa import zbuduj_pytanie
from argus.wiedza.szukaj import Trafienie


def _trafienie(wzgledna: str, tekst: str, naglowek: str = "") -> Trafienie:
    return Trafienie(fragment_id=1, wzgledna=wzgledna, obszar="wiedza", naglowek=naglowek, tekst=tekst, wynik=0.9)


def test_bez_zrodel_mowi_wprost_ze_nie_wie():
    odp = "".join(MozgLokalny().strumien("Jaka jest stolica Francji?"))

    assert "nie mam" in odp.lower()
    assert "[" not in odp


def test_cytuje_najtrafniejsze_zdanie_z_przypisem():
    pytanie = zbuduj_pytanie("Jak oceniłem prognozę względem planu PSE?", [
        _trafienie("notatki/etap5.md", "Wstęp do projektu. Prognozę porównałem z planem PSE na tych samych dniach. Koniec."),
        _trafienie("notatki/inne.md", "Zupełnie inny temat o rowerach."),
    ])

    odp = "".join(MozgLokalny().strumien(pytanie))

    assert "Prognozę porównałem z planem PSE na tych samych dniach. [1]" in odp
    assert "Wstęp do projektu" not in odp
    assert "notatki/etap5.md" not in odp  # ścieżki są w panelu źródeł, odpowiedź tylko przypisuje [n]


def test_najwyzej_trzy_zrodla_i_dlugie_zdania_skracane():
    dlugie = "planie " + "słowo " * 200
    pytanie = zbuduj_pytanie("plan", [_trafienie(f"a{i}.md", dlugie) for i in range(5)])

    odp = "".join(MozgLokalny().strumien(pytanie))

    assert "[3]" in odp and "[4]" not in odp
    assert all(len(linia) <= 260 for linia in odp.splitlines())


def test_przerwij_konczy_strumien():
    mozg = MozgLokalny()
    pytanie = zbuduj_pytanie("plan", [_trafienie("a.md", "Plan jeden. Plan dwa.")])
    strumien = mozg.strumien(pytanie)
    next(strumien)
    mozg.przerwij()

    assert list(strumien) == []


def test_fragment_kodu_nie_jest_cytowany_tylko_wskazany():
    pytanie = zbuduj_pytanie("Jak liczę pokrycie planu?", [
        _trafienie("energia/src/ocena.py", "def pokrycie(plan):\n    return float(plan.mean())"),
        _trafienie("notatki/etap5.md", "Pokrycie planu liczę na **tych samych** dniach."),
    ])

    odp = "".join(MozgLokalny().strumien(pytanie))

    assert "Fragment kodu: ocena.py [1]" in odp
    assert "return float" not in odp
    assert "Pokrycie planu liczę na tych samych dniach. [2]" in odp  # bez znaczników markdown
