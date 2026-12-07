# Książka o statystyce w praktyce: testy A/B i niepewność

Notatki z książki, którą czytam w tramwaju. Skupiam się na rozdziałach przydatnych w pracy analityka.

## Test A/B krok po kroku

1. Sformułować hipotezę i **jedną** metrykę główną przed startem testu.
2. Policzyć wymaganą liczebność próby. Przy konwersji bazowej 4%, chęci wykrycia wzrostu do 4,5% (efekt względny 12,5%), mocy 80% i poziomie istotności 5% potrzeba około 25 600 użytkowników na wariant.
3. Nie zaglądać do wyników przed końcem. Podglądanie i zatrzymanie, gdy p spadnie poniżej 0,05, zawyża odsetek fałszywych alarmów nawet do 25%.
4. Dopiero potem test i przedział ufności różnicy.

## Przedział ufności a wartość p

Wartość p to nie jest prawdopodobieństwo, że hipoteza jest prawdziwa. To prawdopodobieństwo takich lub bardziej ekstremalnych danych, jeśli prawdziwa jest hipoteza zerowa. Przedział ufności 95% mówi więcej: pokazuje rząd wielkości efektu. Wynik "istotny, ale różnica 0,02 punktu procentowego" nie ma znaczenia biznesowego.

## Wielokrotne porównania

Jeśli testuję 20 metryk, jedna wyjdzie istotna przypadkiem. Poprawka Bonferroniego jest prosta, choć konserwatywna: dzielę próg przez liczbę testów. Lepsza w wielu przypadkach jest kontrola odsetka fałszywych odkryć (metoda Benjaminiego-Hochberga).

## Paradoks Simpsona

Przykład z książki: nowy interfejs wygrywa w każdym segmencie z osobna, a przegrywa w ogólnej puli, bo trafił do innego miksu klientów. Wniosek: zawsze sprawdzać losowość przydziału i rozkład segmentów w obu grupach.

## Zastosowanie

Plan na kolejny projekt: test A/B dla sklepu z herbatą, czy zmiana progu darmowej dostawy ze 120 na 150 zł podniesie średni koszyk bez straty konwersji. Przy około 770 zamówieniach miesięcznie taki test trwałby jednak zbyt długo, więc trzeba będzie użyć metryki pośredniej albo podejścia bayesowskiego.
