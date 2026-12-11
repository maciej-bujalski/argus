import asyncio
import threading

from argus.demo import generuj_swiat_demo
from argus.mozg import BladMozgu, MozgAtrapa
from argus.rozmowa import Rozmowa


def zbuduj(mozg):
    zdarzenia: list[dict] = []

    async def wyslij(zdarzenie: dict) -> None:
        zdarzenia.append(zdarzenie)

    rozmowa = Rozmowa(mozg, generuj_swiat_demo(), wyslij)
    return rozmowa, zdarzenia


def bez_dziennika(zdarzenia):
    return [z for z in zdarzenia if z["typ"] != "dziennik"]


def sygnatury(zdarzenia):
    return [
        f"stan:{z['stan']}" if z["typ"] == "stan" else z["typ"]
        for z in bez_dziennika(zdarzenia)
    ]


class MozgBlad:
    """Mózg, który oddaje opcjonalny fragment i rzuca zadany wyjątek."""

    def __init__(self, wyjatek, najpierw=None):
        self.wyjatek = wyjatek
        self.najpierw = najpierw
        self.wywolania = 0
        self.resety = 0

    def strumien(self, tekst):
        self.wywolania += 1
        if self.najpierw:
            yield self.najpierw
        raise self.wyjatek

    def reset(self):
        self.resety += 1

    def przerwij(self):
        pass


def test_pelny_przebieg():
    async def scenariusz():
        rozmowa, z = zbuduj(MozgAtrapa(["Do usług."], opoznienie_s=0))
        await rozmowa.zapytaj("co z rowerami?")
        assert rozmowa.stan == "mowie"
        await rozmowa.mowienie_koniec()
        return rozmowa, z

    rozmowa, z = asyncio.run(scenariusz())
    typy = sygnatury(z)
    assert typy[:3] == ["pytanie", "stan:mysle", "fokus"]
    assert typy[-3:] == ["odpowiedz", "stan:mowie", "stan:czuwanie"]
    assert typy.count("fragment") >= 1
    assert set(typy[3:-3]) == {"fragment"}
    odpowiedz = next(e for e in z if e["typ"] == "odpowiedz")
    assert odpowiedz["tekst"] == "Do usług."
    assert isinstance(odpowiedz["czas_s"], float)
    assert next(e for e in z if e["typ"] == "fokus")["wezel"] == "rowery"
    assert "".join(e["tekst"] for e in z if e["typ"] == "fragment") == "Do usług."
    assert rozmowa.stan == "czuwanie"


def test_dziennik_ma_czas_i_rodzaj():
    async def scenariusz():
        rozmowa, z = zbuduj(MozgAtrapa(["Tak."], opoznienie_s=0))
        await rozmowa.zapytaj("rowery")
        return z

    z = asyncio.run(scenariusz())
    wpisy = [e for e in z if e["typ"] == "dziennik"]
    assert wpisy
    for w in wpisy:
        assert len(w["czas"]) == 8 and w["czas"][2] == ":"
        assert w["rodzaj"] in ("info", "ok", "akcent")
    assert any(w["rodzaj"] == "akcent" and "Zapytanie" in w["tekst"] for w in wpisy)
    assert any(w["rodzaj"] == "ok" and "Odpowiedź w" in w["tekst"] for w in wpisy)


def test_blad_mozgu_wraca_do_czuwania():
    async def scenariusz():
        rozmowa, z = zbuduj(MozgBlad(BladMozgu("brak claude")))
        await rozmowa.zapytaj("cześć")
        return rozmowa, z

    rozmowa, z = asyncio.run(scenariusz())
    assert {"typ": "blad", "tekst": "brak claude"} in z
    assert sygnatury(z)[-2:] == ["blad", "stan:czuwanie"]
    assert any(e["typ"] == "dziennik" and e["rodzaj"] == "akcent" for e in z)
    assert rozmowa.stan == "czuwanie"


def test_blad_po_czesciowej_odpowiedzi():
    async def scenariusz():
        rozmowa, z = zbuduj(MozgBlad(BladMozgu("urwane"), najpierw="Zaczy"))
        await rozmowa.zapytaj("cześć")
        return rozmowa, z

    rozmowa, z = asyncio.run(scenariusz())
    typy = sygnatury(z)
    assert "fragment" in typy and "odpowiedz" not in typy
    assert typy[-2:] == ["blad", "stan:czuwanie"]
    assert rozmowa.stan == "czuwanie"


def test_nieoczekiwany_wyjatek_daje_ogolny_blad(caplog):
    async def scenariusz():
        rozmowa, z = zbuduj(MozgBlad(RuntimeError("tajne szczegóły")))
        await rozmowa.zapytaj("cześć")
        return rozmowa, z

    with caplog.at_level("ERROR"):
        rozmowa, z = asyncio.run(scenariusz())
    blad = next(e for e in z if e["typ"] == "blad")
    assert "tajne" not in blad["tekst"] and blad["tekst"]
    assert sygnatury(z)[-1] == "stan:czuwanie"
    assert rozmowa.stan == "czuwanie"
    assert "tajne szczegóły" in caplog.text


def test_pytanie_w_trakcie_jest_odrzucone():
    mozg = MozgBlad(BladMozgu("nie powinno być wołane"))

    async def scenariusz():
        rozmowa, z = zbuduj(mozg)
        rozmowa.stan = "mowie"
        await rozmowa.zapytaj("jeszcze jedno")
        return rozmowa, z

    rozmowa, z = asyncio.run(scenariusz())
    assert len(z) == 1
    assert z[0]["typ"] == "dziennik" and "Jestem zajęty, sir" in z[0]["tekst"]
    assert mozg.wywolania == 0
    assert rozmowa.stan == "mowie"


def test_pusty_i_za_dlugi_tekst():
    mozg = MozgBlad(BladMozgu("nie powinno być wołane"))

    async def scenariusz():
        rozmowa, z = zbuduj(mozg)
        await rozmowa.zapytaj("   ")
        await rozmowa.zapytaj("a" * 2001)
        return rozmowa, z

    rozmowa, z = asyncio.run(scenariusz())
    assert [e for e in z if e["typ"] == "blad"] == [
        {"typ": "blad", "tekst": "Puste polecenie."},
        {"typ": "blad", "tekst": "Polecenie jest za długie (max 2000 znaków)."},
    ]
    assert not any(e["typ"] in ("stan", "pytanie") for e in z)
    assert mozg.wywolania == 0
    assert rozmowa.stan == "czuwanie"


def test_dokladnie_2000_znakow_jest_przyjete():
    async def scenariusz():
        rozmowa, z = zbuduj(MozgAtrapa(["Ok."], opoznienie_s=0))
        await rozmowa.zapytaj("a" * 2000)
        return z

    z = asyncio.run(scenariusz())
    assert not any(e["typ"] == "blad" for e in z)
    assert any(e["typ"] == "odpowiedz" for e in z)


def test_reset():
    mozg = MozgBlad(BladMozgu("x"))

    async def scenariusz():
        rozmowa, z = zbuduj(mozg)
        await rozmowa.reset()
        return z

    z = asyncio.run(scenariusz())
    assert mozg.resety == 1
    assert any(e["typ"] == "dziennik" and "Nowa rozmowa" in e["tekst"] for e in z)


def test_reset_w_trakcie_pytania_jest_ignorowany():
    mozg = MozgBlad(BladMozgu("x"))

    async def scenariusz():
        rozmowa, z = zbuduj(mozg)
        rozmowa.stan = "mysle"
        await rozmowa.reset()
        return rozmowa, z

    rozmowa, z = asyncio.run(scenariusz())
    assert mozg.resety == 0
    assert rozmowa.stan == "mysle"
    assert len(z) == 1 and z[0]["typ"] == "dziennik"


def test_mowienie_koniec_poza_mowieniem_nic_nie_robi():
    async def scenariusz():
        rozmowa, z = zbuduj(MozgAtrapa(opoznienie_s=0))
        await rozmowa.mowienie_koniec()
        return rozmowa, z

    rozmowa, z = asyncio.run(scenariusz())
    assert z == []
    assert rozmowa.stan == "czuwanie"


def test_fragmenty_plyna_na_biezaco_i_petla_nie_jest_blokowana():
    """Wolny mózg nie może blokować pętli: w trakcie pytania działa inne zadanie."""
    bicia = []

    async def scenariusz():
        rozmowa, z = zbuduj(MozgAtrapa(["a b c d"], opoznienie_s=0.02))

        async def tykanie():
            while rozmowa.stan != "mowie":
                bicia.append(1)
                await asyncio.sleep(0.005)

        await asyncio.gather(rozmowa.zapytaj("rowery"), tykanie())
        return z

    z = asyncio.run(scenariusz())
    assert len(bicia) > 3
    assert sum(1 for e in z if e["typ"] == "fragment") == 4


class MozgWolny:
    """Oddaje słowa po jednym z przerwami; zapamiętuje, czy przerwano i czy generator się zamknął."""

    def __init__(self):
        self.przerwano = threading.Event()
        self.zamkniety = threading.Event()
        self.pierwszy = threading.Event()

    def strumien(self, tekst):
        try:
            for i in range(200):
                if self.przerwano.is_set():
                    return
                yield f"s{i} "
                self.pierwszy.set()
                self.przerwano.wait(0.02)
        finally:
            self.zamkniety.set()

    def reset(self):
        pass

    def przerwij(self):
        self.przerwano.set()


def test_anulowanie_pytania_przerywa_mozg():
    mozg = MozgWolny()

    async def scenariusz():
        rozmowa, z = zbuduj(mozg)
        zadanie = asyncio.create_task(rozmowa.zapytaj("rowery"))
        while not any(e["typ"] == "fragment" for e in z):
            await asyncio.sleep(0.005)
        zadanie.cancel()
        try:
            await zadanie
        except asyncio.CancelledError:
            pass
        return rozmowa

    rozmowa = asyncio.run(scenariusz())
    assert mozg.przerwano.is_set()
    assert mozg.zamkniety.wait(2)
    assert rozmowa.stan == "czuwanie"


def test_blad_wysylania_zamyka_strumien_od_razu():
    mozg = MozgWolny()
    z: list[dict] = []

    async def wyslij(zdarzenie):
        if zdarzenie["typ"] == "fragment":
            raise ConnectionError("gniazdo zamknięte")
        z.append(zdarzenie)

    async def scenariusz():
        rozmowa = Rozmowa(mozg, generuj_swiat_demo(), wyslij)
        await rozmowa.zapytaj("rowery")
        return rozmowa

    rozmowa = asyncio.run(scenariusz())
    assert mozg.przerwano.is_set()
    assert mozg.zamkniety.wait(2)
    assert rozmowa.stan == "czuwanie"


def test_pytanie_bez_dopasowania_nie_wysyla_fokusu():
    async def scenariusz():
        rozmowa, z = zbuduj(MozgAtrapa(["Dobrze."], opoznienie_s=0))
        await rozmowa.zapytaj("Jak się masz?")
        return z

    z = asyncio.run(scenariusz())
    assert "fokus" not in sygnatury(z)
    assert sygnatury(z)[:2] == ["pytanie", "stan:mysle"]


def test_mowienie_koniec_zaraz_po_odpowiedzi_jest_respektowane():
    # Przeglądarka może odpowiedzieć na `odpowiedz` zanim serwer wyśle stan "mowie"
    async def scenariusz():
        zdarzenia: list[dict] = []
        rozmowa = None

        async def wyslij(zdarzenie: dict) -> None:
            zdarzenia.append(zdarzenie)
            if zdarzenie["typ"] == "odpowiedz":
                await rozmowa.mowienie_koniec()  # klient odpowiada natychmiast

        rozmowa = Rozmowa(MozgAtrapa(["Tak."], opoznienie_s=0), generuj_swiat_demo(), wyslij)
        await rozmowa.zapytaj("rowery")
        return rozmowa

    rozmowa = asyncio.run(scenariusz())
    assert rozmowa.stan == "czuwanie"


class MozgZKomunikatami(MozgAtrapa):
    def pobierz_komunikaty(self):
        return ["Groq: limit wyczerpany, przełączam dalej", "Odpowiada: Gemini"]


def test_komunikaty_mozgu_trafiaja_do_dziennika():
    async def scenariusz():
        rozmowa, z = zbuduj(MozgZKomunikatami(["Tak."], opoznienie_s=0))
        await rozmowa.zapytaj("cześć")
        return z

    teksty = [e["tekst"] for e in asyncio.run(scenariusz()) if e["typ"] == "dziennik"]
    assert "Groq: limit wyczerpany, przełączam dalej" in teksty
    assert teksty.index("Odpowiada: Gemini") < next(i for i, t in enumerate(teksty) if t.startswith("Odpowiedź w"))


def test_komunikaty_mozgu_trafiaja_do_dziennika_takze_po_bledzie():
    class Zawiodl(MozgBlad):
        def pobierz_komunikaty(self):
            return ["Groq: limit wyczerpany, przełączam dalej"]

    async def scenariusz():
        rozmowa, z = zbuduj(Zawiodl(BladMozgu("Żaden darmowy model nie odpowiedział")))
        await rozmowa.zapytaj("cześć")
        return z

    teksty = [e["tekst"] for e in asyncio.run(scenariusz()) if e["typ"] == "dziennik"]
    assert "Groq: limit wyczerpany, przełączam dalej" in teksty


def test_metryki_pytania_bez_tresci():
    from argus.metryki import Metryki

    metryki = Metryki(":memory:")

    async def scenariusz():
        zdarzenia = []

        async def wyslij(z):
            zdarzenia.append(z)

        rozmowa = Rozmowa(MozgAtrapa(["Tak."], opoznienie_s=0), generuj_swiat_demo(), wyslij,
                          metryki=metryki, nazwa_mozgu=lambda: "atrapa", czas_teraz=lambda: 1000.0)
        await rozmowa.zapytaj("sekretne pytanie")
        rozmowa.mozg = MozgBlad(BladMozgu("x"))
        rozmowa.stan = "czuwanie"
        await rozmowa.zapytaj("drugie")

    asyncio.run(scenariusz())
    pytania = metryki.tabele()["pytania"]
    assert [(p["mozg"], p["blad"], p["czas"]) for p in pytania] == [("atrapa", 0, 1000.0), ("atrapa", 1, 1000.0)]
    assert pytania[0]["dlugosc_pytania"] == len("sekretne pytanie") and pytania[0]["dlugosc_odpowiedzi"] == 4
    assert "sekretne" not in str(pytania)
