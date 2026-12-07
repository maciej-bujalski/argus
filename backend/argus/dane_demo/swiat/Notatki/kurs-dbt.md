# dbt: notatki z kursu i pierwszego projektu

## Po co dbt

dbt odpowiada za literę T w ELT: transformacje pisze się jako zwykłe zapytania SELECT, a narzędzie zamienia je w tabele lub widoki w hurtowni i pilnuje kolejności wykonania. Zamiast skryptów uruchamianych ręcznie mam graf zależności zbudowany z funkcji `ref()`.

## Warstwy modeli

Przyjęłam układ z trzech warstw:

1. **staging** (`stg_`): jeden model na jedną tabelę źródłową, tylko zmiana nazw kolumn, typów i proste czyszczenie,
2. **intermediate** (`int_`): łączenia i logika biznesowa, na przykład doliczanie wartości zamówienia,
3. **marts** (`fct_`, `dim_`): tabele gotowe do raportów, w układzie faktów i wymiarów.

## Testy

Wbudowane testy to `unique`, `not_null`, `accepted_values` i `relationships`. W projekcie sklepu dodałam własny test: kwota zamówienia nie może być ujemna. Test wyłapał błąd w eksporcie, w którym zwroty pojawiały się jako osobne wiersze z kwotą ujemną. Naprawiłam to w warstwie staging.

## Materializacje

- `view`: tanie, ale liczone przy każdym zapytaniu,
- `table`: przebudowywana w całości, dobra dla małych danych,
- `incremental`: dopisuje tylko nowe wiersze, konieczna dla dużych faktów. Trzeba pamiętać o kluczu unikalnym i o tym, co zrobić z późno dotarłymi rekordami.

## Dokumentacja i snapshoty

Polecenie `dbt docs generate` buduje stronę z grafem zależności. Na rozmowie dobrze to pokazać: odbiorca widzi, skąd pochodzi każda kolumna. Snapshoty zapisują historię zmian wymiarów (na przykład zmiany ceny produktu), dzięki czemu można odtworzyć stan z przeszłości.

## Wnioski

Największą zaletą dbt jest dla mnie to, że logika siedzi w repozytorium i przechodzi przez przegląd kodu. Wadą jest czas: pełne przebudowanie mojego projektu z 14 modelami zajmuje 3 minuty na DuckDB, więc przy rozwoju używam wyboru `dbt run --select +fct_zamowienia`, który buduje tylko potrzebny fragment grafu.
