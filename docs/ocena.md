# Ocena jakości wyszukiwania

Data: 2026-12-09. Wygenerowano poleceniem `make ocena` (`python -m argus.wiedza.ocena`); wszystkie liczby policzone na tych samych 40 pytaniach (35 z odpowiedzią, 5 spoza korpusu) i tym samym korpusie demo.

## Wersje

- Python: 3.13.7
- sentence-transformers: 6.3.0
- modele: hash-256, intfloat/multilingual-e5-small, BAAI/bge-m3

## Wszystkie warianty

recall@k i MRR liczone na plikach (fragmenty tego samego pliku zajmują jedną pozycję), tylko dla pytań z odpowiedzią. `spoza` = odsetek pytań spoza korpusu, dla których `trafne` zwróciło pustą listę (im więcej, tym lepiej). `odrzucone` = odsetek pytań z odpowiedzią, dla których `trafne` też zwróciło pustą listę (im mniej, tym lepiej). Dla embeddera `hash` tryby wektorowy i hybrydowy to tylko punkt odniesienia. Czas indeksacji pierwszego rozmiaru każdego modelu zawiera jego jednorazowe ładowanie.

| Embedder | Rozmiar | Tryb | recall@1 | recall@3 | recall@5 | MRR | spoza | odrzucone | Fragmenty | Indeksacja [s] |
|---|---|---|---|---|---|---|---|---|---|---|
| hash-256 | 400 | bm25 | 0,571 | 0,657 | 0,714 | 0,632 | 0,000 | 0,000 | 259 | 0,1 |
| hash-256 | 400 | wektor | 0,186 | 0,500 | 0,614 | 0,377 | 0,000 | 0,000 | 259 | 0,1 |
| hash-256 | 400 | hybryda | 0,486 | 0,657 | 0,743 | 0,590 | 0,000 | 0,000 | 259 | 0,1 |
| hash-256 | 800 | bm25 | 0,514 | 0,686 | 0,743 | 0,617 | 0,000 | 0,000 | 208 | 0,0 |
| hash-256 | 800 | wektor | 0,214 | 0,500 | 0,557 | 0,382 | 0,000 | 0,000 | 208 | 0,0 |
| hash-256 | 800 | hybryda | 0,457 | 0,643 | 0,729 | 0,572 | 0,000 | 0,000 | 208 | 0,0 |
| hash-256 | 1200 | bm25 | 0,514 | 0,714 | 0,771 | 0,619 | 0,000 | 0,000 | 202 | 0,0 |
| hash-256 | 1200 | wektor | 0,186 | 0,500 | 0,557 | 0,368 | 0,000 | 0,000 | 202 | 0,0 |
| hash-256 | 1200 | hybryda | 0,457 | 0,671 | 0,700 | 0,571 | 0,000 | 0,000 | 202 | 0,0 |
| intfloat/multilingual-e5-small | 400 | bm25 | 0,571 | 0,657 | 0,714 | 0,632 | 0,400 | 0,000 | 259 | 10,4 |
| intfloat/multilingual-e5-small | 400 | wektor | 0,586 | 0,829 | 0,857 | 0,727 | 0,400 | 0,000 | 259 | 10,4 |
| intfloat/multilingual-e5-small | 400 | hybryda | 0,600 | 0,829 | 0,857 | 0,724 | 0,400 | 0,000 | 259 | 10,4 |
| intfloat/multilingual-e5-small | 800 | bm25 | 0,514 | 0,686 | 0,743 | 0,617 | 0,400 | 0,000 | 208 | 0,6 |
| intfloat/multilingual-e5-small | 800 | wektor | 0,643 | 0,829 | 0,886 | 0,758 | 0,400 | 0,000 | 208 | 0,6 |
| intfloat/multilingual-e5-small | 800 | hybryda | 0,600 | 0,829 | 0,857 | 0,720 | 0,400 | 0,000 | 208 | 0,6 |
| intfloat/multilingual-e5-small | 1200 | bm25 | 0,514 | 0,714 | 0,771 | 0,619 | 0,400 | 0,000 | 202 | 0,6 |
| intfloat/multilingual-e5-small | 1200 | wektor | 0,586 | 0,800 | 0,829 | 0,724 | 0,400 | 0,000 | 202 | 0,6 |
| intfloat/multilingual-e5-small | 1200 | hybryda | 0,600 | 0,800 | 0,829 | 0,720 | 0,400 | 0,000 | 202 | 0,6 |
| BAAI/bge-m3 | 400 | bm25 | 0,571 | 0,657 | 0,714 | 0,632 | 1,000 | 0,029 | 259 | 7,9 |
| BAAI/bge-m3 | 400 | wektor | 0,771 | 0,957 | 0,986 | 0,860 | 1,000 | 0,029 | 259 | 7,9 |
| BAAI/bge-m3 | 400 | hybryda | 0,714 | 0,857 | 0,971 | 0,808 | 1,000 | 0,029 | 259 | 7,9 |
| BAAI/bge-m3 | 800 | bm25 | 0,514 | 0,686 | 0,743 | 0,617 | 1,000 | 0,029 | 208 | 4,3 |
| BAAI/bge-m3 | 800 | wektor | 0,800 | 0,957 | 0,986 | 0,869 | 1,000 | 0,029 | 208 | 4,3 |
| BAAI/bge-m3 | 800 | hybryda | 0,657 | 0,857 | 0,943 | 0,775 | 1,000 | 0,029 | 208 | 4,3 |
| BAAI/bge-m3 | 1200 | bm25 | 0,514 | 0,714 | 0,771 | 0,619 | 1,000 | 0,029 | 202 | 4,3 |
| BAAI/bge-m3 | 1200 | wektor | 0,714 | 0,957 | 1,000 | 0,826 | 1,000 | 0,029 | 202 | 4,3 |
| BAAI/bge-m3 | 1200 | hybryda | 0,686 | 0,857 | 0,943 | 0,785 | 1,000 | 0,029 | 202 | 4,3 |

## Parafrazy

Pytania `parafraza` nie powtarzają słów z dokumentu, więc sprawdzają wyszukiwanie po znaczeniu.

| Embedder | Rozmiar | Tryb | Pytań | recall@1 | recall@3 | recall@5 | MRR |
|---|---|---|---|---|---|---|---|
| hash-256 | 400 | bm25 | 16 | 0,188 | 0,250 | 0,375 | 0,268 |
| hash-256 | 400 | wektor | 16 | 0,156 | 0,219 | 0,406 | 0,297 |
| hash-256 | 400 | hybryda | 16 | 0,125 | 0,375 | 0,500 | 0,283 |
| hash-256 | 800 | bm25 | 16 | 0,125 | 0,312 | 0,438 | 0,266 |
| hash-256 | 800 | wektor | 16 | 0,156 | 0,281 | 0,344 | 0,278 |
| hash-256 | 800 | hybryda | 16 | 0,125 | 0,344 | 0,469 | 0,277 |
| hash-256 | 1200 | bm25 | 16 | 0,125 | 0,375 | 0,500 | 0,280 |
| hash-256 | 1200 | wektor | 16 | 0,156 | 0,281 | 0,344 | 0,277 |
| hash-256 | 1200 | hybryda | 16 | 0,125 | 0,406 | 0,469 | 0,282 |
| intfloat/multilingual-e5-small | 400 | bm25 | 16 | 0,188 | 0,250 | 0,375 | 0,268 |
| intfloat/multilingual-e5-small | 400 | wektor | 16 | 0,406 | 0,625 | 0,688 | 0,569 |
| intfloat/multilingual-e5-small | 400 | hybryda | 16 | 0,250 | 0,625 | 0,688 | 0,469 |
| intfloat/multilingual-e5-small | 800 | bm25 | 16 | 0,125 | 0,312 | 0,438 | 0,266 |
| intfloat/multilingual-e5-small | 800 | wektor | 16 | 0,344 | 0,625 | 0,750 | 0,543 |
| intfloat/multilingual-e5-small | 800 | hybryda | 16 | 0,250 | 0,625 | 0,688 | 0,461 |
| intfloat/multilingual-e5-small | 1200 | bm25 | 16 | 0,125 | 0,375 | 0,500 | 0,280 |
| intfloat/multilingual-e5-small | 1200 | wektor | 16 | 0,344 | 0,562 | 0,625 | 0,531 |
| intfloat/multilingual-e5-small | 1200 | hybryda | 16 | 0,250 | 0,562 | 0,625 | 0,461 |
| BAAI/bge-m3 | 400 | bm25 | 16 | 0,188 | 0,250 | 0,375 | 0,268 |
| BAAI/bge-m3 | 400 | wektor | 16 | 0,875 | 0,969 | 0,969 | 0,927 |
| BAAI/bge-m3 | 400 | hybryda | 16 | 0,500 | 0,688 | 0,938 | 0,652 |
| BAAI/bge-m3 | 800 | bm25 | 16 | 0,125 | 0,312 | 0,438 | 0,266 |
| BAAI/bge-m3 | 800 | wektor | 16 | 0,875 | 0,906 | 0,969 | 0,911 |
| BAAI/bge-m3 | 800 | hybryda | 16 | 0,438 | 0,688 | 0,875 | 0,612 |
| BAAI/bge-m3 | 1200 | bm25 | 16 | 0,125 | 0,375 | 0,500 | 0,280 |
| BAAI/bge-m3 | 1200 | wektor | 16 | 0,812 | 0,906 | 1,000 | 0,880 |
| BAAI/bge-m3 | 1200 | hybryda | 16 | 0,500 | 0,688 | 0,875 | 0,643 |

## Pytania nietrafione przez najlepszy wariant

Najlepszy wariant wg MRR: BAAI/bge-m3, rozmiar 800, tryb wektor (MRR 0,869). Pytania, dla których oczekiwany plik nie jest na pierwszym miejscu:

- (dokladne, pozycja 3) Jaki MAPE ma model LightGBM w prognozie wypożyczeń rowerów miejskich? Oczekiwano: Projekty/Rowery miejskie/wyniki-modeli.md.
- (dokladne, pozycja 2) Jakie segmenty klientów herbaciarni wyszły z k-średnich? Oczekiwano: Projekty/Herbaciarnia/segmentacja-klientow.md.
- (dokladne, pozycja 3) Co się dzieje ze sprzedażą herbaty w tygodniu po Black Friday? Oczekiwano: Projekty/Herbaciarnia/wyniki-prognozy-popytu.md.
- (dokladne, pozycja 3) Jak w raporcie SQL liczę udział powracających klientów? Oczekiwano: Projekty/Herbaciarnia/raport-sprzedazy.sql.
- (dokladne, pozycja 3) Jak działają funkcje okna LAG i LEAD w SQL? Oczekiwano: Notatki/kurs-sql.md.
- (parafraza, pozycja 4) Czemu to, co widać przy domu, nie oddaje tego, co dzieje się na najniższym kawałku terenu? Oczekiwano: Projekty/Sad i pogoda/czujniki-i-kalibracja.md.
- (parafraza, pozycja 3) Dlaczego wynik był zbyt piękny, żeby był prawdziwy, i skąd wzięła się ta podejrzana skuteczność? Oczekiwano: Projekty/Rowery miejskie/wyniki-modeli.md, Notatki/walidacja-modeli.md.

## Domyślny model

Najlepszy prawdziwy model wg MRR: BAAI/bge-m3 (rozmiar 800, tryb wektor, MRR 0,869, recall@1 0,800, recall@5 0,986).
Ten sam model w trybie hybrydowym (RRF, jak w wyszukiwaniu aplikacji): MRR 0,808 (rozmiar 400).
Odrzucanie pytań spoza korpusu przez `trafne` (próg podobieństwa z `PROG_WEKTOR`): spoza 1,000, odrzucone 0,029.
