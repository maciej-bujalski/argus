"""Rozpoznawanie mowy na serwerze ARGUS-a.

Przeglądarka nagrywa mikrofon i wysyła surowe próbki (float32, 16 kHz, mono) na POST /api/rozpoznaj.
Trzy silniki:
- whisper: Whisper przez MLX na procesorze Apple (Mac), dźwięk nie wychodzi z komputera;
- faster-whisper: Whisper na zwykłym CPU (serwer w chmurze), dźwięk nie wychodzi z serwera;
- groq: Whisper w Groq (darmowy limit, Groq nie uczy na danych), tylko gdy ktoś świadomie go wybierze.
Modele lokalne ładują się raz (przy starcie w tle).
"""

import io
import json
import re
import secrets
import threading
import urllib.error
import urllib.request
import wave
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


class BladRozpoznawania(RuntimeError):
    """Usługa rozpoznawania (np. Groq) nie zadziałała; komunikat jest dla użytkownika."""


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


def cisza(probki: np.ndarray) -> bool:
    return len(probki) == 0 or float(np.sqrt(np.mean(probki**2))) < PROG_CISZY


def same_niepewne(segmenty: list[tuple[float, float]]) -> bool:
    """(no_speech_prob, avg_logprob) każdego segmentu; True, gdy żaden nie wygląda na mowę."""
    return bool(segmenty) and all(b > PROG_BRAKU_MOWY or p < PROG_PEWNOSCI for b, p in segmenty)


def rozgrzej_model(rozpoznawacz) -> None:
    """Krótki ton przez model, żeby pierwsze zdanie nie czekało na ładowanie."""
    t = np.arange(CZESTOTLIWOSC) / CZESTOTLIWOSC
    try:
        rozpoznawacz.rozpoznaj((0.1 * np.sin(2 * np.pi * 220 * t)).astype(np.float32))
    finally:
        rozpoznawacz.gotowy = True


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
        if cisza(probki):
            return ""
        with self._blokada:
            # bez initial_prompt: na szumie Whisper potrafi go po prostu powtórzyć
            wynik = self._funkcja()(probki, path_or_hf_repo=self.model, language="pl", condition_on_previous_text=False)
        segmenty = [s for s in wynik.get("segments") or [] if isinstance(s, dict)]
        if same_niepewne([(s.get("no_speech_prob", 0), s.get("avg_logprob", 0)) for s in segmenty]):
            return ""
        return oczysc_tekst(str(wynik.get("text", "")))

    def rozgrzej(self) -> None:
        """Ładuje model zawczasu (pierwsze zdanie nie czeka kilku sekund)."""
        rozgrzej_model(self)


def faster_whisper_niedostepny() -> str | None:
    try:
        import faster_whisper  # noqa: F401
    except ImportError:
        return "Brak biblioteki: uv sync --extra serwer"
    return None


class RozpoznawaczFasterWhisper:
    """Whisper na CPU serwera (CTranslate2, int8). Model `small` (~0,5 GB) mieści się w darmowej maszynie."""

    nazwa = "faster-whisper"

    def __init__(self, model: str = "small", transkrybuj: Callable[..., object] | None = None):
        self.model = model
        self._transkrybuj = transkrybuj
        self._blokada = threading.Lock()
        self.gotowy = transkrybuj is not None

    def _funkcja(self) -> Callable[..., object]:
        if self._transkrybuj is None:
            from faster_whisper import WhisperModel

            model = WhisperModel(self.model, device="cpu", compute_type="int8")

            def transkrybuj(probki, **kw):
                segmenty, _ = model.transcribe(probki, **kw)
                return segmenty

            self._transkrybuj = transkrybuj
        return self._transkrybuj

    def rozpoznaj(self, probki: np.ndarray) -> str:
        if cisza(probki):
            return ""
        with self._blokada:
            # segmenty to generator: rozpoznawanie dzieje się dopiero przy czytaniu, więc w blokadzie
            segmenty = list(self._funkcja()(probki, language="pl", condition_on_previous_text=False, vad_filter=True))
        if same_niepewne([(s.no_speech_prob, s.avg_logprob) for s in segmenty]):
            return ""
        return oczysc_tekst("".join(s.text for s in segmenty))

    def rozgrzej(self) -> None:
        rozgrzej_model(self)


def wav_z_probek(probki: np.ndarray) -> bytes:
    """WAV PCM 16 bit, 16 kHz, mono (format, który przyjmują usługi rozpoznawania)."""
    bufor = io.BytesIO()
    with wave.open(bufor, "wb") as plik:
        plik.setnchannels(1)
        plik.setsampwidth(2)
        plik.setframerate(CZESTOTLIWOSC)
        plik.writeframes((np.clip(probki, -1.0, 1.0) * 32767).astype("<i2").tobytes())
    return bufor.getvalue()


ADRES_GROQ = "https://api.groq.com/openai/v1/audio/transcriptions"


class RozpoznawaczGroq:
    """Whisper w Groq: szybki na słabym serwerze, ale nagranie wychodzi do Groq (który nie uczy na danych)."""

    nazwa = "groq"
    model = "whisper-large-v3-turbo"
    gotowy = True

    def __init__(self, klucz: str, wyslij: Callable[[bytes], dict] | None = None):
        self._klucz = klucz
        self._wyslij = wyslij or self._wyslij_do_groq

    @classmethod
    def formularz(cls, wav: bytes, granica: str | None = None) -> tuple[bytes, str]:
        granica = granica or secrets.token_hex(16)
        czesci = []
        for nazwa, wartosc in (("model", cls.model), ("language", "pl"), ("response_format", "json")):
            czesci.append(f'--{granica}\r\nContent-Disposition: form-data; name="{nazwa}"\r\n\r\n{wartosc}\r\n'.encode())
        czesci.append(
            f'--{granica}\r\nContent-Disposition: form-data; name="file"; filename="mowa.wav"\r\n'
            "Content-Type: audio/wav\r\n\r\n".encode() + wav + b"\r\n"
        )
        czesci.append(f"--{granica}--\r\n".encode())
        return b"".join(czesci), f"multipart/form-data; boundary={granica}"

    def _wyslij_do_groq(self, wav: bytes) -> dict:
        tresc, typ = self.formularz(wav)
        zapytanie = urllib.request.Request(
            ADRES_GROQ, data=tresc, headers={"Authorization": f"Bearer {self._klucz}", "Content-Type": typ}
        )
        try:
            with urllib.request.urlopen(zapytanie, timeout=30) as odpowiedz:
                return json.loads(odpowiedz.read())
        except urllib.error.HTTPError as blad:
            if blad.code == 429:
                raise BladRozpoznawania("Groq: wyczerpany darmowy limit rozpoznawania, spróbuj za chwilę.") from None
            if blad.code in (401, 403):
                raise BladRozpoznawania("Groq odrzucił klucz API (sprawdź klucze.json na serwerze).") from None
            raise BladRozpoznawania(f"Groq zwrócił błąd {blad.code}.") from None
        except (urllib.error.URLError, TimeoutError, ValueError):
            raise BladRozpoznawania("Groq nie odpowiada.") from None

    def rozpoznaj(self, probki: np.ndarray) -> str:
        if cisza(probki):
            return ""
        wynik = self._wyslij(wav_z_probek(probki))
        if not isinstance(wynik, dict):
            raise BladRozpoznawania("Groq zwrócił nieoczekiwaną odpowiedź.")
        return oczysc_tekst(str(wynik.get("text", "")))
