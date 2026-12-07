# Rozmowa: Brzask Logistyka, inżynier danych (10 czerwca 2025)

Pierwsza rozmowa techniczna, zdalnie, 75 minut. Rozmawiałam z Marcinem Ostrowskim (kierownik zespołu danych) i Anną Czyż (starsza inżynier).

## O firmie

Brzask Logistyka to operator magazynów i dostaw dla sklepów internetowych, około 1 100 pracowników, trzy centra logistyczne pod Wrocławiem, Łodzią i Poznaniem. Dane: skany z urządzeń magazynowych, zamówienia klientów, trasy kurierów. Stos: Kafka, Airflow, BigQuery, dbt.

## Pytania techniczne

1. **Idempotentność zadań w Airflow.** Opisałam zapis przez `MERGE` po kluczu naturalnym i nadpisywanie partycji. Marcin dopytał o późne dane, więc wspomniałam o osobnej ścieżce korekt.
2. **Zadanie SQL na tablicy:** dla każdego magazynu znaleźć dzień z największym spadkiem liczby skanów względem poprzedniego dnia. Użyłam `LAG()` w CTE. Anna zapytała o ramkę okna i zachowanie przy dniach bez skanów.
3. **Projekt tabeli faktów dla skanów paczek.** Poprosili o schemat gwiazdy. Narysowałam fakt skanu z wymiarami magazynu, urządzenia, pracownika i czasu. Zapomniałam o wymiarze statusu paczki, Anna mi o nim przypomniała.
4. **Skalowanie:** co robić, gdy zadanie trwa 4 godziny zamiast 40 minut? Odpowiedziałam, że najpierw sprawdzam plan zapytania i rozkład danych (skośność kluczy), a dopiero potem zwiększam zasoby.

## Pytania o doświadczenie

Najdłużej rozmawialiśmy o przebudowie raportu na ładowanie przyrostowe. Marcin chciał wiedzieć, jak sprawdziłam, że nowy wynik jest zgodny ze starym: odpowiedziałam, że przez dwa tygodnie porównywałam sumy dzienne z tolerancją 0,1%.

## Moje wrażenia

Rozmowa była konkretna i przyjazna. Największa luka: nie znam Kafki w praktyce, tylko z kursu. Marcin powiedział, że nie jest to przeszkoda, jeśli szybko się uczę.

## Warunki

Widełki: 14 000 do 18 000 zł brutto na umowie o pracę, praca hybrydowa (2 dni w biurze we Wrocławiu), pakiet medyczny i budżet szkoleniowy 5 000 zł rocznie.

## Następny krok

Zadanie domowe: zaprojektować potok ładowania skanów do hurtowni na jednej stronie A4 w ciągu 5 dni. Termin 17 czerwca. Zaczęłam je pisać, pomysł to partycjonowanie po dacie skanu i warstwa surowa niezmienna.
