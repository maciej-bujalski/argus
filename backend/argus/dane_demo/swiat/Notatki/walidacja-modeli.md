# Walidacja modeli: lista kontrolna

Spisuję błędy, które popełniłam lub widziałam, żeby ich nie powtarzać.

## 1. Wyciek danych (data leakage)

Najczęstszy i najgroźniejszy błąd: informacja z przyszłości lub z odpowiedzi trafia do cech. Przykłady z mojej praktyki: średnia krocząca obejmująca bieżącą godzinę (w projekcie rowerów podniosło to wynik z 11,4% do pozornych 7% MAPE) oraz normalizacja liczona na całym zbiorze przed podziałem na trening i test. Reguła: wszystko, co się uczy z danych (skalowanie, kodowanie kategorii, imputacja), dopasowuję tylko na treningu.

## 2. Podział czasowy

Dla szeregów czasowych losowy podział jest oszustwem, bo model zobaczy sąsiednie godziny z testu. Używam walidacji kroczącej: trenuję na przeszłości, testuję na następnym oknie, przesuwam i powtarzam. W scikit-learn to `TimeSeriesSplit`.

## 3. Niezrównoważone klasy

Jeśli przymrozki to 11% nocy, model odpowiadający zawsze "brak przymrozku" ma dokładność 89% i jest bezużyteczny. Patrzę na recall i precyzję, a nie na dokładność, i dobieram próg decyzji do kosztów błędów. Rzadko pomaga sztuczne zwiększanie liczby próbek mniejszościowych, częściej wystarczy dobry próg.

## 4. Metryka dopasowana do problemu

MAPE jest nieczytelne, gdy wartości bywają bliskie zeru. Dla stacji o małym ruchu wolę MAE. W prognozach popytu dodatkowo sprawdzam obciążenie (bias), czyli czy model systematycznie zawyża lub zaniża.

## 5. Punkt odniesienia

Zawsze liczę prosty model naiwny. Jeśli skomplikowany model nie bije "to samo co tydzień temu", cała reszta jest zbędna. Przy rowerach naiwny miał 24,8% MAPE, co pozwoliło ocenić, że 11,4% to realna poprawa.

## 6. Stabilność w czasie

Sprawdzam wyniki w podokresach (kwartały), nie tylko średnią. Model może być świetny latem i słaby zimą, a średnia to ukryje.

## 7. Interpretowalność

Ważność cech i wykresy zależności cząstkowych pomagają znaleźć błędy. Jeśli najważniejszą cechą okazuje się identyfikator rekordu, to coś jest nie tak.
