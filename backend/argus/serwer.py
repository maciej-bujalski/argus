"""Serwer ARGUS-a: udostępnia interfejs HUD i API rozmowy.

Uruchomienie: uv run python -m argus.serwer
"""

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, field_validator

from argus.mozg import BladMozgu, MozgClaude

STATYCZNE = Path(__file__).parent / "static"


class Wiadomosc(BaseModel):
    tekst: str

    @field_validator("tekst")
    @classmethod
    def niepusty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Pusta wiadomość.")
        return v.strip()


def utworz_aplikacje(mozg) -> FastAPI:
    app = FastAPI(title="A.R.G.U.S")

    @app.get("/")
    def interfejs():
        return FileResponse(STATYCZNE / "index.html")

    # Zwykła funkcja (nie async): FastAPI uruchomi ją w osobnym wątku,
    # więc czekanie na model nie blokuje serwera.
    @app.post("/api/rozmowa")
    def rozmowa(w: Wiadomosc):
        try:
            return {"odpowiedz": mozg.odpowiedz(w.tekst)}
        except BladMozgu as e:
            raise HTTPException(status_code=503, detail=str(e)) from e

    @app.post("/api/reset")
    def reset():
        mozg.reset()
        return {"status": "ok"}

    app.mount("/static", StaticFiles(directory=STATYCZNE), name="static")
    return app


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(utworz_aplikacje(MozgClaude()), host="127.0.0.1", port=8765)
