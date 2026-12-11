# ARGUS w Power BI

Raport o tym, jak używam ARGUS-a: ile pytań, który mózg odpowiada, jak szybko, ile zadań agent kończy
i co leży w świecie wiedzy.

> **Uwaga:** folder `dane/` zawiera wyłącznie **syntetyczne dane demo** (fikcyjna Ada Nowak, 90 dni użycia
> wygenerowane z ziarnem losowym). To nie jest prawdziwe użycie. Własne dane eksportujesz osobno (niżej)
> i nie trafiają do repozytorium.

## Tabele (model gwiazdy)

Pliki CSV: UTF-8 z BOM, separator `,`, kropka dziesiętna, daty `RRRR-MM-DD`, flagi 0/1.

| Tabela | Co zawiera |
|---|---|
| `wymiar_data` | jeden wiersz na dzień: rok, miesiąc (po polsku), dzień tygodnia, tydzień ISO, weekend |
| `wymiar_mozg` | mózgi (lokalny, router, ollama, claude, atrapa): etykieta, opis, czy działa lokalnie |
| `wymiar_narzedzie` | narzędzia agenta: etykieta, czy wymaga zgody |
| `wymiar_obszar` | obszary świata wiedzy i liczba plików |
| `fakt_pytania` | jedno pytanie: data, godzina, mózg, czas odpowiedzi (s), liczba źródeł, najlepszy wynik, trafienie, błąd, długości |
| `fakt_zadania` | jedno zadanie agenta: data, godzina, mózg, czas (s), wynik (`koniec` / `blad`), liczba kroków |
| `fakt_kroki` | kroki zadań: numer, narzędzie, status (`ok`, `odmowa`, `blad`) |
| `fakt_pliki` | jeden plik z indeksu: obszar, rozszerzenie, fragmenty, data modyfikacji, wiek w dniach (bez ścieżek) |

`trafienie` = 1, gdy pytanie miało co najmniej jedno źródło i nie zakończyło się błędem.

## Wczytanie

1. Power BI Desktop: **Pobierz dane → Tekst/CSV**, wybierz plik, **Załaduj**. Powtórz dla każdego z 8 plików.
   Albo jednym ruchem: **Pobierz dane → Folder** (`powerbi/dane`), potem **Przekształć** i rozwiń pliki po nazwie.
2. Sprawdź typy: kolumny `data` i `data_modyfikacji` jako Data, `czas_s` i `najlepszy_wynik` jako liczba dziesiętna.

## Relacje

Widok modelu, przeciągnij kolumny. Wszystkie relacje: wiele do jednego (`*:1`), kierunek filtra pojedynczy
(od wymiaru do faktu).

| Z (fakt) | Do (wymiar) |
|---|---|
| `fakt_pytania[data]` | `wymiar_data[data]` |
| `fakt_pytania[mozg]` | `wymiar_mozg[mozg]` |
| `fakt_zadania[data]` | `wymiar_data[data]` |
| `fakt_zadania[mozg]` | `wymiar_mozg[mozg]` |
| `fakt_kroki[zadanie_id]` | `fakt_zadania[id]` |
| `fakt_kroki[narzedzie]` | `wymiar_narzedzie[narzedzie]` |
| `fakt_pliki[obszar]` | `wymiar_obszar[obszar]` |
| `fakt_pliki[data_modyfikacji]` | `wymiar_data[data]` (opcjonalnie, nieaktywna relacja) |

W `wymiar_data` posortuj `miesiac_nazwa` po `miesiac` i `dzien_tygodnia` po `dzien_tygodnia_nr`.

## Miary (DAX)

```dax
Pytania = COUNTROWS(fakt_pytania)

Mediana czasu = MEDIAN(fakt_pytania[czas_s])

Trafienie % =
DIVIDE(
    SUM(fakt_pytania[trafienie]),
    COUNTROWS(FILTER(fakt_pytania, fakt_pytania[blad] = 0))
)

Błędy % = DIVIDE(SUM(fakt_pytania[blad]), [Pytania])

Zadania = COUNTROWS(fakt_zadania)

Zadania wykonane % =
DIVIDE(COUNTROWS(FILTER(fakt_zadania, fakt_zadania[wynik] = "koniec")), [Zadania])

Odmowy zgody = COUNTROWS(FILTER(fakt_kroki, fakt_kroki[status] = "odmowa"))

Pytania 7 dni =
CALCULATE([Pytania], DATESINPERIOD(wymiar_data[data], MAX(wymiar_data[data]), -7, DAY))
```

Uwaga do `Pytania 7 dni`: `wymiar_data` kończy się na dniu eksportu, więc 7 dni liczy się wstecz od eksportu.
Jeśli wolisz liczyć od ostatniego pytania, zamień `MAX(wymiar_data[data])` na `MAX(fakt_pytania[data])`.

## Proponowane strony raportu

1. **Użycie**: kafelki (Pytania, Mediana czasu, Trafienie %, Błędy %), słupki pytań dziennie lub tygodniowo,
   macierz dzień tygodnia x godzina (kiedy pytam).
2. **Mózgi**: mediana czasu i liczba pytań wg mózgu, trafienie % wg mózgu, rozkład czasu (przedziały) per mózg.
3. **Agent**: Zadania, Zadania wykonane %, kroki wg narzędzia, Odmowy zgody, liczba kroków na zadanie.
4. **Świat wiedzy**: pliki i fragmenty wg obszaru, rozszerzenia, wiek plików w przedziałach (do 30 dni,
   do roku, starsze).

## Własne dane

```
cd backend
uv run python -m argus.eksport                 # z ~/.argus/metryki.sqlite do ~/.argus/eksport
uv run python -m argus.eksport --cel D:\eksport   # inny katalog
```

Eksport leży poza repozytorium i zawiera prywatne dane o użyciu: nie commituj go. Pliki z indeksu zapisywane są
bez ścieżek (tylko obszar, rozszerzenie i liczby). Żeby odtworzyć dane demo: `uv run python -m argus.eksport --demo`
(wynik jest zawsze taki sam).
