import json

import pytest

from argus.mozg import MozgAtrapa, MozgLokalny
from argus.wybor_mozgu import WyborMozgu, model_w_ollamie


def wybor(tmp_path, domyslny="lokalny", sprawdz=None, plik=True):
    return WyborMozgu(
        tworcy={"lokalny": MozgLokalny, "atrapa": MozgAtrapa},
        domyslny=domyslny,
        plik=tmp_path / "mozg.json" if plik else None,
        sprawdz=sprawdz or {},
    )


def test_bez_zapisu_obowiazuje_domyslny(tmp_path):
    w = wybor(tmp_path)
    assert w.aktualny == "lokalny"
    assert isinstance(w.utworz(), MozgLokalny)


def test_wybor_jest_zapamietany_w_pliku_i_wczytany_przy_kolejnym_starcie(tmp_path):
    wybor(tmp_path).ustaw("atrapa")
    assert json.loads((tmp_path / "mozg.json").read_text()) == {"mozg": "atrapa"}

    nowy = WyborMozgu.z_pliku(
        tworcy={"lokalny": MozgLokalny, "atrapa": MozgAtrapa}, plik=tmp_path / "mozg.json", domyslny="lokalny"
    )
    assert nowy.aktualny == "atrapa"
    assert isinstance(nowy.utworz(), MozgAtrapa)


@pytest.mark.parametrize("tresc", ["{zepsuty", '{"mozg": "nieznany"}', '["lista"]', '{"mozg": 5}'])
def test_zepsuty_albo_nieznany_zapis_daje_domyslny(tmp_path, tresc):
    (tmp_path / "mozg.json").write_text(tresc)
    w = WyborMozgu.z_pliku(tworcy={"lokalny": MozgLokalny}, plik=tmp_path / "mozg.json", domyslny="lokalny")
    assert w.aktualny == "lokalny"


def test_nieznany_mozg_jest_odrzucony(tmp_path):
    w = wybor(tmp_path)
    with pytest.raises(ValueError):
        w.ustaw("gpt")
    assert w.aktualny == "lokalny"


def test_niedostepny_mozg_jest_odrzucony_z_powodem(tmp_path):
    w = wybor(tmp_path, sprawdz={"atrapa": lambda: "Atrapa wyłączona"})
    with pytest.raises(ValueError, match="Atrapa wyłączona"):
        w.ustaw("atrapa")
    assert w.aktualny == "lokalny"
    assert not (tmp_path / "mozg.json").exists()


def test_opcje_opisuja_dostepnosc(tmp_path):
    w = wybor(tmp_path, sprawdz={"atrapa": lambda: "Brak"})
    opcje = {o["nazwa"]: o for o in w.opcje()}
    assert list(opcje) == ["lokalny", "atrapa"]
    assert opcje["lokalny"]["dostepny"] is True and opcje["lokalny"]["powod"] is None
    assert opcje["atrapa"]["dostepny"] is False and opcje["atrapa"]["powod"] == "Brak"
    assert opcje["lokalny"]["etykieta"] == "Lokalny"
    assert opcje["lokalny"]["opis"]


def test_bez_pliku_wybor_dziala_tylko_w_pamieci(tmp_path):
    w = wybor(tmp_path, plik=False)
    w.ustaw("atrapa")
    assert w.aktualny == "atrapa"
    assert not list(tmp_path.iterdir())


def test_blad_zapisu_nie_psuje_zmiany(tmp_path):
    w = WyborMozgu(tworcy={"lokalny": MozgLokalny, "atrapa": MozgAtrapa}, domyslny="lokalny",
                   plik=tmp_path / "plik" / "mozg.json")
    (tmp_path / "plik").write_text("to plik, nie katalog")
    w.ustaw("atrapa")
    assert w.aktualny == "atrapa"


@pytest.mark.parametrize(
    ("szukany", "nazwy", "jest"),
    [
        ("bielik:Q4", ["bielik:Q4"], True),
        ("llama3.2", ["llama3.2:latest"], True),
        ("llama3.2", ["llama3.2:1b"], False),
        ("bielik", [], False),
    ],
)
def test_model_w_ollamie(szukany, nazwy, jest):
    assert model_w_ollamie(szukany, nazwy) is jest
