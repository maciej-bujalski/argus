# Wyniki prognozy przymrozków

Zadanie: do godziny 16:00 przewidzieć, czy w nocy minimalna temperatura na czujniku w kotlinie spadnie poniżej minus 2 stopni. Dane treningowe: trzy sezony kwitnienia (kwiecień i maj) z lat 2023 do 2025, razem 273 noce, w tym 31 przymrozkowych. Klasy są więc niezrównoważone: tylko 11% nocy to przymrozki.

## Cechy

- prognozowana temperatura minimalna z serwisu pogodowego,
- zachmurzenie i prędkość wiatru wieczorem (bezchmurna, bezwietrzna noc to klasyczny przymrozek radiacyjny),
- temperatura o 16:00 i spadek temperatury w ostatnich 3 godzinach z moich czujników,
- wilgotność względna i temperatura punktu rosy,
- ciśnienie i jego trend z ostatnich 12 godzin.

## Porównanie modeli

| Model | Recall | Precyzja | F1 |
|---|---|---|---|
| Sama prognoza minimalnej z serwisu | 0,58 | 0,64 | 0,61 |
| Regresja logistyczna | 0,84 | 0,71 | 0,77 |
| Gradient boosting (XGBoost) | 0,91 | 0,78 | 0,84 |

Samo korzystanie z prognozy ogólnej ma recall tylko 0,58, bo prognoza dla miasta nie widzi mikroklimatu kotliny. Modele korzystające z lokalnych pomiarów łapią ponad 90% nocy przymrozkowych.

## Próg alarmu

Fałszywy alarm kosztuje wyjście do sadu o północy, a przeoczony przymrozek kosztuje zbiory. Dlatego próg ustawiłam asymetrycznie: alarm przy prawdopodobieństwie powyżej 0,6, a ostrzeżenie wstępne od 0,35. Przy progu 0,6 w sezonie 2025 było 5 alarmów, z czego 3 trafne i 2 fałszywe.

## Czego model nie wie

Nie zna wpływu kropideł i dymu z ogniska, bo rodzice zaczynają je włączać po alarmie. Nie widzi też zmian w sadzie, na przykład wycinki żywopłotu, który osłaniał kotlinę przed wiatrem. Trzeba będzie model co sezon trenować od nowa na dłuższej historii.
