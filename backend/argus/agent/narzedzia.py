"""Narzędzia agenta: wyszukiwanie w dokumentach, Wikipedia, strony WWW i notatki.

Moduł nie wie nic o modelu. Każde narzędzie przyjmuje słownik argumentów i zwraca tekst.
Błędy, które mają trafić do agenta jako obserwacja (zły argument, zablokowany adres,
awaria HTTP), zgłaszamy jako `BladNarzedzia` z krótkim komunikatem po polsku.
"""

import html.parser
import http.client
import ipaddress
import json
import os
import re
import socket
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

LIMIT_BAJTOW = 300 * 1024
LIMIT_TEKSTU = 4000
LIMIT_WIKI = 600
LIMIT_NOTATKI = 20_000
LIMIT_TRAFIEN = 5
LIMIT_WIKI_WYNIKOW = 3
CZAS_HTTP_S = 15
USER_AGENT = "ARGUS/0.1 (lokalny asystent)"

# get(url) -> (status, content_type, treść do 300 kB)
Http = Callable[[str], tuple[int, str, bytes]]


class BladNarzedzia(Exception):
    """Błąd narzędzia z komunikatem dla użytkownika i agenta (bez sekretów)."""


@dataclass(frozen=True)
class Narzedzie:
    nazwa: str
    opis: str
    parametry: dict[str, str]  # nazwa argumentu -> opis po polsku
    ryzykowne: bool
    wykonaj: Callable[[dict], str]


# --- ochrona przed SSRF -------------------------------------------------------------------------

def _publiczne(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    # is_global zamiast listy wykluczeń: odrzuca też np. 100.64.0.0/10 (CGNAT, Tailscale), którego
    # is_private nie łapie
    return ip.is_global and not ip.is_multicast


def adresy_publiczne(host: str, port: int, rozwiaz=socket.getaddrinfo) -> list[str]:
    """Adresy IP hosta; błąd, jeśli którykolwiek nie jest publiczny."""
    try:
        adresy = [ipaddress.ip_address(host)]
    except ValueError:
        try:
            odpowiedz = rozwiaz(host, port, type=socket.SOCK_STREAM)
        except OSError:
            raise BladNarzedzia("Nie udało się znaleźć serwera o tej nazwie.") from None
        try:
            adresy = [ipaddress.ip_address(str(w[4][0]).split("%")[0]) for w in odpowiedz]
        except ValueError:
            raise BladNarzedzia("Nie udało się ustalić adresu serwera.") from None
        if not adresy:
            raise BladNarzedzia("Nie udało się znaleźć serwera o tej nazwie.")
    if not all(_publiczne(ip) for ip in adresy):
        raise BladNarzedzia("Adres wskazuje na sieć prywatną lub zarezerwowaną, więc jest zablokowany.")
    return [str(ip) for ip in adresy]


def adres_publiczny(url: str, rozwiaz=socket.getaddrinfo) -> None:
    """Przepuszcza tylko https do hosta, którego KAŻDY adres IP jest publiczny."""
    try:
        czesci = urllib.parse.urlsplit(url)
        host = czesci.hostname
        port = czesci.port or 443
    except ValueError:
        raise BladNarzedzia("Niepoprawny adres URL.") from None
    if czesci.scheme != "https":
        raise BladNarzedzia("Dozwolone są tylko adresy https://.")
    if not host:
        raise BladNarzedzia("Adres URL nie zawiera nazwy hosta.")
    adresy_publiczne(host, port, rozwiaz)


class _Przekierowania(urllib.request.HTTPRedirectHandler):
    """Każdy cel przekierowania przechodzi to samo sprawdzenie co adres początkowy."""

    def __init__(self, rozwiaz=socket.getaddrinfo) -> None:
        self._rozwiaz = rozwiaz

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        adres_publiczny(urllib.parse.urljoin(req.full_url, newurl), self._rozwiaz)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class PolaczenieZPrzypieciem(http.client.HTTPSConnection):
    """Łączy się z adresem IP sprawdzonym w tej samej chwili (nazwa rozwiązana raz).

    Bez tego DNS mógłby przy sprawdzeniu oddać adres publiczny, a przy łączeniu 127.0.0.1
    (DNS rebinding). Certyfikat i SNI nadal dotyczą nazwy hosta.
    """

    def __init__(self, host, *, rozwiaz=socket.getaddrinfo, **kw):
        super().__init__(host, **kw)
        self._rozwiaz = rozwiaz

    def connect(self):
        ip = adresy_publiczne(self.host, self.port, self._rozwiaz)[0]
        gniazdo = socket.create_connection((ip, self.port), self.timeout)
        self.sock = self._context.wrap_socket(gniazdo, server_hostname=self.host)


class _HttpsZPrzypieciem(urllib.request.HTTPSHandler):
    def __init__(self, rozwiaz=socket.getaddrinfo) -> None:
        super().__init__()
        self._rozwiaz = rozwiaz

    def https_open(self, req):
        rozwiaz = self._rozwiaz
        return self.do_open(lambda host, **kw: PolaczenieZPrzypieciem(host, rozwiaz=rozwiaz, **kw), req,
                            context=self._context)


def domyslny_http(rozwiaz=socket.getaddrinfo) -> Http:
    # ProxyHandler({}): bez proxy ze zmiennych środowiskowych (połączenie musi iść tam, gdzie sprawdziliśmy)
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}), _HttpsZPrzypieciem(rozwiaz), _Przekierowania(rozwiaz))

    def get(url: str) -> tuple[int, str, bytes]:
        zadanie = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with opener.open(zadanie, timeout=CZAS_HTTP_S) as odp:
                return (odp.status, odp.headers.get("Content-Type", ""),
                        odp.read(LIMIT_BAJTOW + 1)[:LIMIT_BAJTOW])
        except urllib.error.HTTPError as e:
            return e.code, "", b""
        except (urllib.error.URLError, OSError):
            raise BladNarzedzia("Nie udało się połączyć z serwerem.") from None

    return get


# --- HTML -> tekst ------------------------------------------------------------------------------

_POMIJANE = {"script", "style", "noscript", "svg"}
_BLOKI = {"p", "div", "br", "li", "ul", "ol", "tr", "table", "section", "article", "header", "footer",
          "nav", "main", "aside", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "pre", "hr", "form"}


class _Zbieracz(html.parser.HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.kawalki: list[str] = []
        self._glebokosc = 0

    def handle_starttag(self, tag, attrs):
        if tag in _POMIJANE:
            self._glebokosc += 1
        elif tag in _BLOKI:
            self.kawalki.append("\n")

    def handle_endtag(self, tag):
        if tag in _POMIJANE:
            self._glebokosc = max(0, self._glebokosc - 1)
        elif tag in _BLOKI:
            self.kawalki.append("\n")

    def handle_data(self, data):
        if not self._glebokosc:
            self.kawalki.append(re.sub(r"\s+", " ", data))


def html_na_tekst(html_: str) -> str:
    zbieracz = _Zbieracz()
    zbieracz.feed(html_)
    zbieracz.close()
    linie = (w.strip() for w in "".join(zbieracz.kawalki).split("\n"))
    return "\n".join(w for w in linie if w)


# --- pomocnicze ---------------------------------------------------------------------------------

_OGONKI = str.maketrans("ąćęłńóśźż", "acelnoszz")


def _argument(argumenty: dict, nazwa: str) -> str:
    wartosc = argumenty.get(nazwa)
    if not isinstance(wartosc, str) or not wartosc.strip():
        raise BladNarzedzia(f"Brak argumentu: {nazwa}")
    return wartosc.strip()


def _slug(nazwa: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", nazwa.lower().translate(_OGONKI)).strip("-") or "notatka"


def _zdekoduj(tresc: bytes, content_type: str) -> str:
    m = re.search(r"charset=([\w-]+)", content_type, re.I)
    try:
        return tresc.decode(m.group(1) if m else "utf-8", errors="replace")
    except LookupError:
        return tresc.decode("utf-8", errors="replace")


# --- budowa narzędzi ----------------------------------------------------------------------------

def zbuduj_narzedzia(wyszukiwarka, workspace: Path, http: Http | None = None,
                     rozwiaz=socket.getaddrinfo) -> list[Narzedzie]:
    pobierz = http or domyslny_http(rozwiaz)

    def szukaj_w_dokumentach(a: dict) -> str:
        fraza = _argument(a, "fraza")
        if wyszukiwarka is None:
            return "Brak pamięci wiedzy."
        trafienia = wyszukiwarka.trafne(fraza, LIMIT_TRAFIEN)[:LIMIT_TRAFIEN]
        if not trafienia:
            return "Brak trafień w dokumentach."
        return "\n".join(
            f"[{i}] {t.wzgledna} — {t.naglowek}: {' '.join(t.tekst.split())[:200]}"
            for i, t in enumerate(trafienia, start=1))

    def czytaj_dokument(a: dict) -> str:
        sciezka = _argument(a, "sciezka")
        if wyszukiwarka is None:
            return "Brak pamięci wiedzy."
        tekst = wyszukiwarka.indeks.tekst_pliku(sciezka)
        if tekst is None:
            return f"Dokumentu {sciezka} nie ma w pamięci wiedzy."
        return tekst[:LIMIT_TEKSTU]

    def _json(url: str) -> dict:
        status, _, tresc = pobierz(url)
        if status != 200:
            raise BladNarzedzia(f"Wikipedia odpowiedziała błędem HTTP {status}.")
        try:
            return json.loads(tresc.decode("utf-8", errors="replace"))
        except ValueError:
            raise BladNarzedzia("Wikipedia zwróciła niepoprawną odpowiedź.") from None

    def szukaj_w_wikipedii(a: dict) -> str:
        fraza = _argument(a, "fraza")
        baza = "https://pl.wikipedia.org/w/api.php?"
        wyniki = _json(baza + urllib.parse.urlencode({
            "action": "query", "list": "search", "srsearch": fraza, "format": "json",
            "srlimit": LIMIT_WIKI_WYNIKOW}))
        tytuly = [w["title"] for w in wyniki.get("query", {}).get("search", [])
                  if isinstance(w.get("title"), str)][:LIMIT_WIKI_WYNIKOW]
        if not tytuly:
            return "Brak wyników w Wikipedii."
        opisy = _json(baza + urllib.parse.urlencode({
            "action": "query", "prop": "extracts", "exintro": 1, "explaintext": 1,
            "titles": "|".join(tytuly), "format": "json"}))
        streszczenia = {s.get("title"): s.get("extract") or ""
                        for s in opisy.get("query", {}).get("pages", {}).values()}
        bloki = []
        for tytul in tytuly:
            adres = "https://pl.wikipedia.org/wiki/" + urllib.parse.quote(tytul.replace(" ", "_"))
            bloki.append(f"{tytul}\n{adres}\n{' '.join(streszczenia.get(tytul, '').split())[:LIMIT_WIKI]}")
        return "\n\n".join(bloki)

    def pobierz_strone(a: dict) -> str:
        url = _argument(a, "url")
        adres_publiczny(url, rozwiaz)
        status, typ, tresc = pobierz(url)
        if status != 200:
            raise BladNarzedzia(f"Serwer odpowiedział błędem HTTP {status}.")
        tekst = _zdekoduj(tresc[:LIMIT_BAJTOW], typ)
        if "html" in typ.lower() or tekst.lstrip()[:15].lower().startswith(("<!doctype", "<html")):
            tekst = html_na_tekst(tekst)
        return tekst[:LIMIT_TEKSTU]

    def zapisz_notatke(a: dict) -> str:
        nazwa = _argument(a, "nazwa")
        tresc = _argument(a, "tresc")
        if len(tresc) > LIMIT_NOTATKI:
            raise BladNarzedzia(f"Notatka jest za długa (limit {LIMIT_NOTATKI} znaków).")
        workspace.mkdir(parents=True, exist_ok=True)
        slug = _slug(nazwa)
        numer = 1
        while True:
            plik = workspace / (f"{slug}.md" if numer == 1 else f"{slug}-{numer}.md")
            try:
                deskryptor = os.open(plik, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            except FileExistsError:
                numer += 1
                continue
            except OSError:
                raise BladNarzedzia("Nie udało się zapisać notatki.") from None
            with os.fdopen(deskryptor, "w", encoding="utf-8") as f:
                f.write(tresc)
            os.chmod(plik, 0o600)
            return f"Zapisano: {plik.name}"

    return [
        Narzedzie("szukaj_w_dokumentach",
                  "Przeszukuje dokumenty użytkownika i zwraca listę najtrafniejszych fragmentów ze ścieżkami.",
                  {"fraza": "czego szukać w dokumentach"}, False, szukaj_w_dokumentach),
        Narzedzie("czytaj_dokument",
                  "Zwraca początek pełnego tekstu dokumentu o podanej ścieżce z wyników wyszukiwania.",
                  {"sciezka": "ścieżka dokumentu dokładnie taka, jak w wynikach szukaj_w_dokumentach"},
                  False, czytaj_dokument),
        Narzedzie("szukaj_w_wikipedii",
                  "Szuka w polskiej Wikipedii i zwraca krótkie streszczenia trzech najlepszych artykułów z adresami.",
                  {"fraza": "hasło lub pytanie do wyszukania"}, False, szukaj_w_wikipedii),
        Narzedzie("pobierz_strone",
                  "Pobiera publiczną stronę internetową (tylko https) i zwraca jej tekst bez znaczników HTML.",
                  {"url": "pełny adres strony zaczynający się od https://"}, False, pobierz_strone),
        Narzedzie("zapisz_notatke",
                  "Zapisuje tekst jako nową notatkę w katalogu roboczym bez nadpisywania istniejących plików.",
                  {"nazwa": "krótka nazwa notatki", "tresc": "treść notatki"}, True, zapisz_notatke),
    ]
