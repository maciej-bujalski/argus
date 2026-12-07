-- Miesięczny raport sprzedaży herbaciarni (SQLite).
-- Tabele: zamowienia(id, klient_id, data, kwota, dostawa),
--         pozycje(zamowienie_id, produkt_id, sztuki, cena),
--         produkty(id, nazwa, kategoria, koszt_zakupu)

-- 1. Przychód i liczba zamówień w miesiącu, ze zmianą względem poprzedniego
WITH miesieczne AS (
    SELECT strftime('%Y-%m', data) AS miesiac,
           COUNT(*)                AS zamowienia,
           SUM(kwota)              AS przychod
    FROM zamowienia
    GROUP BY 1
)
SELECT miesiac,
       zamowienia,
       ROUND(przychod, 2) AS przychod,
       ROUND(100.0 * (przychod - LAG(przychod) OVER (ORDER BY miesiac))
             / LAG(przychod) OVER (ORDER BY miesiac), 1) AS zmiana_proc
FROM miesieczne
ORDER BY miesiac;

-- 2. Pięć najlepszych produktów w roku wg przychodu i marży
SELECT p.nazwa,
       p.kategoria,
       SUM(i.sztuki * i.cena)                                  AS przychod,
       ROUND(100.0 * SUM(i.sztuki * (i.cena - p.koszt_zakupu))
             / SUM(i.sztuki * i.cena), 1)                      AS marza_proc
FROM pozycje i
JOIN produkty p ON p.id = i.produkt_id
JOIN zamowienia z ON z.id = i.zamowienie_id
WHERE strftime('%Y', z.data) = '2024'
GROUP BY p.id
ORDER BY przychod DESC
LIMIT 5;

-- 3. Klienci, którzy wrócili: udział kupujących co najmniej dwa razy
SELECT ROUND(100.0 * SUM(liczba >= 2) / COUNT(*), 1) AS powracajacy_proc
FROM (SELECT klient_id, COUNT(*) AS liczba FROM zamowienia GROUP BY klient_id);

-- 4. Zamówienia tuż nad progiem darmowej dostawy (120 zł)
SELECT COUNT(*) AS tuz_nad_progiem
FROM zamowienia
WHERE kwota BETWEEN 120 AND 135;
