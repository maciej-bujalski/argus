import shutil
import stat
import subprocess

import pytest

from argus.tls import nazwy_w_certyfikacie, przygotuj_certyfikaty

pytestmark = pytest.mark.skipif(shutil.which("openssl") is None, reason="brak openssl")


def tekst(plik) -> str:
    return subprocess.run(["openssl", "x509", "-in", str(plik), "-noout", "-text"],
                          capture_output=True, text=True, check=True).stdout


def test_tworzy_wlasny_urzad_i_certyfikat_serwera_z_adresami(tmp_path):
    c = przygotuj_certyfikaty(tmp_path, ("192.168.1.20", "mac.local"))
    serwer = tekst(c.certyfikat)
    assert "IP Address:192.168.1.20" in serwer
    assert "DNS:mac.local" in serwer and "DNS:localhost" in serwer
    assert "TLS Web Server Authentication" in serwer
    assert "CA:TRUE" in tekst(c.urzad)
    # certyfikat serwera podpisany naszym urzędem
    wynik = subprocess.run(["openssl", "verify", "-CAfile", str(c.urzad), str(c.certyfikat)],
                           capture_output=True, text=True)
    assert wynik.returncode == 0, wynik.stderr


def test_klucze_prywatne_tylko_dla_wlasciciela(tmp_path):
    c = przygotuj_certyfikaty(tmp_path, ("192.168.1.20",))
    for plik in (c.klucz, tmp_path / "urzad.key"):
        assert stat.S_IMODE(plik.stat().st_mode) == 0o600


def test_ponowne_uruchomienie_nie_tworzy_certyfikatow_od_nowa(tmp_path):
    a = przygotuj_certyfikaty(tmp_path, ("192.168.1.20",))
    przed = (a.urzad.read_bytes(), a.certyfikat.read_bytes())
    b = przygotuj_certyfikaty(tmp_path, ("192.168.1.20",))
    assert (b.urzad.read_bytes(), b.certyfikat.read_bytes()) == przed


def test_nowy_adres_w_sieci_odnawia_certyfikat_serwera_ale_nie_urzad(tmp_path):
    # urząd zostaje, żeby nie instalować go na telefonie drugi raz
    a = przygotuj_certyfikaty(tmp_path, ("192.168.1.20",))
    urzad = a.urzad.read_bytes()
    b = przygotuj_certyfikaty(tmp_path, ("192.168.1.77",))
    assert b.urzad.read_bytes() == urzad
    assert "192.168.1.77" in nazwy_w_certyfikacie(b.certyfikat)
    assert "192.168.1.20" not in nazwy_w_certyfikacie(b.certyfikat)


def test_urzad_podpisze_tylko_adresy_domowe(tmp_path):
    # nawet gdyby klucz urzędu wyciekł, nie da się nim podrobić certyfikatu np. banku
    c = przygotuj_certyfikaty(tmp_path, ("192.168.1.20",))
    urzad = tekst(c.urzad)
    assert "Name Constraints" in urzad
    assert "DNS:local" in urzad and "IP:192.168.0.0/255.255.0.0" in urzad
