# Segmentacja klientów

Cel: odpowiedzieć na pytanie, do kogo kierować newsletter i rabaty. Użyłam klasycznego podejścia RFM (recency, frequency, monetary), a potem klastrowania k-średnich.

## Przygotowanie

Dla każdego z 4 310 klientów policzyłam: liczbę dni od ostatniego zakupu (recency), liczbę zamówień (frequency) i łączną wartość (monetary). Wartości przekształciłam logarytmem, bo rozkłady są silnie prawoskośne, a następnie standaryzowałam. Liczbę klastrów dobrałam z wykresu łokcia i współczynnika sylwetki: dla k=4 sylwetka wynosi 0,47, najwyższe w sprawdzanym zakresie 2 do 8.

## Cztery segmenty

| Segment | Udział klientów | Udział przychodu | Średnio zamówień |
|---|---|---|---|
| Stali koneserzy | 11% | 38% | 6,8 |
| Okazjonalni prezentodawcy | 24% | 29% | 1,9 |
| Jednorazowi | 52% | 28% | 1,0 |
| Uśpieni | 13% | 5% | 2,4 |

**Stali koneserzy** kupują co 6 do 8 tygodni, wybierają droższe gatunki i rzadko korzystają z kuponów. **Okazjonalni prezentodawcy** pojawiają się przed świętami i Dniem Matki, kupują zestawy. **Jednorazowi** to ponad połowa bazy, a jej wartość jest niska. **Uśpieni** kiedyś kupowali regularnie, ale nie wrócili od ponad 9 miesięcy.

## Rekomendacje dla sklepu

1. Dla koneserów program lojalnościowy z wcześniejszym dostępem do nowych dostaw, bez rabatów.
2. Dla prezentodawców przypomnienie na 3 tygodnie przed Dniem Matki i świętami z gotowymi zestawami.
3. Dla uśpionych jedna wiadomość z pytaniem o powód, a nie kolejny kupon. Przy pierwszym teście kupon wygenerował zwrot 3% adresatów.
4. Dla jednorazowych: nie wydawać na nich pieniędzy poza pierwszą wiadomością po zakupie z prośbą o opinię.

## Zastrzeżenia

Segmentacja zależy od okna czasowego, a dane obejmują tylko dwa lata. Klienci, którzy kupują herbatę raz na rok, wylądują wśród jednorazowych, mimo że są lojalni. Uzupełniłam to osobnym oznaczeniem klientów z dwoma zamówieniami w odstępie około 12 miesięcy: jest ich 178.
