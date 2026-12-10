from argus.graf.model import Byt, Graf, Relacja


def _graf(byty, relacje):
    return Graf(tuple(byty), tuple(relacje))


def test_do_json_deterministyczny():
    byty = [Byt("d:B/b.md", "b.md", "dokument", "wiedza", 2),
            Byt("g:B/", "B", "grupa", "wiedza", 1),
            Byt("n:python", "Python", "narzedzie", "projekty", 1)]
    relacje = [Relacja("g:B/", "d:B/b.md", "zawiera"),
               Relacja("d:B/b.md", "n:python", "uzywa", 3.0),
               Relacja("d:A/a.md", "d:B/b.md", "odwoluje_sie")]
    a = _graf(byty, relacje).do_json()
    b = _graf(byty[::-1], relacje[::-1]).do_json()

    assert a == b
    assert [x["id"] for x in a["byty"]] == sorted(x["id"] for x in a["byty"])
    klucze = [(r["rodzaj"], r["od"], r["do"]) for r in a["relacje"]]
    assert klucze == sorted(klucze)
    assert a["statystyki"] == {"byty": 3, "relacje": 3, "pominiete_byty": 0}
    assert set(a["byty"][0]) == {"id", "nazwa", "rodzaj", "obszar", "waga"}
    assert set(a["relacje"][0]) == {"od", "do", "rodzaj", "waga"}


def test_pusty_graf():
    assert Graf((), ()).do_json() == {
        "byty": [], "relacje": [], "statystyki": {"byty": 0, "relacje": 0, "pominiete_byty": 0}}
