# Sad i pogoda: czujniki i ostrzeżenia o przymrozkach

Mały projekt hobbystyczny, który zrobiłam dla sadu moich rodziców pod Trzebnicą. Sad ma 0,8 hektara i 120 jabłoni (Szampion, Ligol i kilka starych Antonówek). Najbardziej boimy się przymrozków wiosennych w czasie kwitnienia, bo jedna zimna noc potrafi zniszczyć połowę zbiorów.

## Co zbudowałam

1. Pięć czujników temperatury i wilgotności na ESP32, rozstawionych w różnych miejscach sadu, zapisujących pomiar co 10 minut.
2. Raspberry Pi w domu jako brama: odbiera pomiary przez Wi-Fi, zapisuje je do SQLite i raz na godzinę pobiera prognozę pogody.
3. Model klasyfikacyjny, który po południu ocenia, czy w nocy temperatura przy ziemi spadnie poniżej minus 2 stopni.
4. Skrypt `alert_przymrozkowy.py`, który wysyła SMS-a rodzicom, gdy prawdopodobieństwo przymrozku przekroczy 60%.

## Najważniejsze liczby

- Czujniki w najniższej części sadu, w kotlinie przy rowie, są średnio o 2,3 stopnia chłodniejsze od stacji w mieście.
- W sezonie 2025 wystąpiły cztery noce przymrozkowe w okresie kwitnienia (od 20 kwietnia do 15 maja).
- Model wykrył 3 z 4 nocy i dał 2 fałszywe alarmy. Skuteczność na całym zbiorze walidacyjnym: recall 0,91 i precyzja 0,78.

## Pliki

- `czujniki-i-kalibracja.md`: sprzęt, kalibracja i problemy z pomiarami,
- `wyniki-prognozy-przymrozkow.md`: porównanie modeli i progi alarmu,
- `dziennik-sezonu-2025.md`: dziennik z wiosny, co się wydarzyło naprawdę,
- `alert_przymrozkowy.py`: skrypt wysyłający alarm.

## Dlaczego to ma sens

Zimna noc w maju oznacza dla sadu konkretne działania: kropidła wodne, świece parafinowe albo okrywanie młodych drzew. Ostrzeżenie z wyprzedzeniem 6 do 8 godzin daje czas na reakcję. Ogólnokrajowe prognozy nie widzą mikroklimatu sadu, a różnica 2 stopni decyduje, czy kwiaty przeżyją.
