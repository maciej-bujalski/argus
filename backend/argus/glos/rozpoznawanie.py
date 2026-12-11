"""Lokalne rozpoznawanie mowy: Whisper przez MLX na procesorze Apple, bez wysyłania dźwięku w sieć.

Przeglądarka nagrywa mikrofon i wysyła surowe próbki (float32, 16 kHz, mono) na POST /api/rozpoznaj.
Model ładuje się raz (przy starcie w tle), kolejne zdania trwają ułamek sekundy.
"""

import re
import threading
from collections.abc import Callable
from typing import Protocol

import numpy as np

CZESTOTLIWOSC = 16000
MAKS_SEKUND = 30
MODEL_WHISPER = "mlx-community/whisper-large-v3-turbo-q4"
PROG_CISZY = 0.004  # RMS poniżej: cisza albo szum, nie ma czego rozpoznawać
# Whisper na ciszy albo szumie potrafi „usłyszeć” zdania z napisów filmowych, na których był uczony
# (krótkie „Dziękuję” albo „Do zobaczenia” zostają: to normalne odpowiedzi; od reszty chroni pewność segmentów)
_HALUCYNACJE = re.compile(
    r"^(dzięk(uj[eę]|i) za (uwag[eę]|obejrzenie|oglądanie)|napisy\b.*|subtitles\b.*|\.+|…+|"
    r"to wszystko na dziś|zapraszam na kolejny odcinek)[.!…]*$",
    re.IGNORECASE,
)
PROG_BRAKU_MOWY = 0.6  # no_speech_prob segmentu powyżej: model sam uważa, że to nie mowa
PROG_PEWNOSCI = -1.0  # avg_logprob segmentu poniżej: zgadywanie


class BladNagrania(ValueError):
    """Nagranie z przeglądarki nie nadaje się do rozpoznania."""


class Rozpoznawacz(Protocol):
    nazwa: str
    model: str
    gotowy: bool

    def rozpoznaj(self, probki: np.ndarray) -> str: ...


def dekoduj_pcm(bajty: bytes) -> np.ndarray:
    if not bajty or len(bajty) % 4:
        raise BladNagrania("Puste albo uszkodzone nagranie.")
    if len(bajty) // 4 > CZESTOTLIWOSC * MAKS_SEKUND:
        raise BladNagrania(f"Nagranie jest za długie (max {MAKS_SEKUND} s).")
    probki = np.frombuffer(bajty, dtype="<f4").astype(np.float32)
    if not np.all(np.isfinite(probki)):
        raise BladNagrania("Uszkodzone nagranie.")
    return np.clip(probki, -1.0, 1.0)


def oczysc_tekst(tekst: str) -> str:
    tekst = tekst.strip()
    if not tekst or _HALUCYNACJE.match(tekst):
        return ""
    return tekst


def whisper_niedostepny(model: str = MODEL_WHISPER) -> str | None:
    """None, gdy biblioteka jest zainstalowana, a model pobrany; inaczej podpowiedź."""
    try:
        import mlx_whisper  # noqa: F401
        from huggingface_hub import try_to_load_from_cache
    except ImportError:
        return "Brak biblioteki: uv sync --extra glos"
    if not isinstance(try_to_load_from_cache(model, "config.json"), str):
        return f"Brak modelu {model} w cache (pobierze się przy pierwszym użyciu, ~0,5 GB)"
    return None


class RozpoznawaczWhisper:
    nazwa = "whisper"

    def __init__(self, model: str = MODEL_WHISPER, transkrybuj: Callable[..., dict] | None = None):
        self.model = model
        self._transkrybuj = transkrybuj
        self._blokada = threading.Lock()  # jedno rozpoznawanie naraz: model siedzi w pamięci GPU
        self.gotowy = transkrybuj is not None  # prawdziwy model: gotowy po rozgrzaniu

    def _funkcja(self) -> Callable[..., dict]:
        if self._transkrybuj is None:
            import mlx_whisper

            self._transkrybuj = mlx_whisper.transcribe
        return self._transkrybuj

    def rozpoznaj(self, probki: np.ndarray) -> str:
        if len(probki) == 0 or float(np.sqrt(np.mean(probki**2))) < PROG_CISZY:
            return ""
        with self._blokada:
            # bez initial_prompt: na szumie Whisper potrafi go po prostu powtórzyć
            wynik = self._funkcja()(probki, path_or_hf_repo=self.model, language="pl", condition_on_previous_text=False)
        segmenty = [s for s in wynik.get("segments") or [] if isinstance(s, dict)]
        if segmenty and all(s.get("no_speech_prob", 0) > PROG_BRAKU_MOWY or s.get("avg_logprob", 0) < PROG_PEWNOSCI
                            for s in segmenty):
            return ""
        return oczysc_tekst(str(wynik.get("text", "")))

    def rozgrzej(self) -> None:
        """Ładuje model zawczasu (pierwsze zdanie nie czeka kilku sekund)."""
        t = np.arange(CZESTOTLIWOSC) / CZESTOTLIWOSC
        try:
            self.rozpoznaj((0.1 * np.sin(2 * np.pi * 220 * t)).astype(np.float32))
        finally:
            self.gotowy = True
