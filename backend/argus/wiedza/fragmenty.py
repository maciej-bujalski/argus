"""Podział tekstu na fragmenty do indeksu: po nagłówkach, akapitach i zdaniach, z zakładką."""
import re
from dataclasses import dataclass

_NAGLOWEK = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
_KONIEC_ZDANIA = re.compile(r"(?<=[.!?…])\s+")
_PUSTA_LINIA = re.compile(r"\n\s*\n")


@dataclass(frozen=True)
class Fragment:
    nr: int
    tekst: str
    naglowek: str


def _sekcje(tekst: str, naglowki: bool = True) -> list[tuple[str, list[str]]]:
    """Dzieli tekst na sekcje: (ścieżka nagłówków, lista akapitów; pierwszy to nagłówek)."""
    wynik: list[tuple[str, list[str]]] = []
    sciezka: list[tuple[int, str]] = []
    linie: list[str] = []
    biezaca = ""

    def zamknij() -> None:
        akapity = [a.strip() for a in _PUSTA_LINIA.split("\n".join(linie)) if a.strip()]
        if akapity:
            wynik.append((biezaca, akapity))

    w_kodzie = False
    for linia in tekst.splitlines():
        if linia.lstrip().startswith(("```", "~~~")):
            w_kodzie = not w_kodzie
        m = _NAGLOWEK.match(linia) if naglowki and not w_kodzie else None
        if m:
            zamknij()
            poziom = len(m.group(1))
            while sciezka and sciezka[-1][0] >= poziom:
                sciezka.pop()
            sciezka.append((poziom, m.group(2)))
            biezaca = " > ".join(t for _, t in sciezka)
            linie = [linia.strip()]
        else:
            linie.append(linia)
    zamknij()
    return wynik


def _tnij_slowa(tekst: str, rozmiar: int) -> list[str]:
    """Twardy podział: po słowach, a słowo dłuższe niż rozmiar po znakach."""
    kawalki: list[str] = []
    biezacy = ""
    for slowo in tekst.split():
        while len(slowo) > rozmiar:
            if biezacy:
                kawalki.append(biezacy)
                biezacy = ""
            kawalki.append(slowo[:rozmiar])
            slowo = slowo[rozmiar:]
        if not biezacy:
            biezacy = slowo
        elif len(biezacy) + 1 + len(slowo) <= rozmiar:
            biezacy += " " + slowo
        else:
            kawalki.append(biezacy)
            biezacy = slowo
    if biezacy:
        kawalki.append(biezacy)
    return kawalki


def _kawalki_akapitu(akapit: str, rozmiar: int) -> list[str]:
    """Akapit mieszczący się w rozmiarze zostaje; dłuższy idzie po zdaniach, a potem twardo."""
    if len(akapit) <= rozmiar:
        return [akapit]
    kawalki: list[str] = []
    biezacy = ""
    for zdanie in _KONIEC_ZDANIA.split(akapit):
        if len(zdanie) > rozmiar:
            if biezacy:
                kawalki.append(biezacy)
                biezacy = ""
            kawalki.extend(_tnij_slowa(zdanie, rozmiar))
        elif not biezacy:
            biezacy = zdanie
        elif len(biezacy) + 1 + len(zdanie) <= rozmiar:
            biezacy += " " + zdanie
        else:
            kawalki.append(biezacy)
            biezacy = zdanie
    if biezacy:
        kawalki.append(biezacy)
    return kawalki


def _koncowka(tekst: str, limit: int) -> str:
    """Ostatnie <= limit znaków, bez ucinania słowa na początku."""
    if limit <= 0 or not tekst:
        return ""
    if len(tekst) <= limit:
        return tekst.strip()
    ogon = tekst[-limit:]
    if not tekst[-limit - 1].isspace():
        # cięcie wypadło w środku słowa: odrzucamy jego początek
        m = re.search(r"\s", ogon)
        if not m:
            return ""
        ogon = ogon[m.start():]
    return ogon.strip()


def _sklej_sekcje(akapity: list[str], rozmiar: int, zakladka: int) -> list[str]:
    kawalki = [k for a in akapity for k in _kawalki_akapitu(a, rozmiar)]
    teksty: list[str] = []
    wlasny = ""
    zakl = ""
    for kawalek in kawalki + [""]:
        if wlasny and (not kawalek or len(wlasny) + 2 + len(kawalek) > rozmiar):
            teksty.append(f"{zakl} {wlasny}" if zakl else wlasny)
            # spacja po zakładce zajmuje 1 znak limitu
            zakl = _koncowka(teksty[-1], zakladka - 1)
            wlasny = ""
        if kawalek:
            wlasny = f"{wlasny}\n\n{kawalek}" if wlasny else kawalek
    return teksty


def podziel(
    tekst: str, rozmiar: int = 800, zakladka: int = 100, naglowki: bool = True
) -> list[Fragment]:
    """Dzieli tekst na fragmenty <= rozmiar (+ zakładka z poprzedniego fragmentu)."""
    if rozmiar <= 0 or rozmiar <= zakladka:
        raise ValueError("rozmiar musi byc dodatni i wiekszy niz zakladka")
    wynik: list[Fragment] = []
    for naglowek, akapity in _sekcje(tekst.replace("\r\n", "\n"), naglowki):
        for t in _sklej_sekcje(akapity, rozmiar, zakladka):
            wynik.append(Fragment(nr=len(wynik), tekst=t, naglowek=naglowek))
    return wynik
