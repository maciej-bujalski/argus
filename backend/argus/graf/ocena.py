"""Ocena wyciągania bytów na korpusie demo: precyzja, pełność i F1 trzech wariantów ekstrakcji.

Uruchomienie: uv run python -m argus.graf.ocena   (zapisuje docs/ocena_grafu.md)
"""
import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from argus.demo import ustawienia_demo
from argus.graf.frazy import _SLOWO, _klucz_slowa, nazwy, pojecia
from argus.graf.struktura import znajdz_narzedzia
from argus.wiedza.embeddingi import EmbedderHash
from argus.wiedza.indeks import Dokument, Indeks
from argus.wiedza.skaner import skanuj

ZBIOR = Path(__file__).parent.parent / "dane_demo" / "graf_oczekiwane.jsonl"
RAPORT = Path(__file__).parent.parent.parent.parent / "docs" / "ocena_grafu.md"
WARIANTY = ("slownik", "slownik+frazy", "slownik+frazy+skroty")
PRZYKLADY = 8  # tyle przykładów trafień i pomyłek pokazujemy w raporcie na dokument


@dataclass(frozen=True)
class Metryki:
    precyzja: float
    pelnosc: float
    f1: float


@dataclass(frozen=True)
class WynikDokumentu:
    plik: str
    metryki: Metryki
    trafione: tuple[str, ...]    # nazwy oczekiwane i znalezione
    chybione: tuple[str, ...]    # oczekiwane, ale nieznalezione
    nadmiarowe: tuple[str, ...]  # znalezione, ale nieoczekiwane (nazwy wg ekstraktora)


@dataclass(frozen=True)
class WynikWariantu:
    wariant: str
    dokumenty: tuple[WynikDokumentu, ...]

    def _srednia(self, pole: str) -> float:
        return sum(getattr(d.metryki, pole) for d in self.dokumenty) / len(self.dokumenty)

    @property
    def precyzja(self) -> float:
        return self._srednia("precyzja")

    @property
    def pelnosc(self) -> float:
        return self._srednia("pelnosc")

    @property
    def f1(self) -> float:
        return self._srednia("f1")


def metryki(przewidziane: set[str], oczekiwane: set[str]) -> Metryki:
    """Precyzja, pełność i F1 dla dwóch zbiorów kluczy; puste zbiory dają 0 (bez dzielenia przez zero)."""
    trafione = len(przewidziane & oczekiwane)
    precyzja = trafione / len(przewidziane) if przewidziane else 0.0
    pelnosc = trafione / len(oczekiwane) if oczekiwane else 0.0
    f1 = 2 * precyzja * pelnosc / (precyzja + pelnosc) if precyzja + pelnosc else 0.0
    return Metryki(precyzja, pelnosc, f1)


def klucz_bytu(nazwa: str) -> str:
    """Klucz porównania: małe litery, bez ogonków, rdzenie słów (jak klucze pojęć w grafie)."""
    return "-".join(_klucz_slowa(s) for s in _SLOWO.findall(nazwa.lower()))


def wczytaj_zbior(sciezka: Path = ZBIOR) -> dict[str, list[str]]:
    wiersze = (json.loads(l) for l in sciezka.read_text(encoding="utf-8").splitlines() if l.strip())
    return {w["plik"]: w["byty"] for w in wiersze}


def _przewidziane(dokumenty: list[Dokument]) -> dict[str, dict[str, dict[str, str]]]:
    """wariant -> wzgledna -> {klucz: nazwa}; każdy kolejny wariant dokłada źródło do poprzedniego."""
    po_pojeciach = pojecia(dokumenty)
    po_skrotach = nazwy(dokumenty)
    wynik: dict[str, dict[str, dict[str, str]]] = {w: {} for w in WARIANTY}
    for d in dokumenty:
        narzedzia = {klucz_bytu(n): n for n in znajdz_narzedzia(d.tekst)}
        frazy = {klucz: nazwa for klucz, nazwa, _ in po_pojeciach.get(d.wzgledna, [])}
        skroty = {klucz_bytu(nazwa): nazwa for _, nazwa in po_skrotach.get(d.wzgledna, [])}
        wynik["slownik"][d.wzgledna] = narzedzia
        wynik["slownik+frazy"][d.wzgledna] = {**frazy, **narzedzia}
        wynik["slownik+frazy+skroty"][d.wzgledna] = {**skroty, **frazy, **narzedzia}
    return wynik


def ocen(dokumenty: list[Dokument], zbior: dict[str, list[str]]) -> list[WynikWariantu]:
    istnieja = {d.wzgledna for d in dokumenty}
    brak = [p for p in zbior if p not in istnieja]
    if brak:
        raise ValueError(f"Zbiór wskazuje pliki spoza indeksu: {', '.join(brak)}")
    przewidziane = _przewidziane(dokumenty)
    wyniki = []
    for wariant in WARIANTY:
        wiersze = []
        for plik, oczekiwane in zbior.items():
            znalezione = przewidziane[wariant][plik]
            oczekiwane_klucze = {klucz_bytu(o): o for o in oczekiwane}
            wiersze.append(WynikDokumentu(
                plik, metryki(set(znalezione), set(oczekiwane_klucze)),
                tuple(n for k, n in oczekiwane_klucze.items() if k in znalezione),
                tuple(n for k, n in oczekiwane_klucze.items() if k not in znalezione),
                tuple(n for k, n in znalezione.items() if k not in oczekiwane_klucze)))
        wyniki.append(WynikWariantu(wariant, tuple(wiersze)))
    return wyniki


# --- raport ---

def _pr(x: float) -> str:
    return f"{x:.3f}".replace(".", ",")


def _lista(nazwy_: tuple[str, ...]) -> str:
    if not nazwy_:
        return "brak"
    skrocona = ", ".join(nazwy_[:PRZYKLADY])
    return skrocona + (f" (+{len(nazwy_) - PRZYKLADY})" if len(nazwy_) > PRZYKLADY else "")


def _wniosek(wyniki: list[WynikWariantu]) -> str:
    podstawa, pelny = wyniki[0], wyniki[-1]
    najlepszy = max(wyniki, key=lambda w: w.f1)
    zmiana = "wzrosło" if pelny.f1 > podstawa.f1 else "nie wzrosło"
    zdanie = (f"Średnie F1 {zmiana} z {_pr(podstawa.f1)} (sam słownik) do {_pr(pelny.f1)} (pełny wariant); "
              f"pełność wzrosła z {_pr(podstawa.pelnosc)} do {_pr(pelny.pelnosc)}, a precyzja zmieniła się "
              f"z {_pr(podstawa.precyzja)} na {_pr(pelny.precyzja)}.")
    posredni = wyniki[1]
    if posredni.f1 < podstawa.f1:
        zdanie += (f" Same frazy bez skrótów obniżyły F1 do {_pr(posredni.f1)}: pojęcia podniosły pełność "
                   f"({_pr(posredni.pelnosc)}), ale kosztem precyzji ({_pr(posredni.precyzja)}).")
    if najlepszy is not pelny:
        zdanie += f" Najwyższe F1 ma wariant `{najlepszy.wariant}` ({_pr(najlepszy.f1)})."
    return zdanie


def zloz_raport(wyniki: list[WynikWariantu], dzien: date | None = None) -> str:
    dzien = dzien or date.today()
    pelny = wyniki[-1]
    oczekiwane = sum(len(d.trafione) + len(d.chybione) for d in pelny.dokumenty)
    wiersze = [
        "# Ocena wyciągania bytów", "",
        f"Data: {dzien.isoformat()}. Wygenerowano poleceniem `python -m argus.graf.ocena`. "
        f"Zbiór: {len(pelny.dokumenty)} dokumentów demo, {oczekiwane} oczekiwanych bytów "
        "(`graf_oczekiwane.jsonl`).", "",
        "**Jak powstał zbiór.** Listy oczekiwanych bytów (narzędzia, kluczowe pojęcia, skróty i nazwy własne) "
        "spisałem z lektury dokumentów przed uruchomieniem ekstrakcji i nie poprawiałem ich po poznaniu "
        "wyników. Dopasowanie: równość po normalizacji (małe litery, bez ogonków, rdzenie słów, więc "
        "\"prognoza popytu\" i \"prognozie popytu\" to ten sam byt). Pojęcie zgodne z oczekiwanym liczy się "
        "tylko wtedy, gdy wyszło dokładnie w tej formie; nie ma punktów za częściowe trafienia.", "",
        "## Warianty", "",
        "Precyzja = trafione / znalezione, pełność = trafione / oczekiwane, F1 = średnia harmoniczna. "
        "Liczone osobno dla każdego dokumentu i uśrednione (każdy dokument waży tyle samo).", "",
        "| Wariant | Precyzja | Pełność | F1 |", "|---|---|---|---|"]
    for w in wyniki:
        wiersze.append(f"| {w.wariant} | {_pr(w.precyzja)} | {_pr(w.pelnosc)} | {_pr(w.f1)} |")
    wiersze += ["", _wniosek(wyniki), "", "## Metryki na dokument (F1)", "",
                "| Dokument | " + " | ".join(WARIANTY) + " | Oczekiwanych |",
                "|---|" + "---|" * (len(WARIANTY) + 1)]
    for i, d in enumerate(pelny.dokumenty):
        f1 = " | ".join(_pr(w.dokumenty[i].metryki.f1) for w in wyniki)
        wiersze.append(f"| {d.plik} | {f1} | {len(d.trafione) + len(d.chybione)} |")
    wiersze += ["", f"## Przykłady (wariant `{pelny.wariant}`)", ""]
    for d in pelny.dokumenty:
        wiersze += [f"### {d.plik}", "",
                    f"- Trafione: {_lista(d.trafione)}",
                    f"- Chybione (oczekiwane, nieznalezione): {_lista(d.chybione)}",
                    f"- Nadmiarowe (znalezione, nieoczekiwane): {_lista(d.nadmiarowe)}", ""]
    return "\n".join(wiersze).rstrip("\n") + "\n"


def uruchom(plik_raportu: Path = RAPORT) -> list[WynikWariantu]:
    indeks = Indeks(":memory:")
    indeks.zindeksuj(skanuj(ustawienia_demo()), EmbedderHash())
    wyniki = ocen(indeks.dokumenty(), wczytaj_zbior())
    plik_raportu.parent.mkdir(parents=True, exist_ok=True)
    plik_raportu.write_text(zloz_raport(wyniki), encoding="utf-8")
    for w in wyniki:
        print(f"{w.wariant}: precyzja {w.precyzja:.3f}, pełność {w.pelnosc:.3f}, F1 {w.f1:.3f}")
    print(f"zapisano {plik_raportu}")
    return wyniki


if __name__ == "__main__":
    uruchom()
