import json
import urllib.error

import pytest

from argus.mozg import BladMozgu, MozgOllama


def linie(*kawalki: str, koniec: bool = True) -> list[bytes]:
    wynik = [json.dumps({"message": {"role": "assistant", "content": k}, "done": False}).encode() + b"\n"
             for k in kawalki]
    if koniec:
        wynik.append(json.dumps({"message": {"role": "assistant", "content": ""}, "done": True}).encode() + b"\n")
    return wynik


class Serwer:
    """Udaje Ollamę: zapamiętuje zapytania i oddaje przygotowane linie NDJSON."""

    def __init__(self, *odpowiedzi):
        self.odpowiedzi = list(odpowiedzi)
        self.zapytania: list[tuple[str, dict]] = []

    def __call__(self, url: str, dane: dict):
        self.zapytania.append((url, dane))
        odp = self.odpowiedzi.pop(0)
        if isinstance(odp, Exception):
            raise odp
        return iter(odp)


def test_strumien_oddaje_tresc_kawalek_po_kawalku():
    serwer = Serwer(linie("Oczywiście", ", sir."))
    mozg = MozgOllama(model="bielik", wyslij=serwer, wlasciciel="Ada Nowak")

    assert list(mozg.strumien("Cześć")) == ["Oczywiście", ", sir."]

    url, dane = serwer.zapytania[0]
    assert url == "http://localhost:11434/api/chat"
    assert dane["model"] == "bielik"
    assert dane["stream"] is True
    assert dane["messages"][0]["role"] == "system"
    assert "Ada Nowak" in dane["messages"][0]["content"]
    assert dane["messages"][-1] == {"role": "user", "content": "Cześć"}


def test_historia_rozmowy_trafia_do_kolejnego_pytania_a_reset_ja_czysci():
    serwer = Serwer(linie("Pierwsza."), linie("Druga."), linie("Trzecia."))
    mozg = MozgOllama(wyslij=serwer)

    list(mozg.strumien("Pytanie 1"))
    list(mozg.strumien("Pytanie 2"))
    wiadomosci = serwer.zapytania[1][1]["messages"]
    assert [w["content"] for w in wiadomosci[1:]] == ["Pytanie 1", "Pierwsza.", "Pytanie 2"]

    mozg.reset()
    list(mozg.strumien("Pytanie 3"))
    assert [w["content"] for w in serwer.zapytania[2][1]["messages"][1:]] == ["Pytanie 3"]


def test_historia_ma_limit_zeby_nie_przepelnic_kontekstu():
    serwer = Serwer(*[linie(f"Odp {i}.") for i in range(10)])
    mozg = MozgOllama(wyslij=serwer, maks_historii=4)
    for i in range(10):
        list(mozg.strumien(f"P {i}"))
    wiadomosci = serwer.zapytania[-1][1]["messages"]
    # system + 4 ostatnie wiadomości z historii + bieżące pytanie
    assert [w["content"] for w in wiadomosci[1:]] == ["P 7", "Odp 7.", "P 8", "Odp 8.", "P 9"]


def test_brak_polaczenia_to_czytelny_blad():
    serwer = Serwer(urllib.error.URLError(ConnectionRefusedError(61, "Connection refused")))
    with pytest.raises(BladMozgu, match="Ollam"):
        list(MozgOllama(wyslij=serwer).strumien("Cześć"))


def test_brak_modelu_podpowiada_ollama_pull():
    blad = urllib.error.HTTPError("http://x", 404, "Not Found", {}, None)
    blad.read = lambda: b'{"error":"model \\"bielik\\" not found, try pulling it first"}'
    with pytest.raises(BladMozgu, match="ollama pull bielik"):
        list(MozgOllama(model="bielik", wyslij=Serwer(blad)).strumien("Cześć"))


def test_blad_w_strumieniu_przerywa_odpowiedz():
    serwer = Serwer([b'{"error":"out of memory"}\n'])
    with pytest.raises(BladMozgu, match="out of memory"):
        list(MozgOllama(wyslij=serwer).strumien("Cześć"))


def test_pusta_odpowiedz_to_blad():
    with pytest.raises(BladMozgu, match="żadnej odpowiedzi"):
        list(MozgOllama(wyslij=Serwer(linie())).strumien("Cześć"))


def test_przerwanie_konczy_strumien_bez_bledu_i_nie_zapisuje_historii():
    serwer = Serwer(linie("Raz", " dwa", " trzy"), linie("Nowa."))
    mozg = MozgOllama(wyslij=serwer)
    oddane = []
    for kawalek in mozg.strumien("Pytanie"):
        oddane.append(kawalek)
        mozg.przerwij()
    assert oddane == ["Raz"]

    list(mozg.strumien("Kolejne"))
    assert [w["content"] for w in serwer.zapytania[1][1]["messages"][1:]] == ["Kolejne"]


def test_wlasny_adres_serwera():
    serwer = Serwer(linie("Ok."))
    list(MozgOllama(wyslij=serwer, adres="http://127.0.0.1:9999/").strumien("x"))
    assert serwer.zapytania[0][0] == "http://127.0.0.1:9999/api/chat"


def test_do_historii_trafia_samo_pytanie_bez_fragmentow():
    serwer = Serwer(linie("Odpowiedź [1]."), linie("Ok."))
    mozg = MozgOllama(wyslij=serwer)
    pytanie = "Fragmenty z mojego świata:\n<<<FRAGMENT [1] a.md — A\ndługi tekst\n>>>\n\nPytanie użytkownika: Co to jest?"
    list(mozg.strumien(pytanie))
    assert serwer.zapytania[0][1]["messages"][-1]["content"] == pytanie  # model widzi fragmenty

    list(mozg.strumien("Dalej"))
    assert [w["content"] for w in serwer.zapytania[1][1]["messages"][1:]] == ["Co to jest?", "Odpowiedź [1].", "Dalej"]
