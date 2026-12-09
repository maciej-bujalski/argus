import pytest

from argus.wiedza.filtr import maskuj_wrazliwe

PESEL_OK = "44051401359"  # poprawna suma kontrolna
PESEL_ZLY = "44051401358"
IBAN = "PL61109010140000071219812874"
KARTA = "4539 1488 0343 6467"  # poprawny Luhn


def test_pesel_poprawny_maskowany():
    tekst, _ = maskuj_wrazliwe(f"PESEL {PESEL_OK} koniec")
    assert tekst == "PESEL [PESEL] koniec"


def test_pesel_bledna_suma_zostaje():
    tekst, licznik = maskuj_wrazliwe(f"numer {PESEL_ZLY}")
    assert PESEL_ZLY in tekst
    assert licznik.get("pesel", 0) == 0


def test_iban_ze_spacjami():
    tekst, _ = maskuj_wrazliwe("konto PL61 1090 1014 0000 0712 1981 2874 ok")
    assert tekst == "konto [IBAN] ok"
    tekst, _ = maskuj_wrazliwe(f"konto {IBAN}")
    assert tekst == "konto [IBAN]"


def test_karta_luhn():
    tekst, _ = maskuj_wrazliwe(f"karta {KARTA} ważna")
    assert tekst == "karta [KARTA] ważna"
    tekst, _ = maskuj_wrazliwe("karta 4539 1488 0343 6468")
    assert "[KARTA]" not in tekst


def test_email_i_telefon():
    tekst, _ = maskuj_wrazliwe("pisz: jan.kowalski@firma.pl lub +48 600 123 456")
    assert tekst == "pisz: [EMAIL] lub [TELEFON]"
    tekst, _ = maskuj_wrazliwe("tel +48600123456")
    assert tekst == "tel [TELEFON]"
    tekst, _ = maskuj_wrazliwe("tel 600-123-456")
    assert tekst == "tel [TELEFON]"


def test_liczby_zwykle_zostaja():
    wejscie = f"rok 2026, kwota 12 500 zł, id {PESEL_ZLY}, 600123456"
    tekst, licznik = maskuj_wrazliwe(wejscie)
    assert tekst == wejscie
    assert sum(licznik.values()) == 0


def test_licznik_masek():
    wejscie = (
        f"{PESEL_OK}, {IBAN}, {KARTA}, a@b.pl, c@d.pl, +48 600 123 456, "
        f"{PESEL_OK}"
    )
    tekst, licznik = maskuj_wrazliwe(wejscie)
    assert tekst == "[PESEL], [IBAN], [KARTA], [EMAIL], [EMAIL], [TELEFON], [PESEL]"
    assert licznik == {"pesel": 2, "iban": 1, "karta": 1, "email": 2, "telefon": 1}


def test_licznik_tylko_wystapienia():
    _, licznik = maskuj_wrazliwe("nic tu nie ma")
    assert licznik == {}


def test_iban_male_litery_i_bez_prefiksu():
    assert maskuj_wrazliwe("konto pl61109010140000071219812874")[0] == "konto [IBAN]"
    assert maskuj_wrazliwe("konto 61 1090 1014 0000 0712 1981 2874 ok")[0] == "konto [IBAN] ok"
    assert maskuj_wrazliwe("konto 61109010140000071219812874")[0] == "konto [IBAN]"


def test_26_cyfr_bez_poprawnej_sumy_zostaje():
    wejscie = "id 61109010140000071219812875"
    tekst, licznik = maskuj_wrazliwe(wejscie)
    assert tekst == wejscie
    assert licznik == {}


def test_telefon_z_prefiksami():
    for w in ("(+48) 600 123 456", "0048 600 123 456", "+48 600-123-456"):
        assert maskuj_wrazliwe(f"tel {w} ok")[0] == "tel [TELEFON] ok"


def test_telefon_za_dlugi_zostaje():
    wejscie = "ciag 600 123 456 789"
    assert maskuj_wrazliwe(wejscie)[0] == wejscie


def test_email_z_plusem_i_subdomena():
    tekst, licznik = maskuj_wrazliwe("jan+tag@mail.firma.com.pl")
    assert tekst == "[EMAIL]"
    assert licznik == {"email": 1}


def test_pesel_w_dluzszym_ciagu_zostaje():
    wejscie = f"1{PESEL_OK}2"
    assert maskuj_wrazliwe(wejscie)[0] == wejscie


# --- sekrety w treści ---

def test_blok_klucza_prywatnego_pem():
    pem = ("-----BEGIN PRIVATE KEY-----\nMIIEvQIBADANBgkqhkiG9w0BAQEFAASC\nabcdEFGH1234\n"
           "-----END PRIVATE KEY-----")
    tekst, licznik = maskuj_wrazliwe(f'{{"private_key": "x"}}\nprzed\n{pem}\npo')
    assert "MIIEvQ" not in tekst and "BEGIN" not in tekst
    assert "przed\n[KLUCZ]\npo" in tekst
    assert licznik["klucz"] == 1


def test_pem_rsa_i_ucieta_koncowka():
    tekst, licznik = maskuj_wrazliwe("a\n-----BEGIN RSA PRIVATE KEY-----\nAAAA\nBBBB")
    assert tekst == "a\n[KLUCZ]"
    assert licznik["klucz"] == 1


def test_klucz_wartosc_zachowuje_klucz_i_maskuje_wartosc():
    tekst, licznik = maskuj_wrazliwe('API_KEY = "abc123xyz"\npassword: hunter2\nDB_PASSWD=tajne')
    assert tekst == 'API_KEY = [SEKRET]\npassword: [SEKRET]\nDB_PASSWD=[SEKRET]'
    assert licznik["sekret"] == 3


@pytest.mark.parametrize("wejscie, oczekiwane", [
    ('"hasło": "mojetajne"', '"hasło": [SEKRET]'),
    ("Hasło: tajne123", "Hasło: [SEKRET]"),
    ("secret_token = 'abc'", "secret_token = [SEKRET]"),
    ("access_key: AKIDEXAMPLE", "access_key: [SEKRET]"),
    ("  password: swiatlo  # komentarz", "  password: [SEKRET]  # komentarz"),
])
def test_klucz_wartosc_warianty(wejscie, oczekiwane):
    tekst, _ = maskuj_wrazliwe(wejscie)
    assert tekst == oczekiwane


@pytest.mark.parametrize("zdanie", [
    "Token to najmniejsza jednostka tekstu w przetwarzaniu języka naturalnego.",
    "Token: to jednostka tekstu, na którą model dzieli zdanie.",
    "Model ma limit 8192 tokenów, a max_tokens = 800 ogranicza odpowiedź.",
    "Zapomniałem hasła do routera, trzeba je zresetować.",
    "Sekret udanego sosu to dobry bulion.",
    "Zasada: password manager zamiast kartki.",
    "if token == inny: return",
])
def test_zwykla_proza_i_kod_nie_sa_maskowane(zdanie):
    tekst, licznik = maskuj_wrazliwe(zdanie)
    assert tekst == zdanie
    assert not licznik


@pytest.mark.parametrize("sekret", [
    "sk-proj-abcdEFGH1234567890abcdEFGH1234",
    "sk-ant-api03-abcdEFGH1234567890_abcdEFGH",
    "ghp_" + "a1B2c3D4e5" * 4,
    "github_pat_11ABCDEFG0abcdefghijkl_mnopqrstuvwxyz",
    "AKIAIOSFODNN7EXAMPLE",
    "xoxb-1234567890-abcdefghij",
    "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0In0.abc_DEF-123",
])
def test_znane_ksztalty_tokenow(sekret):
    tekst, licznik = maskuj_wrazliwe(f"wklejone {sekret} koniec")
    assert tekst == "wklejone [SEKRET] koniec"
    assert licznik["sekret"] == 1


def test_podobne_ale_krotkie_ciagi_zostaja():
    zdanie = "sk-learn, skrót sk-1 i AKIA to tylko napisy; eyJ to początek base64"
    tekst, licznik = maskuj_wrazliwe(zdanie)
    assert tekst == zdanie and not licznik


# --- IBAN z nietypowymi odstępami ---

@pytest.mark.parametrize("zapis", [
    "PL61 1090 1014 0000 0712 1981 2874",
    "PL61 1090 1014 0000 0712 1981 2874",
    "PL61 1090 1014 0000 0712 1981 2874",
    "PL61-1090-1014-0000-0712-1981-2874",
    "61-1090-1014-0000-0712-1981-2874",
    "61 1090 1014 0000 0712 1981 2874",
])
def test_iban_z_nbsp_cienka_spacja_i_myslnikami(zapis):
    tekst, licznik = maskuj_wrazliwe(f"konto {zapis} ok")
    assert tekst == "konto [IBAN] ok"
    assert licznik["iban"] == 1


# --- zwykly kod nie jest niszczony (N1) ---

@pytest.mark.parametrize("linia", [
    "password_field = form.cleaned_data['password']",
    "token = tokenizer(text)",
    "tokenizer = AutoTokenizer.from_pretrained(nazwa)",
    "token_count = len(ids)",
    "has_token = True",
    "self.token = None",
    "password = get_password()",
    "secret_santa = 'Ola'",
    "def f(token: str):",
    "    token: str",
    "token = None",
    "password = null",
])
def test_zwykly_kod_nie_jest_maskowany(linia):
    tekst, licznik = maskuj_wrazliwe(linia)
    assert tekst == linia
    assert not licznik


@pytest.mark.parametrize("wejscie, oczekiwane", [
    ('API_KEY="sk-abc"', 'API_KEY=[SEKRET]'),
    ("export DB_PASSWORD=Pa55word", "export DB_PASSWORD=[SEKRET]"),
    ("password: hunter2", "password: [SEKRET]"),
    ("SECRET_KEY=django-insecure-xyz\nDEBUG=True", "SECRET_KEY=[SEKRET]\nDEBUG=True"),
    ("sekret: moje123", "sekret: [SEKRET]"),
    ("GITHUB_TOKEN=abc", "GITHUB_TOKEN=[SEKRET]"),
    ("password = hunter2", "password = [SEKRET]"),
    ("DB_PASSWORD_KEY=abc", "DB_PASSWORD_KEY=[SEKRET]"),
])
def test_przypisania_sekretow_nadal_maskowane(wejscie, oczekiwane):
    tekst, _ = maskuj_wrazliwe(wejscie)
    assert tekst == oczekiwane


# --- kolejne ksztalty (N2) ---

def test_haslo_w_adresie_url():
    tekst, licznik = maskuj_wrazliwe("postgres://admin:Tajne123@db.example.pl:5432/baza")
    assert tekst == "postgres://admin:[SEKRET]@db.example.pl:5432/baza"
    assert licznik == {"sekret": 1}


def test_adres_bez_hasla_zostaje():
    zdanie = "zob. https://example.pl:8080/a i mail ala@example.pl"
    tekst, _ = maskuj_wrazliwe(zdanie)
    assert tekst.startswith("zob. https://example.pl:8080/a")


@pytest.mark.parametrize("sekret", [
    "Bearer abcdEFGH1234567890abcdEFGH.~+/-xyz",
    "AIza" + "a1B2c3D4e5" * 3 + "a1B2c",
    "glpat-" + "abcdEFGH1234567890ab",
    "hf_" + "aB3dE5gH7j" * 3 + "xy",
    "sk_live_" + "abcdEFGH1234567890abcd",
    "rk_test_" + "abcdEFGH1234567890abcd",
])
def test_kolejne_ksztalty_tokenow(sekret):
    tekst, licznik = maskuj_wrazliwe(f"nagłówek: {sekret} koniec")
    assert "[SEKRET]" in tekst and "abcdEFGH" not in tekst and "a1B2c3D4" not in tekst
    assert licznik["sekret"] == 1


def test_bearer_zachowuje_slowo():
    tekst, _ = maskuj_wrazliwe("Authorization: Bearer abcdEFGH1234567890abcdEFGH")
    assert tekst == "Authorization: Bearer [SEKRET]"


def test_zwykle_slowa_nie_sa_tokenami():
    zdanie = "Bearer to okaziciel, hf_ i glpat- to tylko przedrostki, sk_live bez reszty"
    assert maskuj_wrazliwe(zdanie) == (zdanie, {})


def test_wersja_filtra_to_liczba():
    from argus.wiedza.filtr import WERSJA_FILTRA

    assert isinstance(WERSJA_FILTRA, int) and WERSJA_FILTRA >= 2
