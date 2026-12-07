# Rowery miejskie: prognoza wypożyczeń

Projekt, w którym przewiduję liczbę wypożyczeń rowerów miejskich w każdej godzinie dla każdej stacji we Wrocławiu. Zaczęłam go jako ćwiczenie z szeregów czasowych, a skończyłam z działającym modelem, który myli się średnio o 11,4% (MAPE na zbiorze testowym).

## Dane

- 1,9 mln wypożyczeń z okresu od kwietnia 2022 do października 2024,
- 87 stacji, każda z identyfikatorem, nazwą i współrzędnymi,
- godzinowe dane pogodowe z publicznej stacji IMGW (temperatura, opad, wiatr, zachmurzenie),
- kalendarz: święta, ferie, dni wolne od zajęć na uczelniach.

Surowe pliki zostają poza repozytorium. W repo jest tylko próbka 5 000 wierszy, żeby testy działały u każdego.

## Struktura repozytorium

- `przygotowanie-danych.py`: czyszczenie i budowa cech (opóźnienia, średnie kroczące, cechy kalendarzowe),
- `analiza-stacji.md`: opis eksploracji, najbardziej obciążone stacje i rytm dnia,
- `wyniki-modeli.md`: porównanie czterech modeli, wykresy błędów i wnioski,
- `wplyw-pogody.md`: jak deszcz, wiatr i upał zmieniają popyt.

## Najważniejsze wyniki

1. Najlepszy model to LightGBM z cechami opóźnionymi o 1, 24 i 168 godzin. Osiąga MAPE 11,4%, a prosty punkt odniesienia (średnia dla godziny i dnia tygodnia) 24,8%.
2. Największy ruch ma stacja Plac Grunwaldzki, w sierpniu 2024 średnio 4 120 wypożyczeń miesięcznie.
3. Opad powyżej 1 mm na godzinę zmniejsza popyt o 62%, a wiatr powyżej 9 m/s o około 21%.

## Jak uruchomić

```
uv sync
uv run python przygotowanie-danych.py --wejscie dane/probka.csv
```

## Co dalej

Chcę dodać prognozę niedoborów: kiedy stacja zostanie bez rowerów, żeby operator mógł wcześniej przewieźć jednoślady. To wymaga danych o stanie stacji, których na razie nie mam. Wstępnie napisałam do operatora systemu z pytaniem o udostępnienie.
