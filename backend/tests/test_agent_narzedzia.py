import json
import socket
import stat
import urllib.request
from types import SimpleNamespace

import pytest

from argus.agent.narzedzia import (
    BladNarzedzia, Narzedzie, _Przekierowania, adres_publiczny, html_na_tekst, zbuduj_narzedzia,
)


def rozwiaz_na(*ip):
    def _r(host, port, *a, **kw):
        return [(socket.AF_INET6 if ":" in i else socket.AF_INET, socket.SOCK_STREAM, 6, "", (i, port))
                for i in ip]
    return _r


class FakeIndeks:
    def __init__(self, teksty):
        self.teksty = teksty

    def tekst_pliku(self, sciezka):
        return self.teksty.get(sciezka)


class FakeWyszukiwarka:
    def __init__(self, teksty=None, trafienia=()):
        self.indeks = FakeIndeks(teksty or {})
        self.trafienia = list(trafienia)
        self.zapytania = []

    def trafne(self, tekst, n=5):
        self.zapytania.append((tekst, n))
        return self.trafienia[:n]


def trafienie(i):
    return SimpleNamespace(wzgledna=f"notatki/p{i}.md", naglowek=f"Nagłówek {i}",
                           tekst="Treść\nfragmentu " * 50, wynik=1.0)


def narz(tmp_path, wysz=None, http=None, rozwiaz=None):
    lista = zbuduj_narzedzia(wysz, tmp_path / "ws", http, rozwiaz or rozwiaz_na("93.184.216.34"))
    return {n.nazwa: n for n in lista}


def test_kolejnosc_i_ryzyko(tmp_path):
    lista = zbuduj_narzedzia(None, tmp_path)
    assert [n.nazwa for n in lista] == ["szukaj_w_dokumentach", "czytaj_dokument",
                                        "szukaj_w_wikipedii", "pobierz_strone", "zapisz_notatke"]
    assert [n.ryzykowne for n in lista] == [False, False, False, False, True]
    assert all(isinstance(n, Narzedzie) and n.opis and n.parametry for n in lista)


def test_szukaj_w_dokumentach(tmp_path):
    w = FakeWyszukiwarka(trafienia=[trafienie(i) for i in range(8)])
    wynik = narz(tmp_path, w)["szukaj_w_dokumentach"].wykonaj({"fraza": "rower"})
    assert w.zapytania == [("rower", 5)]
    linie = wynik.splitlines()
    assert len(linie) == 5
    assert linie[0].startswith("[1] notatki/p0.md — Nagłówek 0: ")


def test_szukaj_bez_trafien(tmp_path):
    assert "Brak" in narz(tmp_path, FakeWyszukiwarka())["szukaj_w_dokumentach"].wykonaj({"fraza": "x"})


def test_czytaj_dokument_przycina(tmp_path):
    w = FakeWyszukiwarka({"a.md": "x" * 9000, "b.md": "krótki"})
    n = narz(tmp_path, w)["czytaj_dokument"]
    assert len(n.wykonaj({"sciezka": "a.md"})) <= 4000
    assert n.wykonaj({"sciezka": "b.md"}) == "krótki"
    assert "nie ma" in n.wykonaj({"sciezka": "c.md"}).lower()


def test_brak_pamieci_wiedzy(tmp_path):
    n = narz(tmp_path, None)
    assert n["szukaj_w_dokumentach"].wykonaj({"fraza": "x"}) == "Brak pamięci wiedzy."
    assert n["czytaj_dokument"].wykonaj({"sciezka": "x"}) == "Brak pamięci wiedzy."


@pytest.mark.parametrize("nazwa,arg", [("szukaj_w_dokumentach", "fraza"), ("czytaj_dokument", "sciezka"),
                                        ("szukaj_w_wikipedii", "fraza"), ("pobierz_strone", "url"),
                                        ("zapisz_notatke", "nazwa")])
def test_brak_argumentu(tmp_path, nazwa, arg):
    n = narz(tmp_path, FakeWyszukiwarka())[nazwa]
    for argumenty in ({}, {arg: "   "}):
        with pytest.raises(BladNarzedzia, match=f"Brak argumentu: {arg}"):
            n.wykonaj(argumenty)


def test_brak_tresci_notatki(tmp_path):
    with pytest.raises(BladNarzedzia, match="Brak argumentu: tresc"):
        narz(tmp_path)["zapisz_notatke"].wykonaj({"nazwa": "a"})


def wiki_http(adresy):
    def http(url):
        adresy.append(url)
        if "list=search" in url:
            dane = {"query": {"search": [{"title": "Rower górski"}, {"title": "Kolarstwo"},
                                         {"title": "BMX"}, {"title": "Czwarty"}]}}
        else:
            dane = {"query": {"pages": {
                "1": {"title": "Rower górski", "extract": "R" * 2000},
                "2": {"title": "Kolarstwo", "extract": "Sport."},
                "3": {"title": "BMX", "extract": "Odmiana."}}}}
        return 200, "application/json", json.dumps(dane).encode()
    return http


def test_wikipedia(tmp_path):
    adresy = []
    wynik = narz(tmp_path, http=wiki_http(adresy))["szukaj_w_wikipedii"].wykonaj({"fraza": "rower"})
    assert "srlimit=3" in adresy[0] and adresy[0].startswith("https://pl.wikipedia.org/w/api.php")
    assert "https://pl.wikipedia.org/wiki/Rower_g%C3%B3rski" in wynik
    assert "https://pl.wikipedia.org/wiki/Kolarstwo" in wynik
    assert "Czwarty" not in wynik
    for blok in wynik.split("\n\n"):
        assert len(blok.split("\n", 2)[-1]) <= 600


def test_wikipedia_brak_wynikow(tmp_path):
    http = lambda url: (200, "application/json", b'{"query":{"search":[]}}')
    assert "Brak" in narz(tmp_path, http=http)["szukaj_w_wikipedii"].wykonaj({"fraza": "zzz"})


def test_wikipedia_blad_http(tmp_path):
    http = lambda url: (503, "", b"")
    with pytest.raises(BladNarzedzia):
        narz(tmp_path, http=http)["szukaj_w_wikipedii"].wykonaj({"fraza": "x"})


def test_pobierz_strone_html(tmp_path):
    html = b"<html><script>zle()</script><body><p>Witaj</p><p>" + b"a" * 6000 + b"</p></body></html>"
    http = lambda url: (200, "text/html; charset=utf-8", html)
    wynik = narz(tmp_path, http=http)["pobierz_strone"].wykonaj({"url": "https://example.com/"})
    assert wynik.startswith("Witaj") and "zle" not in wynik and len(wynik) <= 4000


def test_pobierz_strone_tekst_i_blad(tmp_path):
    n = narz(tmp_path, http=lambda url: (200, "text/plain", "zwykły".encode()))["pobierz_strone"]
    assert n.wykonaj({"url": "https://example.com/"}) == "zwykły"
    n = narz(tmp_path, http=lambda url: (404, "", b""))["pobierz_strone"]
    with pytest.raises(BladNarzedzia, match="404"):
        n.wykonaj({"url": "https://example.com/"})


def test_pobierz_strone_blokuje_prywatny(tmp_path):
    wywolano = []
    n = narz(tmp_path, http=lambda u: wywolano.append(u), rozwiaz=rozwiaz_na("10.0.0.5"))["pobierz_strone"]
    with pytest.raises(BladNarzedzia):
        n.wykonaj({"url": "https://wewnetrzny.example/"})
    assert not wywolano


def test_pobierz_strone_obcina_300kb(tmp_path):
    from argus.agent.narzedzia import LIMIT_BAJTOW
    assert LIMIT_BAJTOW == 300 * 1024


def test_notatka_slug_prawa_i_brak_nadpisania(tmp_path):
    n = narz(tmp_path)["zapisz_notatke"]
    assert n.wykonaj({"nazwa": "Zażółć gęślą jaźń!", "tresc": "a"}) == "Zapisano: zazolc-gesla-jazn.md"
    assert n.wykonaj({"nazwa": "Zażółć gęślą jaźń!", "tresc": "b"}) == "Zapisano: zazolc-gesla-jazn-2.md"
    assert n.wykonaj({"nazwa": "Zażółć gęślą jaźń!", "tresc": "c"}) == "Zapisano: zazolc-gesla-jazn-3.md"
    ws = tmp_path / "ws"
    assert (ws / "zazolc-gesla-jazn.md").read_text(encoding="utf-8") == "a"
    assert stat.S_IMODE((ws / "zazolc-gesla-jazn-2.md").stat().st_mode) == 0o600


def test_notatka_pusty_slug_i_sciezka(tmp_path):
    n = narz(tmp_path)["zapisz_notatke"]
    assert n.wykonaj({"nazwa": "!!!", "tresc": "x"}) == "Zapisano: notatka.md"
    assert n.wykonaj({"nazwa": "../../etc/passwd", "tresc": "x"}) == "Zapisano: etc-passwd.md"
    assert not (tmp_path / "etc").exists()


def test_notatka_za_dluga(tmp_path):
    with pytest.raises(BladNarzedzia):
        narz(tmp_path)["zapisz_notatke"].wykonaj({"nazwa": "a", "tresc": "x" * 20001})
    assert narz(tmp_path)["zapisz_notatke"].wykonaj({"nazwa": "a", "tresc": "x" * 20000})


@pytest.mark.parametrize("url", [
    "http://example.com/", "ftp://example.com/", "https:///x", "https://127.0.0.1/",
    "https://10.1.2.3/", "https://192.168.0.1/", "https://169.254.169.254/latest",
    "https://[::1]/", "https://[::ffff:127.0.0.1]/", "https://0.0.0.0/", "https://224.0.0.1/",
])
def test_adres_odrzucony(url):
    with pytest.raises(BladNarzedzia):
        adres_publiczny(url, rozwiaz_na("93.184.216.34"))


@pytest.mark.parametrize("ip", ["127.0.0.1", "10.0.0.1", "192.168.1.1", "169.254.169.254", "::1",
                                "fe80::1", "::ffff:10.0.0.1"])
def test_host_rozwiazany_na_prywatny(ip):
    with pytest.raises(BladNarzedzia):
        adres_publiczny("https://example.com/", rozwiaz_na(ip))


def test_jeden_prywatny_wsrod_publicznych():
    with pytest.raises(BladNarzedzia):
        adres_publiczny("https://example.com/", rozwiaz_na("93.184.216.34", "10.0.0.1"))


def test_adres_publiczny_ok():
    adres_publiczny("https://example.com/x?y=1", rozwiaz_na("93.184.216.34", "2606:2800:220:1::1"))
    adres_publiczny("https://93.184.216.34/")


def test_blad_dns():
    def zle(*a, **kw):
        raise socket.gaierror("nie ma")
    with pytest.raises(BladNarzedzia):
        adres_publiczny("https://nie-istnieje.example/", zle)


def test_przekierowanie_na_prywatny_blokowane():
    h = _Przekierowania(rozwiaz_na("93.184.216.34"))
    req = urllib.request.Request("https://example.com/")
    with pytest.raises(BladNarzedzia):
        h.redirect_request(req, None, 302, "Found", {}, "http://127.0.0.1/admin")
    h2 = _Przekierowania(rozwiaz_na("192.168.0.2"))
    with pytest.raises(BladNarzedzia):
        h2.redirect_request(req, None, 302, "Found", {}, "https://domowy.example/")
    nowe = h.redirect_request(req, None, 302, "Found", {}, "https://inny.example/")
    assert nowe.full_url == "https://inny.example/"


def test_html_na_tekst():
    html = ("<html><head><style>p{color:red}</style><title>T</title></head><body>"
            "<script>alert(1)</script><noscript>nie</noscript><svg><text>ikona</text></svg>"
            "<h1>Tytuł</h1><p>Ala   ma\n kota</p><div>Drugi<br>wiersz</div></body></html>")
    t = html_na_tekst(html)
    assert "alert" not in t and "color" not in t and "nie" not in t.split() and "ikona" not in t
    assert "Ala ma kota" in t
    assert t.splitlines()[-2:] == ["Drugi", "wiersz"]
    assert "\n\n\n" not in t


# --- poprawki po przeglądzie etapu 4 ---

@pytest.mark.parametrize("ip", ["100.64.0.1", "100.100.100.200", "198.18.0.1", "192.0.2.5"])
def test_zakresy_niepubliczne_spoza_is_private_sa_blokowane(ip):
    with pytest.raises(BladNarzedzia):
        adres_publiczny(f"https://{ip}/")


def test_polaczenie_laczy_sie_z_adresem_sprawdzonym_teraz(monkeypatch):
    """Rebinding: drugie rozwiązanie nazwy dałoby 127.0.0.1, ale łączymy się z tym, co sprawdziliśmy."""
    from argus.agent import narzedzia as n

    odpowiedzi = iter([[(None, None, None, None, ("93.184.216.34", 443))],
                       [(None, None, None, None, ("127.0.0.1", 443))]])
    polaczenia = []
    monkeypatch.setattr(n.socket, "create_connection", lambda adres, timeout=None: polaczenia.append(adres) or object())

    class Kontekst:
        def wrap_socket(self, gniazdo, server_hostname):
            polaczenia.append(server_hostname)
            return gniazdo

    pol = n.PolaczenieZPrzypieciem("example.com", rozwiaz=lambda *a, **k: next(odpowiedzi), context=Kontekst())
    pol.connect()
    assert polaczenia == [("93.184.216.34", 443), "example.com"]


def test_polaczenie_odmawia_gdy_nazwa_wskazuje_na_siec_prywatna():
    from argus.agent import narzedzia as n

    pol = n.PolaczenieZPrzypieciem("zly.example", rozwiaz=lambda *a, **k: [(None, None, None, None, ("10.0.0.1", 443))])
    with pytest.raises(BladNarzedzia):
        pol.connect()
