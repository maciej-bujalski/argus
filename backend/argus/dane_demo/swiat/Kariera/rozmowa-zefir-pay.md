# Rozmowa: Zefir Pay, data scientist (8 lipca 2025)

Rozmowa zdalna z fintechem Zefir Pay (płatności mobilne), 90 minut, w trzech częściach: z kierowniczką zespołu Olgą Frąckowiak, z koderem modeli Piotrem Zawadą i z osobą z HR.

## O firmie

Zefir Pay ma 380 pracowników, główne biuro w Warszawie, zespół danych pracuje zdalnie z różnych miast. Produkt: aplikacja do płatności telefonem i przelewów między znajomymi. Dane: transakcje, urządzenia, zachowania w aplikacji. Zespół zajmuje się wykrywaniem nadużyć i scoringiem.

## Część 1: modele

Olga pytała o wykrywanie oszustw: rzadkie zdarzenia (0,08% transakcji). Rozmawialiśmy o progach decyzji, kosztach fałszywych alarmów (blokada transakcji prawdziwego klienta) i o monitorowaniu dryfu modelu. Powiedziałam o przymrozkach w sadzie jako przykładzie asymetrycznych kosztów. Olga się uśmiechnęła i dopytała o szczegóły, co uznaję za dobry znak.

## Część 2: zadanie z kodem

Piotr dał mi zbiór transakcji z etykietą oszustwa i 45 minut na zbudowanie modelu. Wykonałam podział po czasie (nie losowy), zbudowałam model gradient boosting i zaraportowałam precyzję przy ustalonym recall 0,8: wyszła 0,31. Piotr pochwalił podział czasowy, ale zwrócił uwagę, że nie sprawdziłam stabilności modelu w kolejnych tygodniach. Wyciągam wniosek: zawsze pokazywać wynik w podokresach.

## Część 3: HR i warunki

Widełki: 17 000 do 22 000 zł brutto na B2B (rozliczenie fakturowe), praca w pełni zdalna, sprzęt firmowy i budżet 8 000 zł rocznie na naukę. Rozmowa o kulturze: nacisk na samodzielność, mało formalnych procesów. Dla mnie to może być wada, bo lubię jasne zasady i przegląd kodu.

## Obawy

- Stanowisko wymaga doświadczenia w produkcyjnych modelach. Mam je w ograniczonym zakresie, bo mój model prognozy sprzedaży działa w wersji wsadowej, a nie w czasie rzeczywistym.
- Praca w pełni zdalna jest dla mnie nowa, a lubię kontakt z zespołem.

## Plan

Czekam na odpowiedź do 18 lipca. Jeśli będzie oferta, poproszę o rozmowę z kimś, kto pracuje w zespole od kilku lat, żeby zapytać, jak wygląda codzienna praca.
