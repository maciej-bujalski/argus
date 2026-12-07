# Kurs SQL zaawansowany: notatki

Kurs online, 6 tygodni, skończony w styczniu 2025. Poniżej to, co chcę zapamiętać na rozmowy kwalifikacyjne.

## Funkcje okna

Funkcja okna liczy wartość dla każdego wiersza na podstawie grupy wierszy, ale nie zwija wyniku jak `GROUP BY`. Składnia: `funkcja() OVER (PARTITION BY ... ORDER BY ...)`.

- `ROW_NUMBER()`: numeruje wiersze w grupie, przydatne do wybrania najnowszego rekordu klienta,
- `RANK()` i `DENSE_RANK()`: przy remisach pierwsza zostawia dziury w numeracji, druga nie,
- `LAG()` i `LEAD()`: wartość z poprzedniego lub następnego wiersza, idealne do zmiany względem poprzedniego miesiąca,
- `SUM() OVER (ORDER BY data)`: suma narastająca.

Pułapka: domyślna ramka okna z `ORDER BY` to `RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`, więc przy remisach w kluczu sortowania wiersze o tej samej wartości dostają tę samą sumę. Jeśli chcę sumę wiersz po wierszu, piszę jawnie `ROWS`.

## CTE i zapytania rekurencyjne

`WITH` poprawia czytelność: zamiast zagnieżdżonych podzapytań mam nazwane kroki. Rekurencyjne CTE przydaje się do hierarchii, na przykład struktury organizacyjnej albo kategorii produktów z podkategoriami. Zawsze trzeba dopisać warunek zakończenia, inaczej zapytanie zapętli się.

## Plany zapytań

`EXPLAIN` pokazuje, czy baza używa indeksu. Najczęstsze powody wolnych zapytań, które zapamiętałam:

1. funkcja na kolumnie w `WHERE` (na przykład `YEAR(data) = 2024`) uniemożliwia użycie indeksu, lepiej `data >= '2024-01-01' AND data < '2025-01-01'`,
2. `SELECT *` przy szerokich tabelach,
3. `JOIN` po kolumnach bez indeksu,
4. `NOT IN` z podzapytaniem zwracającym NULL daje zaskakujące wyniki, bezpieczniej `NOT EXISTS`.

## Zadanie na zaliczenie

Policzyć retencję miesięczną klientów sklepu: dla każdej kohorty (miesiąc pierwszego zakupu) odsetek kupujących w kolejnych miesiącach. Zrobiłam to w trzech CTE i jednym `JOIN`, wynik porównałam z wersją w pandas i zgadzał się co do jednego klienta.

## Wynik

Ocena końcowa 94 na 100 punktów, najtrudniejszy był egzamin z optymalizacji zapytań. Do powtórzenia przed rozmowami: różnica między `UNION` a `UNION ALL` oraz kolejność wykonywania klauzul (FROM, WHERE, GROUP BY, HAVING, SELECT, ORDER BY).
