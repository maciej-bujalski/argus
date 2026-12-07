import json

import docx
import pytest

from argus.wiedza.ekstrakcja import BladEkstrakcji, wyciagnij_tekst


def _minimalny_pdf(tekst: str) -> bytes:
    """Buduje poprawny jednostronicowy PDF z tekstem (z tablicą xref)."""
    strumien = f"BT /F1 12 Tf 20 100 Td ({tekst}) Tj ET".encode("latin-1")
    obiekty = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] "
        b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n" % len(strumien) + strumien + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    wynik = b"%PDF-1.4\n"
    offsety = []
    for i, obj in enumerate(obiekty, start=1):
        offsety.append(len(wynik))
        wynik += b"%d 0 obj\n" % i + obj + b"\nendobj\n"
    start_xref = len(wynik)
    wynik += b"xref\n0 %d\n0000000000 65535 f \n" % (len(obiekty) + 1)
    for o in offsety:
        wynik += b"%010d 00000 n \n" % o
    wynik += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(obiekty) + 1,
        start_xref,
    )
    return wynik


def test_md_i_txt(tmp_path):
    (tmp_path / "a.md").write_text("# Tytuł\nzażółć", encoding="utf-8")
    (tmp_path / "b.txt").write_text("zwykły tekst", encoding="utf-8")
    assert wyciagnij_tekst(tmp_path / "a.md") == "# Tytuł\nzażółć"
    assert wyciagnij_tekst(tmp_path / "b.txt") == "zwykły tekst"


def test_cp1250_fallback(tmp_path):
    p = tmp_path / "stary.txt"
    p.write_bytes("zażółć gęślą jaźń".encode("cp1250"))
    assert wyciagnij_tekst(p) == "zażółć gęślą jaźń"


def test_plik_binarny_to_blad(tmp_path):
    p = tmp_path / "bin.txt"
    p.write_bytes(b"abc\x00def")
    with pytest.raises(BladEkstrakcji, match="bin.txt"):
        wyciagnij_tekst(p)


def test_pdf(tmp_path):
    p = tmp_path / "probka.pdf"
    p.write_bytes(_minimalny_pdf("Witaj swiecie"))
    assert "Witaj swiecie" in wyciagnij_tekst(p)


def test_uszkodzony_pdf_to_blad(tmp_path):
    p = tmp_path / "zepsuty.pdf"
    p.write_bytes(b"to nie jest pdf")
    with pytest.raises(BladEkstrakcji, match="zepsuty.pdf"):
        wyciagnij_tekst(p)


def test_docx_naglowki_jako_markdown(tmp_path):
    d = docx.Document()
    d.add_heading("Tytuł", level=1)
    d.add_paragraph("Treść akapitu.")
    d.add_heading("Podrozdział", level=2)
    p = tmp_path / "x.docx"
    d.save(p)
    assert wyciagnij_tekst(p) == "# Tytuł\nTreść akapitu.\n## Podrozdział"


def test_ipynb(tmp_path):
    nb = {
        "cells": [
            {"cell_type": "markdown", "source": ["# Analiza\n", "opis"]},
            {"cell_type": "code", "source": "print(1)"},
            {"cell_type": "raw", "source": "pomijam"},
        ],
        "metadata": {},
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    p = tmp_path / "n.ipynb"
    p.write_text(json.dumps(nb), encoding="utf-8")
    tekst = wyciagnij_tekst(p)
    assert "# Analiza\nopis" in tekst
    assert "print(1)" in tekst
    assert "pomijam" not in tekst


def test_ipynb_kod_w_ogrodzeniu(tmp_path):
    nb = {"cells": [
        {"cell_type": "code", "source": ["# komentarz\n", "x = 1"]},
        {"cell_type": "code", "source": "```python\n# juz\n```"},
    ]}
    p = tmp_path / "k.ipynb"
    p.write_text(json.dumps(nb), encoding="utf-8")
    assert wyciagnij_tekst(p) == "```python\n# komentarz\nx = 1\n```\n\n```python\n# juz\n```"
