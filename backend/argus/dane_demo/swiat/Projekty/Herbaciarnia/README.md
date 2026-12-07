# Herbaciarnia: analiza sprzedaży internetowego sklepu z herbatą

Projekt na prawdziwych danych zamówień małego sklepu internetowego z herbatą, prowadzonego przez znajomą z Wrocławia (dane za jej zgodą, bez danych osobowych klientów, identyfikatory są zanonimizowane). Pytania były proste: co się sprzedaje, kiedy, komu i ile zamówić na zapas.

## Zakres danych

- 18 400 zamówień od stycznia 2023 do grudnia 2024,
- 64 gatunki herbat w 5 kategoriach (czarne, zielone, białe, owocowe, ziołowe),
- przychód 1,31 mln zł, średnia wartość koszyka 71,20 zł,
- 4 310 unikalnych klientów, z czego 27% wróciło co najmniej raz.

## Co zrobiłam

1. **Analiza sprzedaży** (`analiza-sprzedazy.md`): sezonowość, najlepiej sprzedające się produkty i marże.
2. **Segmentacja klientów** (`segmentacja-klientow.md`): RFM i k-średnich, cztery grupy o różnym zachowaniu.
3. **Prognoza popytu** (`wyniki-prognozy-popytu.md`): ile sztuk każdej herbaty sprzedamy w kolejnych czterech tygodniach, żeby sklep nie zamrażał gotówki w zapasach.
4. **Raport w SQL** (`raport-sprzedazy.sql`): zapytania, które sklep uruchamia co miesiąc.

## Główne wnioski

- Sezonowość jest silna: listopad i grudzień dają o 46% większą sprzedaż niż średnia reszty roku, głównie dzięki prezentom.
- Jedenaście procent klientów, nazwanych stałymi koneserami, generuje 38% przychodu.
- Prognoza popytu modelem Prophet ma błąd MAPE 14,2% na poziomie tygodnia i gatunku, a samo sezonowe ARIMA 18,9%.

## Technologia

Python (pandas, scikit-learn, Prophet), SQLite do przechowywania zamówień, wykresy w matplotlib. Wyniki zapisane w repozytorium jako markdown, ponieważ sklep nie potrzebował aplikacji, tylko decyzji.

## Czego się nauczyłam

Małe dane wymagają innego podejścia niż duże. Dla większości gatunków jest tylko kilka sztuk sprzedanych tygodniowo, więc model dla każdej herbaty z osobna jest niestabilny. Dlatego prognozuję w grupach kategorii, a potem rozdzielam proporcjonalnie na gatunki.
