"""Wspólne drobne funkcje na tekście polskim: ogonki, slugi, słowa i klucze słów (prefiks)."""
import re
from functools import lru_cache

from argus.wiedza.szukaj import PREFIKS

OGONKI = str.maketrans("ąćęłńóśźż", "acelnoszz")
SLOWO = re.compile(r"[a-ząćęłńóśźż0-9]+")


def slug(nazwa: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", nazwa.lower().translate(OGONKI)).strip("-") or "wezel"


@lru_cache(maxsize=None)
def klucz_slowa(slowo: str) -> str:
    """Pierwsze PREFIKS liter bez ogonków: odmiany słowa dają ten sam klucz."""
    return slowo.translate(OGONKI)[:PREFIKS]
