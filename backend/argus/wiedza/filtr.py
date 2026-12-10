"""Filtr danych wrażliwych: maskuje klucze i sekrety, PESEL, IBAN, karty, e-maile i telefony."""
import re
from typing import Callable

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_IBAN = re.compile(r"(?<!\w)PL[ -]?\d{2}(?:[ -]?\d{4}){6}(?!\d)", re.I)
_IBAN_BEZ_PREFIKSU = re.compile(r"(?<!\d)\d{2}(?:[ -]?\d{4}){6}(?!\d)")
# Twarde i cienkie spacje (typowe w tekście z PDF i docx) sprowadzamy do zwykłej spacji.
_DZIWNE_SPACJE = re.compile(r"[\u00a0\u2000-\u200a\u202f\u205f\u3000]")

# --- sekrety w treści ---
_PEM = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)", re.S)
# Wersja reguł maskowania: zmiana wymusza ponowne zindeksowanie (patrz Indeks), żeby stare
# indeksy nie zachowały tekstu, który nowsza wersja filtra by zamaskowała.
WERSJA_FILTRA = 2
# Znaczniki, którymi filtr zastępuje wartości wrażliwe; graf wiedzy wycina je z tekstu przed szukaniem bytów
ZNACZNIKI_MASKI = re.compile(r"\[(?:EMAIL|IBAN|KARTA|PESEL|TELEFON|SEKRET|KLUCZ)\]")

# Nazwa klucza KOŃCZY się słowem-kluczem (opcjonalnie z "_key"): password_field, token_count,
# tokenizer czy secret_santa to zwykłe zmienne. max_tokens też nie (liczba mnoga).
_NAZWA_SEKRETU = (r"(?<![\w.-])[\w.-]*?(?:password|passwd|has[lł]o|secret|sekret|token"
                  r"|api[_-]?key|apikey|access[_-]?key)(?:[_-]?key)?(?![\w.-])")
_NIE_SEKRET = frozenset("none true false null nil nan undefined str int float bool bytes "
                        "list dict set tuple any object".split())
# klucz = "tekst w cudzysłowie": literał napisowy, w dowolnym miejscu
_SEKRET_ROWNA_SIE_CYTAT = re.compile(
    "(?P<k>" + _NAZWA_SEKRETU + r"[\"']?[ \t]*=(?!=)[ \t]*)(?P<v>\"[^\"\n]+\"|'[^'\n]+')", re.I)
# NAZWA=wartość: gołą wartość maskujemy tylko, gdy to cała linia (.env, ini), bez ( [ .
_SEKRET_ROWNA_SIE_LINIA = re.compile(
    r"^(?P<k>[ \t]*(?:export[ \t]+)?" + _NAZWA_SEKRETU + r"[ \t]*=(?!=)[ \t]*)"
    r"(?P<v>[^\s()\[\].\"']+)[ \t]*$", re.I | re.M)
# klucz: wartość. W cudzysłowie (JSON) gdziekolwiek; goła wartość tylko samotna w linii
# (YAML, ini). Zdanie "Token: to jednostka" ma za dużo słów, więc proza zostaje nietknięta.
_SEKRET_DWUKROPEK_CYTAT = re.compile(
    "(?P<k>" + _NAZWA_SEKRETU + r"[\"']?[ \t]*:[ \t]*)(?P<v>\"[^\"\n]+\"|'[^'\n]+')", re.I)
_SEKRET_DWUKROPEK_LINIA = re.compile(
    r"^(?P<k>[ \t]*(?:-[ \t]+)?[\"']?" + _NAZWA_SEKRETU + r"[\"']?[ \t]*:[ \t]+)"
    r"(?P<v>[^\s,;\"'#()\[\]]+)(?=[ \t]*(?:,|#.*)?$)", re.I | re.M)
_HASLO_W_URL = re.compile(r"(?P<k>://[^\s:/@]+:)(?P<v>[^\s@/]+)(?=@)")
_BEARER = re.compile(r"\bBearer\s+[\w.~+/-]{20,}")
_KSZTALTY_TOKENOW = re.compile(
    r"(?<![\w-])(?:"
    r"sk-[A-Za-z0-9_-]{20,}"
    r"|gh[pousr]_[A-Za-z0-9]{30,}"
    r"|github_pat_[A-Za-z0-9_]{20,}"
    r"|glpat-[\w-]{20,}"
    r"|hf_[A-Za-z0-9]{30,}"
    r"|AIza[\w-]{35}"
    r"|[sr]k_(?:live|test)_\w{20,}"
    r"|AKIA[0-9A-Z]{16}"
    r"|xox[abpr]-[A-Za-z0-9-]{10,}"
    r"|eyJ[\w-]{5,}\.eyJ[\w-]{5,}\.[\w-]{5,}"
    r")(?![\w-])")
_KARTA = re.compile(r"(?<!\d)\d(?:[ -]?\d){12,18}(?!\d)")
_PESEL = re.compile(r"(?<!\d)\d{11}(?!\d)")
_TELEFON = re.compile(
    r"(?<![\d+])(?<!\d[ -])(?:(?:\(\+48\)|\+48|0048)[ -]?\d{3}[ -]?\d{3}[ -]?\d{3}"
    r"|\d{3}[ -]\d{3}[ -]\d{3})(?![ -]?\d)"
)

_WAGI_PESEL = (1, 3, 7, 9, 1, 3, 7, 9, 1, 3)


def _pesel_poprawny(cyfry: str) -> bool:
    suma = sum(int(c) * w for c, w in zip(cyfry, _WAGI_PESEL))
    return (10 - suma % 10) % 10 == int(cyfry[10])


def _luhn_poprawny(cyfry: str) -> bool:
    suma = 0
    for i, c in enumerate(reversed(cyfry)):
        n = int(c)
        if i % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        suma += n
    return suma % 10 == 0


def _iban_pl_poprawny(cyfry: str) -> bool:
    """Suma mod 97 dla polskiego IBAN-u zapisanego bez prefiksu PL (26 cyfr)."""
    return int(cyfry[2:] + "2521" + cyfry[:2]) % 97 == 1


def _tylko_cyfry(tekst: str) -> str:
    return re.sub(r"\D", "", tekst)


def maskuj_wrazliwe(tekst: str) -> tuple[str, dict[str, int]]:
    """Zwraca tekst z maskami i licznik masek per rodzaj (tylko te, które wystąpiły).

    Kolejność ma znaczenie: najpierw sekrety (klucz prywatny, klucz = wartość, znane kształty
    tokenów), potem dłuższe wzorce (e-mail, IBAN, karta), żeby krótsze (PESEL, telefon)
    nie rozcięły ich w połowie. Rzadkie spacje (twarde, cienkie) zamieniamy na zwykłe,
    żeby numery zapisane z nimi też zostały zamaskowane.
    """
    licznik: dict[str, int] = {}
    tekst = _DZIWNE_SPACJE.sub(" ", tekst)

    def podmien(wzor: re.Pattern, nazwa: str, maska: str,
                warunek: Callable[[str], bool] | None = None) -> None:
        nonlocal tekst

        def zamien(m: re.Match) -> str:
            if warunek and not warunek(_tylko_cyfry(m.group())):
                return m.group()
            licznik[nazwa] = licznik.get(nazwa, 0) + 1
            return maska

        tekst = wzor.sub(zamien, tekst)

    def wartosc_sekretu(m: re.Match) -> str:
        wartosc = m.group("v")
        goly = wartosc.strip("\"'")
        if goly in ("[SEKRET]", "[KLUCZ]") or goly.lower() in _NIE_SEKRET:
            return m.group()  # już zamaskowane albo to nie wartość (None, True, str)
        licznik["sekret"] = licznik.get("sekret", 0) + 1
        return m.group("k") + "[SEKRET]"

    def wartosc_linii(m: re.Match) -> str:
        # Mała litera i same litery ("token = tokenizer") to prawie na pewno nazwa zmiennej;
        # w pliku .env (NAZWA wielkimi literami) maskujemy każdą wartość.
        nazwa = m.group("k").split("=")[0].strip().split()[-1]
        if not nazwa.isupper() and m.group("v").isalpha():
            return m.group()
        return wartosc_sekretu(m)

    def haslo_w_url(m: re.Match) -> str:
        licznik["sekret"] = licznik.get("sekret", 0) + 1
        return m.group("k") + "[SEKRET]"

    podmien(_PEM, "klucz", "[KLUCZ]")
    tekst = _HASLO_W_URL.sub(haslo_w_url, tekst)
    tekst = _SEKRET_ROWNA_SIE_CYTAT.sub(wartosc_sekretu, tekst)
    tekst = _SEKRET_ROWNA_SIE_LINIA.sub(wartosc_linii, tekst)
    tekst = _SEKRET_DWUKROPEK_CYTAT.sub(wartosc_sekretu, tekst)
    tekst = _SEKRET_DWUKROPEK_LINIA.sub(wartosc_sekretu, tekst)
    podmien(_BEARER, "sekret", "Bearer [SEKRET]")
    podmien(_KSZTALTY_TOKENOW, "sekret", "[SEKRET]")
    podmien(_EMAIL, "email", "[EMAIL]")
    podmien(_IBAN, "iban", "[IBAN]")
    podmien(_IBAN_BEZ_PREFIKSU, "iban", "[IBAN]", _iban_pl_poprawny)
    podmien(_KARTA, "karta", "[KARTA]", _luhn_poprawny)
    podmien(_PESEL, "pesel", "[PESEL]", _pesel_poprawny)
    podmien(_TELEFON, "telefon", "[TELEFON]")
    return tekst, licznik
