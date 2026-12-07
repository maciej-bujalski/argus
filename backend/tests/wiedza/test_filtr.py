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
