# ARGUS

Osobisty asystent, który ma znać „mój świat”: projekty, notatki, dokumenty, plany. Rozmawiasz z nim tekstem
(albo głosem w Chrome), a on odpowiada na bieżąco i pokazuje na ekranie, o czym myśli. Interfejs to HUD
w klimacie filmowych interfejsów science fiction: świecący rdzeń, wokół niego węzły wiedzy, panele z danymi.

![Widok Rdzeń w trybie demo](docs/rdzen.png)

Projekt jest w trakcie budowy. Poniżej to, co działa po etapach 1 i 2, i plan reszty.

## Co jest w etapie 1

- **Widok Rdzeń:** trójwymiarowa scena (three.js) z węzłami wiedzy, panele z dziennikiem zdarzeń, fokusem
  i aktywnością z 24 godzin, pasek stanu połączenia.
- **Odpowiedzi strumieniowane:** tekst pojawia się w trakcie pisania przez model, a stan rdzenia
  (Czuwanie, Analiza, Transmisja) idzie z backendu.
- **Świat demo:** wymyślony świat fikcyjnej „Ady Nowak”, żeby wszystko dało się pokazać bez prawdziwych danych.
  Własne dane podłącza etap 2 (sekcja „Pamięć wiedzy”).
- **Głos w Chrome:** rozpoznawanie mowy i słowo budzące „Argus” oraz czytanie odpowiedzi na głos
  (wbudowane w przeglądarkę, więc tylko Chrome/Edge).
- **Odporność na awarie:** po zerwaniu połączenia pasek pokazuje „offline” i frontend łączy się ponownie
  co 2 sekundy; mózg niedostępny albo zbyt długie pytanie kończy się komunikatem, a nie zawieszonym ekranem.

Prywatność: rozpoznawanie mowy w Chrome działa w chmurze Google, a w trybie `claude` treść rozmów idzie do
Anthropic. Lokalny głos i lokalny model to etapy 5 i 8; do tego czasu nie traktuj ARGUS-a jak narzędzia
w pełni offline (tryb `--mozg atrapa` nie wysyła nic poza przeglądarką, o ile nie używasz mikrofonu).

Serwer odrzuca połączenia z cudzych stron (kontrola nagłówków `Origin` i `Host`): przyjmuje tylko `localhost`
i `127.0.0.1`.

## Co jest w etapie 2

Pamięć wiedzy: ARGUS indeksuje lokalne dokumenty, wyszukuje w nich i odpowiada z numerowanymi źródłami
(`[1]`, `[2]`). W interfejsie panel źródeł pokazuje fragmenty, z których powstała odpowiedź, a kliknięcie
źródła otwiera cały dokument. Szczegóły i wyniki oceny jakości w sekcji „Pamięć wiedzy” niżej.

Czego jeszcze nie ma: grafu wiedzy, narzędzi i agenta, lokalnego głosu i modelu.

## Pamięć wiedzy

ARGUS odpowiada na podstawie Twoich dokumentów, a nie z pamięci modelu. Pipeline:

1. **Skaner** przechodzi po wskazanych folderach (lista włączeń) i pomija wykluczenia: domyślnie sekrety
   i katalogi techniczne (`.env`, `*.key`, `*.pem`, `credentials*`, `token.*`, `*_token.*`, `.ssh`, `.npmrc`, `*hasl*`, `*pesel*`, `.git`, `node_modules` i podobne)
   oraz własne wzorce z ustawień.
2. **Ekstrakcja** tekstu z plików tekstowych (md, txt, kod), notebooków, PDF i docx (pliki powyżej 5 MB i dowiązania są pomijane).
3. **Maskowanie** danych wrażliwych (PESEL, IBAN, numery kart, e-maile, telefony) oraz sekretów w treści
   (klucze prywatne, `hasło: ...`, `API_KEY = ...`, tokeny typu `sk-`, `ghp_`, JWT) przed zapisem do indeksu.
   To heurystyka: nie zastępuje trzymania sekretów poza folderami z dokumentami.
4. **Fragmenty** (domyślnie do 800 znaków, z podziałem po akapitach i zdaniach, z nagłówkiem dokumentu).
5. **Embeddingi** każdego fragmentu (model BAAI/bge-m3).
6. **Indeks SQLite** z FTS5 (BM25) i wektorami; indeksacja przyrostowa po sumie sha256 pliku, więc przy
   kolejnym starcie przeliczane są tylko nowe i zmienione pliki.
7. **Wyszukiwanie** pytania; dla modeli ze skalibrowanym progiem (bge-m3) trafność ocenia podobieństwo
   wektorowe, a pytania wyraźnie spoza świata zwykle nie dostają źródeł (na zbiorze kontrolnym bge-m3
   odrzuca 3 z 10, patrz Znane ograniczenia).
8. **Odpowiedź** modelu z numerowanymi źródłami `[n]`; w interfejsie panel źródeł z cytatami.

### Własne dokumenty

Domyślnie ARGUS startuje ze światem demo (wymyślone dokumenty „Ady Nowak”). Własne foldery podajesz w
`~/.argus/ustawienia.toml`:

```toml
wlasciciel = "Jan Kowalski"          # opcjonalnie; jak ARGUS ma Cię nazywać
model = "BAAI/bge-m3"                # opcjonalnie; to jest wartość domyślna
wykluczenia = ["*.log", "szkice"]    # opcjonalnie; dochodzą do wykluczeń domyślnych

[[folder]]
sciezka = "~/Dokumenty/projekty"
obszar = "projekty"                  # projekty, wiedza albo kariera

[[folder]]
sciezka = "~/Notatki"
obszar = "wiedza"
```

Nazwy folderów muszą być różne (nazwa jest początkiem ścieżki w indeksie); wzorzec wykluczenia zaczynający
się od `/` (np. `/szkice`) dotyczy tylko korzenia folderu.

Potem `cd backend && uv run argus --no-demo`. Pierwszy start indeksuje wszystko (chwilę trwa), kolejne tylko
zmiany. Indeks leży w `~/.argus/indeks-<model>.sqlite`, np. `indeks-baai-bge-m3.sqlite` (świat demo ma osobny:
`indeks-demo-<model>.sqlite`). Każdy model ma własny plik, więc awaryjny start z prostszymi embeddingami
nie kasuje indeksu głównego modelu.

### Prywatność

Dokumenty, ich fragmenty i embeddingi zostają na Twoim komputerze: tekst jest indeksowany lokalnie,
a model embeddingów działa lokalnie. Indeks leży w `~/.argus/`, poza repozytorium. Do Claude trafiają
wyłącznie fragmenty wybrane do odpowiedzi na dane pytanie (najwyżej 5, każdy do 1200 znaków) razem z pytaniem.
Dane wrażliwe są zamaskowane już w indeksie, a treść fragmentów w prompcie jest oznaczona jako dane, nie
polecenia (ochrona przed wstrzyknięciem instrukcji z dokumentu). W trybie `--mozg atrapa` nic nie wychodzi
poza komputer.

### Model

Domyślny model to BAAI/bge-m3 (~2,2 GB). Pobiera się sam przy pierwszym starcie do cache Hugging Face,
a wymaga zależności z `uv sync --extra ml`. Gdy modelu nie da się załadować (brak biblioteki, brak sieci),
ARGUS wypisuje ostrzeżenie i przechodzi na prosty embedder `hash`: działa, ale wyszukuje wyraźnie gorzej
i nie odrzuca pytań spoza świata.

### Jakość wyszukiwania

Ocena na korpusie demo: 40 pytań (35 z odpowiedzią, 5 spoza korpusu), te same dla każdego wariantu;
recall@k i MRR liczone na plikach. Wszystkie liczby pochodzą z [docs/ocena.md](docs/ocena.md) (rozmiar
fragmentów 800 znaków).

| Wariant | MRR | recall@5 | MRR parafrazy | MRR pytania dokładne |
|---|---|---|---|---|
| **bge-m3, wektor (ustawienie aplikacji)** | **0,869** | **0,986** | **0,911** | 0,833 |
| bge-m3, hybryda (RRF) | 0,775 | 0,943 | 0,612 | 0,912 |
| e5-small, wektor | 0,758 | 0,886 | 0,543 | 0,939 |
| BM25 (słowa kluczowe) | 0,617 | 0,743 | 0,266 | 0,912 |

Odrzucanie pytań spoza korpusu (bge-m3, próg 0,47): na 5 pytaniach, na których dobrano próg, `spoza` = 1,000
(to wynik w próbie). Na zbiorze kontrolnym, czyli 10 nowych pytaniach spoza korpusu dopisanych po ustaleniu
progu, `spoza` = 0,300 (3 z 10), a z 5 nowych pytań z odpowiedzią żadne nie zostało odrzucone.

Znane ograniczenia:

- Próg odrzucania pytań spoza świata nie uogólnia się: na nowych pytaniach bge-m3 odrzuca 3 z 10, więc
  pytanie na temat bliski dokumentom może dostać źródła, które nie pasują.
- Dwa źródła w odpowiedzi mogą pochodzić z tego samego pliku (to osobne fragmenty).
- Ranking wektorowy jest słabszy od hybrydy, gdy pytanie powtarza słowa z dokumentu (MRR 0,833 wobec 0,912);
  wybrałem go, bo jest lepszy na pytaniach sformułowanych innymi słowami (0,911 wobec 0,612).
- Ocena jest na małym, własnym korpusie demo (40 pytań): to porównanie wariantów, a nie gwarancja jakości
  na dowolnych dokumentach.

Ocenę powtarzasz poleceniem `make ocena` (pobiera modele, kilka minut).

## Wymagania

- [uv](https://docs.astral.sh/uv/) (Python 3.12+ ściąga sam)
- Node 20+
- Chrome (albo Edge), jeśli ma działać głos
- Opcjonalnie model embeddingów (`cd backend && uv sync --extra ml`): sentence-transformers i model
  BAAI/bge-m3 (~2,2 GB, pobierany przy pierwszym starcie do cache Hugging Face). Bez niego ARGUS używa
  prostych embeddingów `hash`, wystarczających do trybu demo i testów, ale słabych jakościowo.
- Mózg, do wyboru:
  - zalogowany [Claude Code](https://claude.com/claude-code) (`claude auth login`): ARGUS woła `claude -p`
    na koncie Claude Code osoby, która go uruchamia. Pytania i odpowiedzi trafiają więc do Anthropic,
    a serwer ARGUS-a nasłuchuje tylko na `127.0.0.1`;
  - `--mozg atrapa`: atrapa, która odpowiada kilkoma gotowymi zdaniami. Wystarczy do obejrzenia interfejsu
    i do testów, nie wymaga niczego.

## Uruchomienie

```bash
cd backend && uv sync && cd ../frontend && npm install && cd ..
make dev
```

`make dev` startuje backend (port 8765) i Vite (port 5180). Otwórz http://localhost:5180 w Chrome.

Backend osobno, z opcjami:

```bash
cd backend
uv run argus                    # prawdziwy Claude
uv run argus --mozg atrapa      # bez modelu
uv run argus --model opus       # inny model Claude
uv run argus --port 9000        # inny port
uv run argus --no-demo          # własne dokumenty z ~/.argus/ustawienia.toml (zamiast świata demo)
uv run argus --embedder hash    # bez modelu ML (szybki start, słabsze wyszukiwanie)
uv run argus --katalog ~/inny   # inny katalog na ustawienia i indeks (domyślnie ~/.argus)
```

Przy innym porcie Vite też musi wiedzieć, gdzie jest backend: `cd frontend && ARGUS_PORT=9000 npm run dev`.

Serwer słucha tylko na `127.0.0.1`. Po `npm run build` w `frontend/` backend sam podaje zbudowany interfejs
pod adresem http://127.0.0.1:8765, bez Vite.

## Testy

```bash
make test                       # pytest (backend) + vitest (frontend)
make ocena                      # ocena wyszukiwania, zapis do docs/ocena.md (wolna, pobiera modele)
cd frontend && npx playwright test   # testy e2e w Chromium (albo: make e2e)
```

Testy backendu domyślnie pomijają testy z markerem `model` (wymagają pobranego modelu): `uv run pytest -m model`.

Testy e2e same startują backend z atrapą i Vite na osobnych portach (8766/8767 i 5181/5182), więc nie
przeszkadzają włączonemu `make dev`. Zrzut do README: `cd frontend && npm run zrzut`.

## Struktura

```
backend/argus/
  __main__.py   polecenie `argus`, parametry
  serwer.py     FastAPI: /api/zdrowie, /api/swiat, /api/zrodlo, WebSocket /ws
  rozmowa.py    maszyna stanów jednej rozmowy, wyszukiwanie źródeł przed odpowiedzią
  mozg.py       MozgClaude (claude -p, strumień) i MozgAtrapa
  swiat.py      model świata i dobór fokusu
  demo.py       generator świata demo
  osobowosc.py  instrukcja systemowa dla modelu
  wiedza/       pamięć wiedzy:
    ustawienia.py  ustawienia.toml (foldery, wykluczenia, model)
    skaner.py      przejście po folderach z wykluczeniami
    ekstrakcja.py  tekst z md, txt, kodu, PDF i docx
    filtr.py       maskowanie danych wrażliwych
    fragmenty.py   podział tekstu na fragmenty
    embeddingi.py  embeddery (sentence-transformers i prosty hash)
    indeks.py      indeks SQLite z FTS5 i wektorami, indeksacja przyrostowa
    szukaj.py      BM25, wektory, RRF, próg trafności
    swiat_indeksu.py  węzły świata budowane z indeksu
    ocena.py       recall@k, MRR i generator docs/ocena.md
frontend/src/
  App.tsx       układ HUD i obsługa rozmowy
  Scena.tsx     scena 3D (rdzeń, węzły, etykiety)
  polaczenie.ts WebSocket, ponowne łączenie, reduktor zdarzeń
  glos.ts       rozpoznawanie i synteza mowy
  hud/Zrodla.tsx panel źródeł odpowiedzi i podgląd dokumentu
frontend/e2e/   testy Playwright
```

## Protokół zdarzeń

Przez WebSocket `/ws` płyną obiekty JSON z polem `typ`.

Z serwera do przeglądarki:

| typ | pola | znaczenie |
|-----|------|-----------|
| `stan` | `stan`: `czuwanie` / `mysle` / `mowie` | zmiana stanu rdzenia |
| `pytanie` | `tekst` | potwierdzenie przyjętego pytania |
| `zrodla` | `zrodla`: lista obiektów `nr`, `sciezka`, `obszar`, `naglowek`, `cytat`, `wynik` | fragmenty znalezione w pamięci wiedzy, wysyłane przed fokusem (tylko gdy jest wyszukiwarka) |
| `fokus` | `wezel` | węzeł świata, którego dotyczy pytanie (tylko gdy coś pasuje; przy rozmowie ogólnej brak) |
| `fragment` | `tekst` | kolejny kawałek odpowiedzi |
| `odpowiedz` | `tekst`, `czas_s` | cała odpowiedź i czas jej wygenerowania |
| `dziennik` | `czas`, `tekst`, `rodzaj` | wpis do dziennika zdarzeń |
| `blad` | `tekst` | błąd (mózg niedostępny, pusty albo za długi tekst) |

Poza WebSocketem: `GET /api/zrodlo?sciezka=<ścieżka względna>` zwraca `{sciezka, tekst}` dokumentu
z indeksu (404, gdy go tam nie ma; ścieżka jest tylko kluczem w indeksie, nigdy nie czyta dysku).

Z przeglądarki do serwera: `zapytaj` (`tekst`, do 2000 znaków), `reset` (nowa rozmowa), `mowienie_koniec`
(przeglądarka skończyła czytać odpowiedź).

## Plan

1. **Fundament** (gotowe): backend z WebSocketem, widok Rdzeń, strumieniowanie, tryb demo.
2. **Pamięć wiedzy** (gotowe): pipeline dokumentów, embeddingi, wyszukiwanie, odpowiedzi ze źródłami, raport jakości.
3. **Sieć:** graf wiedzy i widok Sieć; po nim pierwsza publiczna wersja v0.1.
4. **Agent i Live:** narzędzia, bramka zgód, dziennik audytu, widok Live.
5. **Głos lokalny:** rozpoznawanie, słowo budzące i głos bez chmury.
6. **Dane:** metryki aktywności, widok Dane, eksport do Power BI.
7. **Miasto:** widok 3D generowany z danych.
8. **Mózg lokalny:** Ollama jako pełnoprawna alternatywa dla Claude.
9. **Wydanie 1.0:** aplikacja desktopowa i pełna dokumentacja.
