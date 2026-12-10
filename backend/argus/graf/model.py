"""Model grafu: byty, relacje i deterministyczny zapis do JSON."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Byt:
    id: str
    nazwa: str
    rodzaj: str  # grupa | dokument | narzedzie | pojecie | nazwa
    obszar: str
    waga: int


@dataclass(frozen=True)
class Relacja:
    od: str
    do: str
    rodzaj: str  # zawiera | odwoluje_sie | uzywa | wspomina | podobny | wspolwystepuje
    waga: float = 1.0


@dataclass(frozen=True)
class Graf:
    byty: tuple[Byt, ...]
    relacje: tuple[Relacja, ...]
    pominiete_byty: int = 0

    def do_json(self) -> dict:
        """Byty po id, relacje po (rodzaj, od, do): ten sam graf zawsze daje identyczny JSON."""
        byty = sorted(self.byty, key=lambda b: b.id)
        relacje = sorted(self.relacje, key=lambda r: (r.rodzaj, r.od, r.do))
        return {
            "byty": [{"id": b.id, "nazwa": b.nazwa, "rodzaj": b.rodzaj, "obszar": b.obszar,
                      "waga": b.waga} for b in byty],
            "relacje": [{"od": r.od, "do": r.do, "rodzaj": r.rodzaj, "waga": r.waga} for r in relacje],
            "statystyki": {"byty": len(byty), "relacje": len(relacje),
                           "pominiete_byty": self.pominiete_byty},
        }
