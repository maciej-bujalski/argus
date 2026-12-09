"""Ocena jakości wyszukiwania na korpusie demo: recall@k, MRR i raport docs/ocena.md.

Uruchomienie: uv run python -m argus.wiedza.ocena [--embedder hash,e5-small,bge-m3] [--rozmiary 400,800,1200]
"""
import argparse
import json
import platform
import time
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from argus.demo import KORPUS_DEMO, ustawienia_demo
from argus.wiedza.embeddingi import Embedder, EmbedderHash, EmbedderST
from argus.wiedza.indeks import Indeks
from argus.wiedza.skaner import skanuj
from argus.wiedza.szukaj import PROG_WEKTOR, Tryb, Wyszukiwarka

PYTANIA = Path(__file__).parent.parent / "dane_demo" / "pytania.jsonl"
PYTANIA_KONTROLNE = Path(__file__).parent.parent / "dane_demo" / "pytania_kontrolne.jsonl"
RAPORT = Path(__file__).parent.parent.parent.parent / "docs" / "ocena.md"
TRYBY: tuple[Tryb, ...] = ("bm25", "wektor", "hybryda")
GLEBOKOSC = 30  # tyle fragmentów pobieramy, zanim zsumujemy je do plików
NAZWY_EMBEDDEROW = {
    "hash": "hash",
    "e5-small": "intfloat/multilingual-e5-small",
    "bge-m3": "BAAI/bge-m3",
}


@dataclass(frozen=True)
class Pytanie:
    tekst: str
    oczekiwane: list[str]
    rodzaj: str


@dataclass(frozen=True)
class WynikPytania:
    pytanie: str
    rodzaj: str
    oczekiwane: list[str]
    znalezione: list[str]    # pliki, bez powtórzeń, w kolejności trafności
    trafne_puste: bool       # czy `trafne` nic nie zwróciło


@dataclass(frozen=True)
class Metryki:
    liczba: int
    recall1: float
    recall3: float
    recall5: float
    mrr: float


@dataclass(frozen=True)
class WynikWariantu:
    embedder: str
    rozmiar: int
    tryb: str
    liczba_pytan: int
    recall1: float
    recall3: float
    recall5: float
    mrr: float
    spoza: float             # odsetek pytań spoza korpusu, dla których `trafne` zwróciło []
    odrzucone: float         # odsetek pytań z odpowiedzią, dla których `trafne` zwróciło []
    czas_indeksacji: float   # sekundy
    fragmenty: int
    pytania: list[WynikPytania]

    def metryki(self, rodzaj: str) -> Metryki:
        return _metryki([p for p in self.pytania if p.rodzaj == rodzaj])


def _bez_powtorzen(pliki: list[str]) -> list[str]:
    return list(dict.fromkeys(pliki))


def recall_at_k(znalezione: list[str], oczekiwane: list[str], k: int) -> float:
    """Odsetek oczekiwanych plików wśród k pierwszych (po deduplikacji plików)."""
    if not oczekiwane:
        raise ValueError("recall_at_k: lista `oczekiwane` nie może być pusta (pytania spoza korpusu pomijamy)")
    top = set(_bez_powtorzen(znalezione)[:k])
    return sum(1 for o in oczekiwane if o in top) / len(oczekiwane)


def mrr(znalezione: list[str], oczekiwane: list[str]) -> float:
    """1 / pozycja pierwszego trafnego pliku (po deduplikacji), 0 gdy brak."""
    for pozycja, plik in enumerate(_bez_powtorzen(znalezione), start=1):
        if plik in oczekiwane:
            return 1.0 / pozycja
    return 0.0


def wczytaj_pytania(sciezka: Path = PYTANIA) -> list[Pytanie]:
    wiersze = (json.loads(l) for l in sciezka.read_text(encoding="utf-8").splitlines() if l.strip())
    return [Pytanie(w["pytanie"], w["oczekiwane"], w["rodzaj"]) for w in wiersze]


def _srednia(wartosci: list[float]) -> float:
    return sum(wartosci) / len(wartosci) if wartosci else 0.0


def _metryki(wyniki: list[WynikPytania]) -> Metryki:
    z_odpowiedzia = [w for w in wyniki if w.oczekiwane]
    return Metryki(
        liczba=len(z_odpowiedzia),
        recall1=_srednia([recall_at_k(w.znalezione, w.oczekiwane, 1) for w in z_odpowiedzia]),
        recall3=_srednia([recall_at_k(w.znalezione, w.oczekiwane, 3) for w in z_odpowiedzia]),
        recall5=_srednia([recall_at_k(w.znalezione, w.oczekiwane, 5) for w in z_odpowiedzia]),
        mrr=_srednia([mrr(w.znalezione, w.oczekiwane) for w in z_odpowiedzia]),
    )


@dataclass
class _Zindeksowany:
    """Indeks korpusu dla jednego embeddera i rozmiaru; wspólny dla wszystkich trybów."""
    szukacz: Wyszukiwarka
    embedder: str
    rozmiar: int
    czas: float
    fragmenty: int


def zindeksuj_korpus(korpus: Path, embedder: Embedder, rozmiar: int) -> _Zindeksowany:
    ustawienia = ustawienia_demo()
    if korpus != KORPUS_DEMO:
        from argus.wiedza.ustawienia import FolderSwiata, Ustawienia
        ustawienia = Ustawienia(foldery=(FolderSwiata(korpus, "wiedza"),), wykluczenia=())
    pliki = list(skanuj(ustawienia))
    indeks = Indeks(":memory:")
    start = time.perf_counter()
    indeks.zindeksuj(pliki, embedder, rozmiar=rozmiar)
    czas = time.perf_counter() - start
    return _Zindeksowany(Wyszukiwarka(indeks, embedder), embedder.nazwa, rozmiar,
                         czas, indeks.liczba_fragmentow())


def _ocen_na_indeksie(pytania: list[Pytanie], z: _Zindeksowany, tryb: Tryb) -> WynikWariantu:
    wyniki = []
    for p in pytania:
        trafienia = z.szukacz.szukaj(p.tekst, k=GLEBOKOSC, tryb=tryb)
        pliki = _bez_powtorzen([t.wzgledna for t in trafienia])
        puste = not z.szukacz.trafne(p.tekst, k=5)
        wyniki.append(WynikPytania(p.tekst, p.rodzaj, p.oczekiwane, pliki, puste))
    m = _metryki(wyniki)
    spoza = [w for w in wyniki if not w.oczekiwane]
    z_odp = [w for w in wyniki if w.oczekiwane]
    return WynikWariantu(
        embedder=z.embedder, rozmiar=z.rozmiar, tryb=tryb, liczba_pytan=len(wyniki),
        recall1=m.recall1, recall3=m.recall3, recall5=m.recall5, mrr=m.mrr,
        spoza=_srednia([float(w.trafne_puste) for w in spoza]),
        odrzucone=_srednia([float(w.trafne_puste) for w in z_odp]),
        czas_indeksacji=z.czas, fragmenty=z.fragmenty, pytania=wyniki)


def ocen_wariant(pytania: list[Pytanie], korpus: Path, embedder: Embedder,
                 rozmiar: int, tryb: Tryb) -> WynikWariantu:
    """Indeksuje korpus w pamięci (`:memory:`) i liczy metryki dla jednego wariantu."""
    return _ocen_na_indeksie(pytania, zindeksuj_korpus(korpus, embedder, rozmiar), tryb)


# --- zbiór kontrolny ---

@dataclass(frozen=True)
class WynikKontrolny:
    embedder: str
    rozmiar: int
    liczba_spoza: int
    spoza: float        # odsetek pytań spoza korpusu, dla których `trafne` zwróciło []
    liczba_z_odp: int
    odrzucone: float    # odsetek pytań z odpowiedzią, dla których `trafne` zwróciło []


def ocen_kontrolne(pytania: list[Pytanie], z: _Zindeksowany) -> WynikKontrolny:
    """Zbiór kontrolny: pytania napisane po ustaleniu progów, nieużyte do ich doboru."""
    puste = [(p, not z.szukacz.trafne(p.tekst, k=5)) for p in pytania]
    spoza = [float(e) for p, e in puste if not p.oczekiwane]
    z_odp = [float(e) for p, e in puste if p.oczekiwane]
    return WynikKontrolny(z.embedder, z.rozmiar, len(spoza), _srednia(spoza),
                          len(z_odp), _srednia(z_odp))


# --- raport ---

def _pr(x: float) -> str:
    return f"{x:.3f}".replace(".", ",")


def _wiersz(w: WynikWariantu) -> str:
    return (f"| {w.embedder} | {w.rozmiar} | {w.tryb} | {_pr(w.recall1)} | {_pr(w.recall3)} | "
            f"{_pr(w.recall5)} | {_pr(w.mrr)} | {w.fragmenty} | "
            f"{str(round(w.czas_indeksacji, 1)).replace('.', ',')} |")


NAGLOWEK = ("| Embedder | Rozmiar | Tryb | recall@1 | recall@3 | recall@5 | MRR "
            "| Fragmenty | Indeksacja [s] |\n|---|---|---|---|---|---|---|---|---|")


def najlepszy(wyniki: list[WynikWariantu], embedder: str | None = None) -> WynikWariantu:
    kandydaci = [w for w in wyniki if embedder is None or w.embedder == embedder]
    return max(kandydaci, key=lambda w: (w.mrr, w.recall1, w.recall5))


def _tabela_rodzaju(wyniki: list[WynikWariantu], rodzaj: str, tytul: str, opis: str) -> list[str]:
    wiersze = [f"## {tytul}", "", opis, "",
               "| Embedder | Rozmiar | Tryb | Pytań | recall@1 | recall@3 | recall@5 | MRR |",
               "|---|---|---|---|---|---|---|---|"]
    for w in wyniki:
        m = w.metryki(rodzaj)
        wiersze.append(f"| {w.embedder} | {w.rozmiar} | {w.tryb} | {m.liczba} | {_pr(m.recall1)} | "
                       f"{_pr(m.recall3)} | {_pr(m.recall5)} | {_pr(m.mrr)} |")
    return wiersze + [""]


def _pierwsze_dla_indeksu(wyniki: list[WynikWariantu]) -> list[WynikWariantu]:
    """`trafne` nie zależy od trybu, więc spoza/odrzucone są takie same dla trzech trybów tego samego indeksu."""
    widziane: dict[tuple[str, int], WynikWariantu] = {}
    for w in wyniki:
        widziane.setdefault((w.embedder, w.rozmiar), w)
    return list(widziane.values())


def _ustawienie_aplikacji(wyniki: list[WynikWariantu], model: str, rozmiar: int, tryb: str) -> list[str]:
    """Sekcja z dokładną konfiguracją aplikacji i jej liczbami z tabel (ten sam rozmiar)."""
    wybrany = next((w for w in wyniki if (w.embedder, w.rozmiar, w.tryb) == (model, rozmiar, tryb)), None)
    inny = next((w for w in wyniki if (w.embedder, w.rozmiar, w.tryb) == (model, rozmiar, "hybryda")), None)
    wiersze = ["## Ustawienie aplikacji", ""]
    if wybrany is None:
        return wiersze + [f"Brak w tym uruchomieniu wariantu {model}, rozmiar {rozmiar}, tryb {tryb}.", ""]
    wiersze.append(f"Aplikacja używa modelu {model}, fragmentów po {rozmiar} znaków i rankingu `{tryb}` "
                   f"(dla modeli ze skalibrowanym progiem; pozostałe: `hybryda`).")
    wiersze.append(f"- Wszystkie pytania z odpowiedzią: MRR {_pr(wybrany.mrr)}, recall@1 {_pr(wybrany.recall1)}, "
                   f"recall@5 {_pr(wybrany.recall5)}.")
    wiersze.append(f"- Parafrazy: MRR {_pr(wybrany.metryki('parafraza').mrr)}.")
    wiersze.append(f"- Pytania dokładne: MRR {_pr(wybrany.metryki('dokladne').mrr)}.")
    if inny and inny is not wybrany:
        wiersze.append(f"Dla porównania hybryda (RRF) przy tym samym rozmiarze {rozmiar}: MRR {_pr(inny.mrr)}, "
                       f"parafrazy {_pr(inny.metryki('parafraza').mrr)}, pytania dokładne "
                       f"{_pr(inny.metryki('dokladne').mrr)}.")
        if inny.metryki("dokladne").mrr > wybrany.metryki("dokladne").mrr:
            wiersze.append(
                f"Decyzja: ranking `{tryb}` wybrano, bo jest lepszy na pytaniach sformułowanych innymi "
                f"słowami niż dokument (parafrazy: MRR {_pr(wybrany.metryki('parafraza').mrr)} wobec "
                f"{_pr(inny.metryki('parafraza').mrr)}), kosztem dokładnego brzmienia (pytania dokładne: "
                f"MRR {_pr(wybrany.metryki('dokladne').mrr)} wobec {_pr(inny.metryki('dokladne').mrr)}).")
    return wiersze + [""]


def _wniosek_kontrolny(wyniki: list[WynikWariantu], kontrolne: list[WynikKontrolny],
                       model: str, rozmiar: int) -> list[str]:
    """Zdanie porównujące zbiór kontrolny z kalibracyjnym; liczby z obliczeń, nie z tekstu."""
    k = next((k for k in kontrolne if (k.embedder, k.rozmiar) == (model, rozmiar)), None)
    w = next((w for w in wyniki if (w.embedder, w.rozmiar) == (model, rozmiar)), None)
    if k is None or w is None or w.spoza <= k.spoza:
        return []
    odrzuca = round(k.spoza * k.liczba_spoza)
    return [f"{model} odrzuca tylko {odrzuca} z {k.liczba_spoza} nowych pytań spoza ({_pr(k.spoza)}), "
            f"wobec {_pr(w.spoza)} na zbiorze kalibracyjnym: próg nie uogólnia się poza próbę. "
            "To znane ograniczenie etapu 2.", ""]


def zloz_raport(wyniki: list[WynikWariantu], pominiete: list[str], wersje: dict[str, str],
                dzien: date | None = None, kontrolne: list[WynikKontrolny] | None = None,
                model_aplikacji: str = "BAAI/bge-m3", rozmiar_aplikacji: int = 800) -> str:
    dzien = dzien or date.today()
    pytania = wyniki[0].pytania
    z_odp = [p for p in pytania if p.oczekiwane]
    wiersze = [
        "# Ocena jakości wyszukiwania", "",
        f"Data: {dzien.isoformat()}. Wygenerowano poleceniem `make ocena` "
        "(`python -m argus.wiedza.ocena`); wszystkie liczby policzone na tych samych "
        f"{len(pytania)} pytaniach ({len(z_odp)} z odpowiedzią, "
        f"{len(pytania) - len(z_odp)} spoza korpusu) i tym samym korpusie demo.", "",
        "## Wersje", "",
        *[f"- {k}: {v}" for k, v in wersje.items()], "",
        "## Wszystkie warianty", "",
        "recall@k i MRR liczone na plikach (fragmenty tego samego pliku zajmują jedną pozycję), "
        "tylko dla pytań z odpowiedzią. "
        "Dla embeddera `hash` tryby wektorowy i hybrydowy to tylko punkt odniesienia. "
        "Trzy tryby tego samego embeddera i rozmiaru korzystają z tego samego indeksu, więc fragmenty "
        "i czas indeksacji są w nich identyczne (ten sam indeks); czas pierwszego rozmiaru każdego "
        "modelu zawiera jego jednorazowe ładowanie.", "",
        NAGLOWEK, *[_wiersz(w) for w in wyniki], "",
    ]
    wiersze += _tabela_rodzaju(
        wyniki, "parafraza", "Parafrazy",
        "Pytania `parafraza` nie powtarzają słów z dokumentu, więc sprawdzają wyszukiwanie po znaczeniu.")
    wiersze += _tabela_rodzaju(
        wyniki, "dokladne", "Pytania dokładne",
        "Pytania `dokladne` powtarzają słowa z dokumentu, więc sprawdzają dopasowanie słowne.")
    wiersze += ["## Odrzucanie pytań spoza korpusu", "",
                "`spoza` = odsetek pytań spoza korpusu, dla których `trafne` zwróciło pustą listę (im więcej, "
                "tym lepiej). `odrzucone` = odsetek pytań z odpowiedzią, dla których `trafne` też zwróciło "
                "pustą listę (im mniej, tym lepiej). `trafne` nie zależy od trybu, dlatego tabela jest "
                "per embedder i rozmiar.", "",
                "**Kalibracja:** próg 0,47 dla bge-m3 wybrano na tych samych 40 pytaniach, na których "
                "liczona jest ta ocena (5 pytań spoza), z marginesem 0,46 (najwyższe podobieństwo pytania "
                "spoza) wobec 0,47. Liczby `spoza` poniżej są więc w próbie. Uczciwą miarą jest zbiór "
                "kontrolny niżej.", "",
                "| Embedder | Rozmiar | spoza | odrzucone |", "|---|---|---|---|"]
    for w in _pierwsze_dla_indeksu(wyniki):
        wiersze.append(f"| {w.embedder} | {w.rozmiar} | {_pr(w.spoza)} | {_pr(w.odrzucone)} |")
    wiersze.append("")
    if kontrolne:
        k0 = kontrolne[0]
        wiersze += ["## Zbiór kontrolny", "",
                    f"{k0.liczba_spoza} nowych pytań spoza korpusu i {k0.liczba_z_odp} pytań z odpowiedzią "
                    "(`pytania_kontrolne.jsonl`), dopisanych po ustaleniu progu i nieużywanych do jego doboru. "
                    "Progu nie zmieniano po poznaniu wyników. Część pytań spoza dotyczy tematów "
                    "bliskich korpusowi (inne miasta, inne systemy rowerowe, herbata, sad).", "",
                    "| Embedder | Rozmiar | spoza | odrzucone |", "|---|---|---|---|"]
        for k in kontrolne:
            wiersze.append(f"| {k.embedder} | {k.rozmiar} | {_pr(k.spoza)} ({round(k.spoza * k.liczba_spoza)}"
                           f"/{k.liczba_spoza}) | {_pr(k.odrzucone)} ({round(k.odrzucone * k.liczba_z_odp)}"
                           f"/{k.liczba_z_odp}) |")
        wiersze.append("")
        wiersze += _wniosek_kontrolny(wyniki, kontrolne, model_aplikacji, rozmiar_aplikacji)
    top = najlepszy(wyniki)
    wiersze += [f"## Pytania nietrafione przez najlepszy wariant", "",
                f"Najlepszy wariant wg MRR: {top.embedder}, rozmiar {top.rozmiar}, tryb {top.tryb} "
                f"(MRR {_pr(top.mrr)}). Pytania, dla których oczekiwany plik nie jest na pierwszym miejscu:", ""]
    chybione = [p for p in top.pytania if p.oczekiwane and mrr(p.znalezione, p.oczekiwane) < 1.0]
    if not chybione:
        wiersze.append("Brak: wszystkie pytania trafione na pierwszym miejscu.")
    for p in chybione:
        pozycja = next((i for i, f in enumerate(p.znalezione, 1) if f in p.oczekiwane), None)
        gdzie = f"pozycja {pozycja}" if pozycja else "poza listą"
        wiersze.append(f"- ({p.rodzaj}, {gdzie}) {p.pytanie} Oczekiwano: {', '.join(p.oczekiwane)}.")
    wiersze += _domyslny_model(wyniki)
    wiersze += [""] + _ustawienie_aplikacji(
        wyniki, model_aplikacji, rozmiar_aplikacji,
        "wektor" if model_aplikacji in PROG_WEKTOR else "hybryda")
    if pominiete:
        wiersze += ["", "## Pominięte", "", *[f"- {p}" for p in pominiete]]
    return "\n".join(wiersze) + "\n"


def _domyslny_model(wyniki: list[WynikWariantu]) -> list[str]:
    """Sekcja o wyborze domyślnego modelu: najlepszy prawdziwy model wg MRR (bez embeddera hash)."""
    prawdziwe = [w for w in wyniki if not w.embedder.startswith("hash")]
    if not prawdziwe:
        return []
    top = najlepszy(prawdziwe)
    hybryda = next((w for w in prawdziwe if (w.embedder, w.rozmiar, w.tryb) == (top.embedder, top.rozmiar, "hybryda")),
                   None)
    wiersze = ["", "## Domyślny model", "",
               f"Najlepszy prawdziwy model wg MRR: {top.embedder} (rozmiar {top.rozmiar}, tryb {top.tryb}, "
               f"MRR {_pr(top.mrr)}, recall@1 {_pr(top.recall1)}, recall@5 {_pr(top.recall5)})."]
    if hybryda and hybryda is not top:
        wiersze.append(f"Ten sam model w trybie hybrydowym (RRF) przy tym samym rozmiarze {top.rozmiar}: "
                       f"MRR {_pr(hybryda.mrr)}.")
    return wiersze


def _wersje(embedder_ids: list[str]) -> dict[str, str]:
    wersje = {"Python": platform.python_version()}
    try:
        import sentence_transformers
        wersje["sentence-transformers"] = sentence_transformers.__version__
    except ImportError:
        wersje["sentence-transformers"] = "niezainstalowana"
    wersje["modele"] = ", ".join(embedder_ids)
    return wersje


def _embedder(skrot: str) -> Embedder:
    return EmbedderHash() if skrot == "hash" else EmbedderST(NAZWY_EMBEDDEROW[skrot])


def uruchom(embeddery: list[str], rozmiary: list[int], plik_raportu: Path = RAPORT) -> list[WynikWariantu]:
    pytania = wczytaj_pytania()
    kontrolne_pytania = wczytaj_pytania(PYTANIA_KONTROLNE)
    kontrolne: list[WynikKontrolny] = []
    wyniki: list[WynikWariantu] = []
    pominiete: list[str] = []
    uzyte: list[str] = []
    for skrot in embeddery:
        emb = _embedder(skrot)
        for rozmiar in rozmiary:
            try:
                z = zindeksuj_korpus(KORPUS_DEMO, emb, rozmiar)
            except Exception as blad:  # brak sieci, pamięci, biblioteki
                pominiete.append(f"{skrot}, rozmiar {rozmiar}: {type(blad).__name__}: {blad}")
                print(f"pominięto {skrot} {rozmiar}: {blad}", flush=True)
                continue
            if emb.nazwa not in uzyte:
                uzyte.append(emb.nazwa)
            kontrolne.append(ocen_kontrolne(kontrolne_pytania, z))
            for tryb in TRYBY:
                wynik = _ocen_na_indeksie(pytania, z, tryb)
                wyniki.append(wynik)
                print(f"{emb.nazwa} {rozmiar} {tryb}: MRR {wynik.mrr:.3f}", flush=True)
    if not wyniki:
        raise SystemExit("Żaden wariant się nie uruchomił:\n" + "\n".join(pominiete))
    plik_raportu.parent.mkdir(parents=True, exist_ok=True)
    plik_raportu.write_text(zloz_raport(wyniki, pominiete, _wersje(uzyte), kontrolne=kontrolne), encoding="utf-8")
    print(f"zapisano {plik_raportu}")
    return wyniki


def main() -> None:
    parser = argparse.ArgumentParser(description="Ocena jakości wyszukiwania na korpusie demo")
    parser.add_argument("--embedder", default="hash,e5-small,bge-m3")
    parser.add_argument("--rozmiary", default="400,800,1200")
    parser.add_argument("--raport", type=Path, default=RAPORT)
    args = parser.parse_args()
    nieznane = [e for e in args.embedder.split(",") if e not in NAZWY_EMBEDDEROW]
    if nieznane:
        parser.error(f"nieznany embedder: {', '.join(nieznane)}")
    uruchom(args.embedder.split(","), [int(r) for r in args.rozmiary.split(",")], args.raport)


if __name__ == "__main__":
    main()
