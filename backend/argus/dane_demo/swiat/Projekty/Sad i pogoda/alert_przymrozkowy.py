"""Alert przymrozkowy dla sadu: ocenia ryzyko i wysyła SMS-a, gdy trzeba.

Uruchamiany z crona codziennie o 15:30 na Raspberry Pi w domu.
"""
import json
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

import joblib
import pandas as pd

PROG_ALARMU = 0.60
PROG_OSTRZEZENIA = 0.35
MODEL = Path("model/przymrozki_xgb.joblib")
BAZA = Path("dane/czujniki.sqlite")
ADRESACI = json.loads(Path("konfiguracja/adresaci.json").read_text(encoding="utf-8"))


def ostatnie_pomiary(godzin: int = 6) -> pd.DataFrame:
    """Pomiary ze wszystkich czujników z ostatnich kilku godzin."""
    od = (datetime.now() - timedelta(hours=godzin)).isoformat()
    with sqlite3.connect(BAZA) as polaczenie:
        return pd.read_sql_query(
            "SELECT czujnik, czas, temperatura, wilgotnosc FROM pomiary WHERE czas >= ?",
            polaczenie, params=(od,))


def cechy_na_wieczor(pomiary: pd.DataFrame, prognoza: dict) -> pd.DataFrame:
    kotlina = pomiary[pomiary["czujnik"] == 4].sort_values("czas")
    return pd.DataFrame([{
        "prognoza_min": prognoza["temperatura_min"],
        "zachmurzenie": prognoza["zachmurzenie_proc"],
        "wiatr_ms": prognoza["wiatr_ms"],
        "temp_16": kotlina["temperatura"].iloc[-1],
        "spadek_3h": kotlina["temperatura"].iloc[0] - kotlina["temperatura"].iloc[-1],
        "wilgotnosc": kotlina["wilgotnosc"].iloc[-1],
    }])


def poziom(prawdopodobienstwo: float) -> str:
    if prawdopodobienstwo >= PROG_ALARMU:
        return "ALARM"
    if prawdopodobienstwo >= PROG_OSTRZEZENIA:
        return "ostrzezenie"
    return "spokojnie"


def wyslij_sms(numer: str, tresc: str) -> None:
    # W wersji produkcyjnej wywołanie bramki SMS; tutaj tylko zapis do logu.
    print(f"[{datetime.now():%Y-%m-%d %H:%M}] SMS do {numer}: {tresc}")


def main(prognoza: dict) -> None:
    model = joblib.load(MODEL)
    cechy = cechy_na_wieczor(ostatnie_pomiary(), prognoza)
    p = float(model.predict_proba(cechy)[0, 1])
    stopien = poziom(p)
    if stopien == "spokojnie":
        return
    tresc = f"{stopien}: prawdopodobienstwo przymrozku w nocy {p:.0%}. Najzimniej w kotlinie."
    for numer in ADRESACI:
        wyslij_sms(numer, tresc)
