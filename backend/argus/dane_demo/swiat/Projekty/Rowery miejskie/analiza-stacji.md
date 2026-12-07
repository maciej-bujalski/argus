# Eksploracja danych: stacje i rytm dnia

Notatki z pierwszego tygodnia pracy nad danymi o rowerach miejskich. Zanim cokolwiek modelowałam, chciałam zrozumieć, jak wygląda ruch.

## Rytm dnia

W dni robocze widać dwa wyraźne szczyty: o 8:00 (średnio 1 340 wypożyczeń w całym systemie) i o 17:00 (1 710 wypożyczeń). W weekendy zamiast dwóch szczytów jest jedno szerokie wzniesienie między 12:00 a 17:00. Najmniej ruchu jest między 2:00 a 4:00, wtedy system notuje po kilkadziesiąt wypożyczeń.

## Najbardziej obciążone stacje

Pierwsza piątka według liczby wypożyczeń w 2024 roku:

1. Plac Grunwaldzki: 41 800,
2. Dworzec Główny: 37 250,
3. Rynek: 33 900,
4. Politechnika: 29 480,
5. Hala Stulecia: 24 100.

Stacja Plac Grunwaldzki jest wyjątkowa, bo rano jest głównie punktem odbioru dla studentów dojeżdżających na uczelnię, a po południu punktem zwrotu. Rynek ma odwrotny rozkład: rowery pojawiają się tam po południu, bo ludzie jadą na spacer i do restauracji.

## Stacje, które rzadko się przydają

Dziewięć stacji z 87 miało mniej niż 600 wypożyczeń w całym roku. Wszystkie leżą na obrzeżach, daleko od ścieżek rowerowych. Nie usunęłam ich z danych, ale w modelu dostają cechę `typ_stacji`, żeby model nie uczył się na nich średnich z centrum.

## Dziwne dane

W marcu 2023 przez cztery dni brakowało danych z całego systemu. To awaria po stronie operatora. Zamiast interpolować, oznaczyłam te godziny jako brakujące i usunęłam z treningu. Ciekawsze są wartości zerowe na pojedynczych stacjach, na przykład Plac Grunwaldzki o 3:00, kiedy brak wypożyczeń jest zwyczajny, ale wartość zero o 13:00 w czerwcu jest już podejrzana. Takie przypadki oznaczam jako możliwe awarie stacji.

## Wnioski

- Rytm dnia i dzień tygodnia tłumaczą większość zmienności, więc cechy kalendarzowe są konieczne.
- Typ stacji (centrum, uczelnia, obrzeża) trzeba przekazać modelowi, inaczej uśrednia wszystko.
- Pogodę opisałam w osobnym pliku, bo efekt deszczu jest duży i zasługuje na własną analizę.
