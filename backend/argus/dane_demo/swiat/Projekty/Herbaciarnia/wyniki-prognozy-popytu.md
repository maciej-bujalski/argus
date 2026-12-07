# Wyniki prognozy popytu

## Zadanie

Dla każdej kategorii herbaty przewidzieć sprzedaż tygodniową na cztery tygodnie do przodu, żeby sklep wiedział, ile zamawiać u importera. Czas oczekiwania na dostawę to około trzech tygodni, więc prognoza musi sięgać dalej niż jedną sprzedaż.

## Podejście

Początkowo próbowałam prognozować każdą z 64 herbat osobno, ale dla większości dane są zbyt rzadkie: mediana to 5 sztuk tygodniowo, a często zero. Przeszłam na pięć kategorii i rozdzielenie prognozy na gatunki według udziału z ostatnich ośmiu tygodni.

## Porównanie modeli

Walidacja kroczącego okna: trening na dwóch latach, testy na kolejnych czterech tygodniach, powtórzone dla 12 przesunięć.

| Model | MAPE tygodniowy | Uwagi |
|---|---|---|
| Naiwny (ta sama wartość rok wcześniej) | 27,5% | zaskakująco dobry w okresie świątecznym |
| Sezonowe ARIMA | 18,9% | słabo reaguje na promocje |
| Prophet z kalendarzem świąt | 14,2% | najlepszy kompromis |
| LightGBM z cechami kalendarza | 15,0% | podobny do Prophet, ale wolniejszy w strojeniu |

Prophet został wybrany, bo daje czytelny rozkład na trend, sezonowość roczną i efekt świąt, który właścicielka sklepu potrafi zrozumieć bez znajomości statystyki.

## Wpływ świąt i promocji

Efekt Dnia Matki to około 80 dodatkowych zamówień w tygodniu poprzedzającym. Akcja Black Friday z 20% rabatem podniosła sprzedaż w tygodniu o 63%, ale tydzień po niej był o 24% słabszy, co pokazuje, że część popytu została jedynie przesunięta w czasie. Model dostał zmienną promocji i dzięki temu przestał przeceniać tygodnie po akcjach.

## Rekomendacje zakupowe

Przy prognozie z przedziałem 80% zalecam zamawiać do górnej granicy przedziału dla herbat o długim terminie przydatności (czarne, białe) i do mediany dla zielonych, które starzeją się szybciej. Szacowane zamrożone zapasy spadają wtedy o około 17%, a liczba dni bez dostępnego bestsellera z 11 do 3 rocznie.
