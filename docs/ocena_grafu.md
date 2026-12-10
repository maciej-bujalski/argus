# Ocena wyciągania bytów

Data: 2026-12-10. Wygenerowano poleceniem `python -m argus.graf.ocena`. Zbiór: 10 dokumentów demo, 121 oczekiwanych bytów (`graf_oczekiwane.jsonl`).

**Jak powstał zbiór.** Listy oczekiwanych bytów (narzędzia, kluczowe pojęcia, skróty i nazwy własne) spisałem z lektury dokumentów przed uruchomieniem ekstrakcji. Po pierwszym przebiegu wykonałem audyt zgodności etykiet z tekstem: etykiety poprawione po audycie zgodności z tekstem (usunięte 2 etykiety bez pokrycia w tekście); nie dodawano etykiet po zobaczeniu wyników. Dopasowanie: równość kluczy ekstraktora (małe litery, bez ogonków, pierwsze 5 liter każdego słowa). Odmiana jest ujednolicona tylko wtedy, gdy różnica leży za 5. literą ("prognoza" i "prognozie" to ten sam klucz, "grupa" i "grupę" nie). Nie ma punktów za częściowe trafienia.

## Warianty

Precyzja = trafione / znalezione, pełność = trafione / oczekiwane, F1 = średnia harmoniczna. Liczone osobno dla każdego dokumentu i uśrednione (każdy dokument waży tyle samo).

| Wariant | Precyzja | Pełność | F1 |
|---|---|---|---|
| slownik | 0,967 | 0,256 | 0,381 |
| slownik+frazy | 0,452 | 0,323 | 0,374 |
| slownik+frazy+skroty | 0,516 | 0,435 | 0,467 |

Średnie F1 wzrosło z 0,381 (sam słownik) do 0,467 (pełny wariant); pełność wzrosła z 0,256 do 0,435, a precyzja spadła z 0,967 do 0,516. Same frazy bez skrótów obniżyły F1 do 0,374: pojęcia podniosły pełność (0,323), ale kosztem precyzji (0,452).

## Metryki na dokument (F1)

| Dokument | slownik | slownik+frazy | slownik+frazy+skroty | Oczekiwanych |
|---|---|---|---|---|
| Projekty/Herbaciarnia/README.md | 0,571 | 0,615 | 0,759 | 15 |
| Projekty/Rowery miejskie/README.md | 0,333 | 0,235 | 0,333 | 10 |
| Projekty/Sad i pogoda/README.md | 0,167 | 0,353 | 0,526 | 11 |
| Projekty/Herbaciarnia/wyniki-prognozy-popytu.md | 0,364 | 0,375 | 0,556 | 9 |
| Notatki/kurs-dbt.md | 0,333 | 0,235 | 0,235 | 10 |
| Notatki/kurs-sql.md | 0,286 | 0,421 | 0,500 | 12 |
| Notatki/walidacja-modeli.md | 0,154 | 0,111 | 0,300 | 12 |
| Notatki/kurs-docker-i-ci.md | 0,444 | 0,348 | 0,348 | 12 |
| Kariera/CV.md | 0,759 | 0,647 | 0,718 | 18 |
| Kariera/rozmowa-lumenet.md | 0,400 | 0,400 | 0,400 | 12 |

## Przykłady (wariant `slownik+frazy+skroty`)

### Projekty/Herbaciarnia/README.md

- Trafione: Python, pandas, scikit-learn, Prophet, SQLite, ARIMA, SQL, RFM (+3)
- Chybione (oczekiwane, nieznalezione): matplotlib, k-średnich, segmentacja klientów, sezonowość
- Nadmiarowe (znalezione, nieoczekiwane): herbaciarnia, sprzedaży, gatunki

### Projekty/Rowery miejskie/README.md

- Trafione: LightGBM, MAPE, Python
- Chybione (oczekiwane, nieznalezione): IMGW, szeregi czasowe, prognoza wypożyczeń, uv, cechy opóźnione, punkt odniesienia, wpływ pogody
- Nadmiarowe (znalezione, nieoczekiwane): stacji, rowery miejskie, rowery, wypożyczeń, miejskie

### Projekty/Sad i pogoda/README.md

- Trafione: ESP32, SQLite, SMS, przymrozki, czujniki
- Chybione (oczekiwane, nieznalezione): Raspberry Pi, model klasyfikacyjny, recall, precyzja, prognoza pogody, mikroklimat
- Nadmiarowe (znalezione, nieoczekiwane): sadu, sad, pomiary

### Projekty/Herbaciarnia/wyniki-prognozy-popytu.md

- Trafione: Prophet, ARIMA, LightGBM, MAPE, prognoza popytu
- Chybione (oczekiwane, nieznalezione): walidacja kroczącego okna, sezonowość, Black Friday, promocje
- Nadmiarowe (znalezione, nieoczekiwane): świąt, wyniki prognozy popytu, herbaciarnia, wyniki prognozy

### Notatki/kurs-dbt.md

- Trafione: dbt, DuckDB
- Chybione (oczekiwane, nieznalezione): ELT, staging, marts, incremental, snapshoty, materializacje, graf zależności, testy
- Nadmiarowe (znalezione, nieoczekiwane): kurs dbt, warstwy, faktów, kwota, select

### Notatki/kurs-sql.md

- Trafione: SQL, CTE, LAG, indeks, pandas
- Chybione (oczekiwane, nieznalezione): funkcje okna, ROW_NUMBER, LEAD, EXPLAIN, GROUP BY, retencja miesięczna, plany zapytań
- Nadmiarowe (znalezione, nieoczekiwane): wiersze, kurs, funkcja

### Notatki/walidacja-modeli.md

- Trafione: scikit-learn, MAPE, MAE
- Chybione (oczekiwane, nieznalezione): wyciek danych, TimeSeriesSplit, walidacja krocząca, niezrównoważone klasy, recall, precyzja, model naiwny, punkt odniesienia (+1)
- Nadmiarowe (znalezione, nieoczekiwane): walidacja modeli, walidacja, podział, naiwny, testu

### Notatki/kurs-docker-i-ci.md

- Trafione: Dockerfile, GitHub Actions, pytest, PostgreSQL
- Chybione (oczekiwane, nieznalezione): docker compose, uv, ruff, Metabase, Kubernetes, multi-stage, ciągła integracja, sekrety
- Nadmiarowe (znalezione, nieoczekiwane): plik, zależności, githubie, usług, kurs, Python, Git

### Kariera/CV.md

- Trafione: SQL, Python, pandas, scikit-learn, LightGBM, dbt, Power BI, Git (+6)
- Chybione (oczekiwane, nieznalezione): ładowanie przyrostowe, prognoza sprzedaży, testy jakości danych, Kometa Retail
- Nadmiarowe (znalezione, nieoczekiwane): C1, SMS, ekonometria, certyfikaty, raport, doświadczenia, wrocław

### Kariera/rozmowa-lumenet.md

- Trafione: Lumenet, Power BI, Python, SQL
- Chybione (oczekiwane, nieznalezione): SQL Server, churn, test A/B, grupa kontrolna, kampania retencyjna, niezrównoważone klasy, Brzask Logistyka, analiza odejść klientów
- Nadmiarowe (znalezione, nieoczekiwane): klientów, rozmowa, duża, rola


## Ograniczenia

- Jeden oznaczający i 10 dokumentów: liczby są orientacyjne, bez miary zgodności między oceniającymi.
- Etykiety o tym samym kluczu w jednym dokumencie liczą się jako jeden byt (1; stąd liczba oczekiwanych bytów jest o tyle mniejsza niż liczba etykiet): Dockerfile = Docker (Notatki/kurs-docker-i-ci.md).
- Ścisłe dopasowanie kluczy: ekstraktor i ocena używają tych samych kluczy (5 liter słowa), więc mierzymy graf takim, jaki jest budowany, ale odmiana zmieniająca się przed 5. literą rozdziela byt na dwa klucze.
- Etykiety nie do trafienia z powodu odmiany w tekście: 3 z 122 (0,025): cechy opóźnione (Projekty/Rowery miejskie/README.md); grupa kontrolna (Kariera/rozmowa-lumenet.md); niezrównoważone klasy (Kariera/rozmowa-lumenet.md).
- Moje listy pomijają część narzędzi, które występują w tekście (na przykład Python i Git w `Notatki/kurs-docker-i-ci.md`, SMS w `Kariera/CV.md`). Ekstraktor je znajduje, a ocena liczy to jako nadmiar, więc obniżone są precyzje, głównie wariantów ze słownikiem. Etykiet nie uzupełniałem po zobaczeniu wyników, żeby nie dopasowywać zbioru do wyniku.
