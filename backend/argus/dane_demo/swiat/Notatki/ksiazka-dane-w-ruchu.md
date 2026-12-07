# Książka "Dane w ruchu": notatki z lektury

Praktyczna książka o potokach danych, którą przeczytałam w wakacje 2024 w trzy tygodnie. Przykłady w książce dotyczą sklepu z wieloma magazynami, ale idee są uniwersalne.

## Rozdział 2: wsad czy strumień

Autor wyróżnia przetwarzanie wsadowe (co godzinę lub co dobę) i strumieniowe (rekord po rekordzie). Moja zasada po lekturze: zaczynać od wsadu, bo jest prostszy do debugowania i testowania, a przechodzić na strumień dopiero, gdy opóźnienie rzędu minut ma realny sens biznesowy. Wiele firm buduje strumienie, których nikt nie potrzebuje.

## Rozdział 4: idempotentność

Najlepszy fragment książki. Zadanie potoku powinno dać ten sam wynik, jeśli uruchomię je dwa razy dla tej samej partii danych. Praktycznie oznacza to zapis przez `MERGE` lub nadpisanie całej partycji, a nie dopisywanie. Dzięki temu po awarii można po prostu ponowić zadanie.

## Rozdział 6: jakość danych

Książka proponuje trzy poziomy kontroli:

1. schemat: czy kolumny mają oczekiwane typy,
2. reguły: czy kwota jest dodatnia, czy data nie jest z przyszłości,
3. statystyki: czy liczba wierszy dzisiaj mieści się w typowym przedziale (na przykład plus minus 3 odchylenia standardowe od średniej z 30 dni).

Statystyczna kontrola wyłapuje to, czego reguły nie przewidzą, na przykład cichą awarię źródła, które nagle dostarcza 10 razy mniej rekordów, a technicznie nic nie zawiodło.

## Rozdział 8: opóźnione zdarzenia

W strumieniach zdarzenia przychodzą w złej kolejności. Pojęcie znaku wodnego (watermark): moment, do którego uznajemy dane za kompletne. Zdarzenia spóźnione po znaku wodnym trafiają do osobnej ścieżki korekt. Zapisałam sobie przykład z logistyki, gdzie skan paczki potrafi dotrzeć do systemu z kilkugodzinnym opóźnieniem.

## Moje wnioski

Dobra inżynieria danych to głównie nudne rzeczy: idempotentność, monitoring i dokumentacja. Ocena książki 8 na 10: świetne rozdziały o niezawodności, słabszy o hurtowniach, bo przykłady są sztuczne.
