# Wyniki modeli: prognoza wypożyczeń na godzinę

Porównanie czterech podejść na tym samym zbiorze testowym: ostatnie trzy miesiące danych (sierpień do października 2024), 87 stacji, razem około 190 tysięcy obserwacji godzinowych. Walidacja na szeregach czasowych: zawsze trenowałam na przeszłości i testowałam na przyszłości, bez mieszania.

## Tabela wyników

| Model | MAPE | MAE (wypożyczeń) | Czas treningu |
|---|---|---|---|
| Punkt odniesienia (średnia dla godziny i dnia) | 24,8% | 3,9 | 1 s |
| Regresja Ridge | 17,9% | 2,8 | 4 s |
| Las losowy | 13,2% | 2,1 | 3 min 10 s |
| LightGBM | 11,4% | 1,8 | 41 s |

LightGBM wygrywa i jest przy tym szybszy od lasu losowego, więc został modelem docelowym.

## Co dało największą poprawę

Najważniejsze cechy według ważności (gain): opóźnienie o 168 godzin (ten sam moment tydzień wcześniej), godzina doby, temperatura i opóźnienie o 24 godziny. Dodanie samej cechy tygodniowej opóźnienia obniżyło MAPE ze 15,6% do 12,3%. Cechy pogodowe dołożyły kolejne 0,9 punktu procentowego.

## Gdzie model się myli

- Dni z nietypowymi wydarzeniami, na przykład koncert na Hali Stulecia, który podniósł popyt na pobliskiej stacji ponad trzykrotnie. Błąd w takie dni sięga 40%.
- Pierwsze ciepłe weekendy wiosny: model zaniża popyt, bo wciąż uczy się z chłodniejszych tygodni.
- Stacje o małym ruchu, gdzie MAPE jest zawyżone przez małe liczby w mianowniku. Dla tych stacji lepiej patrzeć na MAE.

## Wniosek z walidacji

Pierwsza wersja miała MAPE 7%, co wydawało się świetne, dopóki nie znalazłam błędu: cecha średniej kroczącej była liczona z oknem obejmującym bieżącą godzinę, czyli model widział odpowiedź. Po naprawie wynik wrócił do realnych 11,4%. Od tej pory każdą cechę kroczącą przesuwam o jedną godzinę.

## Następne kroki

Dodać przedziały niepewności (regresja kwantylowa) i sprawdzić, czy model zbudowany na całym mieście działa lepiej niż osobne modele dla trzech typów stacji.
