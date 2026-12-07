"""Embeddingi: zamiana tekstu na wektory, żeby szukać po znaczeniu (podobieństwo cosinusowe)."""
import hashlib
import re
from typing import Literal, Protocol

import numpy as np

Rodzaj = Literal["zapytanie", "dokument"]

_OGONKI = str.maketrans("ąćęłńóśźż", "acelnoszz")
_SLOWO = re.compile(r"\w+")
_PREFIKS = 5  # "samochód", "samochody" i "samochodem" dają ten sam token "samoc"


class Embedder(Protocol):
    nazwa: str
    wymiar: int

    def zakoduj(self, teksty: list[str], rodzaj: Rodzaj) -> np.ndarray:
        """Macierz float32 (n, wymiar), wiersze znormalizowane L2."""
        ...


class EmbedderHash:
    """Worek słów haszowany do kubełków ze znakiem: deterministyczny, bez modelu."""

    def __init__(self, wymiar: int = 256) -> None:
        self.wymiar = wymiar
        self.nazwa = f"hash-{wymiar}"

    def _wektor(self, tekst: str) -> np.ndarray:
        wektor = np.zeros(self.wymiar, dtype=np.float32)
        for token in _SLOWO.findall(tekst.lower().translate(_OGONKI)):
            skrot = int.from_bytes(
                hashlib.blake2b(token[:_PREFIKS].encode(), digest_size=8).digest(), "big")
            wektor[skrot % self.wymiar] += 1.0 if (skrot >> 40) & 1 else -1.0
        norma = np.linalg.norm(wektor)
        return wektor / norma if norma else wektor

    def zakoduj(self, teksty: list[str], rodzaj: Rodzaj) -> np.ndarray:
        if not teksty:
            return np.zeros((0, self.wymiar), dtype=np.float32)
        return np.stack([self._wektor(t) for t in teksty]).astype(np.float32)


class EmbedderST:
    """Model sentence-transformers (np. multilingual-e5); ładowany dopiero przy użyciu."""

    def __init__(self, model: str) -> None:
        self.nazwa = model
        self._nazwa_modelu = model
        self._model = None

    def _zaladuj(self):
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer
            except ImportError as blad:
                raise RuntimeError(
                    "Brak biblioteki sentence-transformers. Zainstaluj: uv sync --extra ml"
                ) from blad
            self._model = SentenceTransformer(self._nazwa_modelu)
        return self._model

    @property
    def wymiar(self) -> int:
        return int(self._zaladuj().get_sentence_embedding_dimension())

    def zakoduj(self, teksty: list[str], rodzaj: Rodzaj) -> np.ndarray:
        model = self._zaladuj()
        if not teksty:
            return np.zeros((0, self.wymiar), dtype=np.float32)
        if "e5" in self._nazwa_modelu.lower():
            prefiks = "query: " if rodzaj == "zapytanie" else "passage: "
            teksty = [prefiks + t for t in teksty]
        wynik = model.encode(teksty, normalize_embeddings=True)
        return np.asarray(wynik, dtype=np.float32).reshape(len(teksty), -1)
