import pytest

from argus.demo import ustawienia_demo
from argus.graf.frazy import ANGIELSKIE_STOP, nazwy, pojecia, wspolwystepowanie
from argus.graf.model import Relacja
from argus.wiedza.embeddingi import EmbedderHash
from argus.wiedza.indeks import Dokument, Indeks
from argus.wiedza.skaner import skanuj
from argus.wiedza.szukaj import STOP


@pytest.fixture(scope="module")
def dokumenty_demo():
    ind = Indeks(":memory:")
    ind.zindeksuj(skanuj(ustawienia_demo()), EmbedderHash())
    return ind.dokumenty()


def _dok(nazwa: str, tekst: str) -> Dokument:
    return Dokument(nazwa, "projekty", tekst, 1)


def test_odmiana_to_jedno_pojecie():
    dokumenty = [
        _dok("a.md", "Prognoza zużycia energii. Prognoza dla miasta, kolejna prognoza."),
        _dok("b.md", "Nowe prognozy pogody oraz sezonowe zapachy kawiarni."),
        _dok("c.md", "Wynik prognozie przypisano błędnie; lasy brzozowe szumiały."),
    ] + [_dok(f"t{i}.md", f"Osobny temat numer {i}: {slowo} i {slowo}ek.")
         for i, slowo in enumerate(["gotowanie", "szachy", "ogrodnictwo", "malarstwo", "fotografia",
                                    "zeglarstwo", "wspinaczka"])]
    wynik = pojecia(dokumenty)
    for wzgledna in ("a.md", "b.md", "c.md"):
        assert [n for k, n, _ in wynik[wzgledna] if k == "progn"] == ["prognoza"]


def test_slowa_pomocnicze_nie_sa_pojeciami(dokumenty_demo):
    for lista in pojecia(dokumenty_demo).values():
        for klucz, _, _ in lista:
            slowa = klucz.split("-")
            assert slowa[0] not in STOP and slowa[-1] not in STOP


def test_pojecia_demo(dokumenty_demo):
    wynik = pojecia(dokumenty_demo)
    assert any(k.split("-")[0] == "rower" or "rower" in k.split("-")
               for k, _, _ in wynik["Projekty/Rowery miejskie/README.md"])
    assert all(len(lista) <= 5 for lista in wynik.values())


def test_nazwy_skroty():
    dokumenty = [
        _dok("a.md", "Dane z PSE i raport PDF, plik CSV."),
        _dok("b.md", "Operator PSE publikuje dane; eksport PDF."),
        _dok("c.md", "Tylko ABC tutaj."),
    ]
    wynik = nazwy(dokumenty)
    assert wynik["a.md"] == [("pse", "PSE")]
    assert wynik["b.md"] == [("pse", "PSE")]
    assert wynik["c.md"] == []


def test_nazwy_bez_narzedzi():
    dokumenty = [_dok("a.md", "Użycie SQL oraz DBT."), _dok("b.md", "Znów SQL i DBT.")]
    assert nazwy(dokumenty) == {"a.md": [], "b.md": []}


def test_wspolwystepowanie_prog_i_kolejnosc():
    przypisania = {
        "a.md": {"p:progn", "a:pse", "n:dbt"},
        "b.md": {"a:pse", "p:progn"},
        "c.md": {"n:dbt"},
    }
    relacje = wspolwystepowanie(przypisania)
    assert relacje == [Relacja("a:pse", "p:progn", "wspolwystepuje", 2.0)]


def test_deterministyczne(dokumenty_demo):
    assert pojecia(dokumenty_demo) == pojecia(list(dokumenty_demo))
    assert nazwy(dokumenty_demo) == nazwy(list(dokumenty_demo))


def _tlo(prefiks: str) -> list[Dokument]:
    return [_dok(f"{prefiks}{i}.md", f"Osobny temat {slowo} i {slowo}ek, numer {i}.")
            for i, slowo in enumerate(["gotowanie", "szachy", "ogrodnictwo", "malarstwo",
                                       "fotografia", "zeglarstwo", "wspinaczka", "rzezba"])]


def test_pliki_kodu_poza_pojeciami_i_nazwami():
    dokumenty = [
        _dok("a.sql", "SELECT kolumna FROM tabela; SELECT kolumna FROM tabela"),
        _dok("b.sql", "SELECT kolumna FROM tabela"),
        _dok("a.py", "self.df = df; self.df.dopasuj(df)"),
        _dok("b.py", "self.df = df"),
    ] + _tlo("t")
    wynik = pojecia(dokumenty)
    ns = nazwy(dokumenty)
    for w in ("a.sql", "b.sql", "a.py", "b.py"):
        assert wynik[w] == [] and ns[w] == []


def test_nazwy_bez_slow_kluczowych_sql():
    dokumenty = [_dok("a.md", "Zapytanie SELECT i WHERE."), _dok("b.md", "Znów SELECT oraz WHERE.")]
    assert nazwy(dokumenty) == {"a.md": [], "b.md": []}


def test_pojecie_narzedzia_pomijane():
    dokumenty = [_dok("a.md", "Warstwy w dbt, dbt i dbt."), _dok("b.md", "Modele dbt oraz dbt.")] + _tlo("t")
    klucze = {k for lista in pojecia(dokumenty).values() for k, _, _ in lista}
    assert "dbt" not in klucze


def test_miesiace_i_slowa_ogolne_nie_sa_pojeciami():
    dokumenty = [_dok("a.md", "Spotkanie lipca. Każde zadanie, powyżej normy."),
                 _dok("b.md", "Wyjazd lipca. Każde zadanie, powyżej normy.")] + _tlo("t")
    klucze = {k for lista in pojecia(dokumenty).values() for k, _, _ in lista}
    assert not {"lipca", "kazde", "powyz"} & klucze
    assert "zadan" in klucze


def test_jeden_dokument_nie_ma_pojec_o_zerowym_wyniku():
    wynik = pojecia([_dok("a.md", "Prognoza zużycia energii dla miasta i prognoza pogody.")])
    assert wynik["a.md"] == []


def test_folder_najwyzszego_poziomu_nie_jest_pojeciem():
    # "Kariera" jest już grupą, więc jako pojęcie byłoby zdublowanym bytem
    dokumenty = [_dok("Kariera/CV.md", "Doświadczenie zawodowe."),
                 _dok("Kariera/List.md", "Motywacja do pracy.")] + [
        _dok(f"Inne/t{i}.md", f"Osobny temat {slowo}.") for i, slowo in enumerate(
            ["gotowanie", "szachy", "ogrodnictwo", "malarstwo", "fotografia"])]
    wynik = pojecia(dokumenty)
    assert not any(k.startswith("kari") for k, _, _ in wynik["Kariera/CV.md"])


def test_bi_nie_jest_nazwa():
    dokumenty = [_dok("a.md", "Raport BI i PSE."), _dok("b.md", "Raport BI oraz PSE.")]
    assert [slug for _, lista in nazwy(dokumenty).items() for slug, _ in lista] == ["pse", "pse"]


def test_znaczniki_maskowania_nie_sa_bytami():
    # [EMAIL] z filtra nie może zostać nazwą "EMAIL" ani pojęciem "email" (małymi literami też)
    dokumenty = [_dok("a.md", "Kontakt: [EMAIL], telefon [TELEFON], konto [IBAN]."),
                 _dok("b.md", "Adres [EMAIL] oraz [PESEL] i [KARTA], [SEKRET], [KLUCZ].")] + _tlo("t")
    assert nazwy(dokumenty)["a.md"] == [] and nazwy(dokumenty)["b.md"] == []
    wynik = pojecia(dokumenty)
    assert not any(k.startswith(("email", "telef", "iban", "pesel", "karta", "sekre", "klucz"))
                   for lista in wynik.values() for k, _, _ in lista)


def test_angielskie_slowa_funkcyjne_nie_zaczynaja_pojec():
    dokumenty = [_dok("a.md", "Data from the sensors. Commit this change. Plan contains budget."),
                 _dok("b.md", "Data from the stations. Commit this fix. Plan contains budget.")] + _tlo("t")
    nazwy_pojec = {n for lista in pojecia(dokumenty).values() for _, n, _ in lista}
    assert not any(n.split()[0] in ANGIELSKIE_STOP or n.split()[-1] in ANGIELSKIE_STOP for n in nazwy_pojec)
    assert "data" in " ".join(nazwy_pojec)  # sama "data" zostaje


def test_pojecie_z_nazwy_pliku_nie_dubluje_dokumentu():
    dokumenty = [_dok("Projekty/wyniki-modeli.md", "Wyniki modeli: wyniki modeli porównano."),
                 _dok("Projekty/inne.md", "Wyniki modeli były dobre. Inne wyniki modeli.")] + _tlo("t")
    klucze = [k for k, _, _ in pojecia(dokumenty)["Projekty/wyniki-modeli.md"]]
    assert "wynik-model" not in klucze
    klucze_inne = [k for k, _, _ in pojecia(dokumenty)["Projekty/inne.md"]]
    assert "wynik-model" in klucze_inne  # u dokumentu o innej nazwie pojęcie zostaje
