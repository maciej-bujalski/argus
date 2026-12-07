# Czujniki i kalibracja

## Sprzęt

Każdy z pięciu czujników to płytka ESP32 z sondą DS18B20 (temperatura) i osobnym modułem wilgotności. Zasilanie z małych paneli słonecznych i ogniw 18650. Koszt jednego węzła to około 85 zł, całość z bramką na Raspberry Pi zamknęła się w 640 zł.

Czujniki wiszą na wysokości 50 cm nad ziemią, czyli blisko kwiatów młodych drzew. Taka wysokość ma znaczenie: w bezwietrzną noc zimne powietrze spływa w dół i temperatura przy ziemi bywa o 3 stopnie niższa niż na wysokości 2 metrów.

## Kalibracja

Sonda DS18B20 ma fabryczną dokładność plus minus 0,5 stopnia, co przy progu minus 2 jest zbyt mało. Skalibrowałam wszystkie pięć w kąpieli lodowej (woda z lodem, mieszana, 0 stopni) i we wrzątku. Okazało się, że dwie sondy odbiegały o 0,4 i 0,6 stopnia w tę samą stronę. Dla każdej wyznaczyłam poprawkę liniową i zapisałam w pliku konfiguracyjnym bramki.

## Problemy, na które trafiłam

- **Rosa na sondach.** Wilgoć skraplająca się rano powodowała skoki odczytów wilgotności do 100% przez 20 minut. Filtruję takie skoki medianą z trzech kolejnych pomiarów.
- **Brak zasięgu.** Czujnik numer 4, najdalej od domu, gubił połączenie w deszczu. Dołożyłam wzmacniacz Wi-Fi na słupie i utrata pakietów spadła z 14% do 1,5%.
- **Rozładowane ogniwa zimą.** Przy minus 5 stopniach ogniwa tracą pojemność o jedną trzecią. Czujniki przeszły na tryb uśpienia między pomiarami, co wydłużyło pracę do 9 dni bez słońca.

## Różnice między punktami pomiarowymi

Średnia temperatura nocna w kwietniu 2025:

- czujnik 1 (przy domu): 3,8 stopnia,
- czujnik 2 (rzędy środkowe): 3,1,
- czujnik 3 (górna część): 3,4,
- czujnik 4 (kotlina przy rowie): 1,4,
- czujnik 5 (przy lesie): 2,6.

To pokazuje, dlaczego jeden termometr przy domu nie wystarcza. Kotlina jest chłodniejsza o ponad dwa stopnie, więc tam alarm powinien być zdecydowanie wcześniejszy niż dla reszty sadu.
