"""Wyciąganie tekstu z plików (md, txt, kod, pdf, docx, ipynb)."""
import json
import re
from pathlib import Path


class BladEkstrakcji(Exception):
    """Nie udało się odczytać tekstu z pliku."""


def _czytaj_pdf(sciezka: Path) -> str:
    from pypdf import PdfReader

    strony = PdfReader(str(sciezka)).pages
    return "\n\n".join((s.extract_text() or "") for s in strony)


def _czytaj_docx(sciezka: Path) -> str:
    import docx

    linie = []
    for akapit in docx.Document(str(sciezka)).paragraphs:
        m = re.fullmatch(r"Heading (\d+)", akapit.style.name or "")
        linie.append(f"{'#' * int(m.group(1))} {akapit.text}" if m else akapit.text)
    return "\n".join(linie)


def _zrodlo(komorka: dict) -> str:
    zrodlo = komorka.get("source", "")
    return "".join(zrodlo) if isinstance(zrodlo, list) else zrodlo


def _czytaj_ipynb(sciezka: Path) -> str:
    nb = json.loads(sciezka.read_text(encoding="utf-8"))
    czesci = []
    for k in nb.get("cells", []):
        if k.get("cell_type") == "markdown":
            czesci.append(_zrodlo(k))
        elif k.get("cell_type") == "code":
            kod = _zrodlo(k)
            # ogrodzenie chroni komentarze `#` przed wzięciem za nagłówki
            czesci.append(kod if kod.lstrip().startswith(("```", "~~~")) else f"```python\n{kod}\n```")
    return "\n\n".join(czesci)


def _czytaj_tekst(sciezka: Path) -> str:
    dane = sciezka.read_bytes()
    if b"\x00" in dane[:8192]:
        raise BladEkstrakcji(f"{sciezka.name}: plik binarny")
    try:
        return dane.decode("utf-8")
    except UnicodeDecodeError:
        return dane.decode("cp1250")


def wyciagnij_tekst(sciezka: Path) -> str:
    """Zwraca tekst pliku; każdy błąd biblioteki zamienia na BladEkstrakcji."""
    czytniki = {".pdf": _czytaj_pdf, ".docx": _czytaj_docx, ".ipynb": _czytaj_ipynb}
    czytnik = czytniki.get(sciezka.suffix.lower(), _czytaj_tekst)
    try:
        return czytnik(sciezka)
    except BladEkstrakcji:
        raise
    except Exception as e:
        raise BladEkstrakcji(f"{sciezka.name}: {type(e).__name__}: {e}") from e
