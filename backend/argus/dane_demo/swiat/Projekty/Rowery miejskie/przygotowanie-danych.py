"""Przygotowanie danych do modelu wypożyczeń rowerów miejskich.

Czyta surowy plik CSV z wypożyczeniami, liczy ruch godzinowy na stację
i buduje cechy: kalendarz, pogodę oraz opóźnienia.
"""
import argparse
from pathlib import Path

import pandas as pd

OPOZNIENIA_GODZIN = (1, 24, 168)  # godzina, doba, tydzień wcześniej
BRAKUJACE_DNI = pd.date_range("2023-03-14", "2023-03-17", freq="h")  # awaria po stronie operatora


def wczytaj_wypozyczenia(sciezka: Path) -> pd.DataFrame:
    df = pd.read_csv(sciezka, parse_dates=["czas_wypozyczenia"])
    df = df.dropna(subset=["id_stacji"])
    df["godzina"] = df["czas_wypozyczenia"].dt.floor("h")
    return df


def ruch_godzinowy(df: pd.DataFrame) -> pd.DataFrame:
    """Liczba wypożyczeń w każdej godzinie dla każdej stacji (także zerowa)."""
    ruch = df.groupby(["id_stacji", "godzina"]).size().rename("wypozyczenia").reset_index()
    pelna_os = pd.date_range(ruch["godzina"].min(), ruch["godzina"].max(), freq="h")
    pelna_os = pelna_os.difference(BRAKUJACE_DNI)
    indeks = pd.MultiIndex.from_product([ruch["id_stacji"].unique(), pelna_os],
                                        names=["id_stacji", "godzina"])
    return ruch.set_index(["id_stacji", "godzina"]).reindex(indeks, fill_value=0).reset_index()


def cechy_kalendarza(df: pd.DataFrame) -> pd.DataFrame:
    df["godzina_doby"] = df["godzina"].dt.hour
    df["dzien_tygodnia"] = df["godzina"].dt.dayofweek
    df["weekend"] = df["dzien_tygodnia"] >= 5
    df["miesiac"] = df["godzina"].dt.month
    return df


def cechy_opoznione(df: pd.DataFrame) -> pd.DataFrame:
    """Opóźnienia liczone osobno dla każdej stacji.

    Średnia krocząca jest przesunięta o godzinę, żeby model nie widział bieżącej wartości
    (to był błąd, który zawyżał wynik do 7% MAPE).
    """
    grupa = df.groupby("id_stacji")["wypozyczenia"]
    for h in OPOZNIENIA_GODZIN:
        df[f"opoznienie_{h}h"] = grupa.shift(h)
    df["srednia_24h"] = grupa.transform(lambda s: s.shift(1).rolling(24).mean())
    return df


def dolacz_pogode(df: pd.DataFrame, pogoda: pd.DataFrame) -> pd.DataFrame:
    pogoda = pogoda.assign(opad_6h=pogoda["opad_mm"].rolling(6, min_periods=1).sum())
    return df.merge(pogoda, on="godzina", how="left")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--wejscie", type=Path, required=True)
    parser.add_argument("--pogoda", type=Path, default=Path("dane/pogoda.csv"))
    parser.add_argument("--wyjscie", type=Path, default=Path("dane/cechy.parquet"))
    args = parser.parse_args()

    ruch = ruch_godzinowy(wczytaj_wypozyczenia(args.wejscie))
    ruch = cechy_opoznione(cechy_kalendarza(ruch))
    pogoda = pd.read_csv(args.pogoda, parse_dates=["godzina"])
    cechy = dolacz_pogode(ruch, pogoda).dropna(subset=["opoznienie_168h"])
    cechy.to_parquet(args.wyjscie)
    print(f"Zapisano {len(cechy)} wierszy do {args.wyjscie}")


if __name__ == "__main__":
    main()
