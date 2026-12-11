# ARGUS

Osobisty asystent, który ma znać „mój świat”: projekty, notatki, dokumenty, plany. Rozmawiasz z nim tekstem
albo głosem (Whisper na tym komputerze), a on odpowiada na bieżąco i pokazuje na ekranie, o czym myśli. Interfejs to HUD
w klimacie filmowych interfejsów science fiction: świecący rdzeń, wokół niego węzły wiedzy, panele z danymi.

![Demo: pytanie w Rdzeniu, źródła odpowiedzi i ich podświetlenie w Sieci](docs/demo.gif)

![Widok Rdzeń w trybie demo](docs/rdzen.png)

Wersja 0.1. Działa: rozmowa z dokumentami ze źródłami (Rdzeń), graf wiedzy (Sieć), agent z bramką zgód (Live),
miasto 3D z grafu (Miasto), metryki z eksportem do Power BI (Dane), lokalne rozpoznawanie mowy, kolejka
darmowych modeli w chmurze albo model lokalny (Bielik w Ollamie) oraz telefon i tablet jako aplikacja w sieci
domowej. Nagranie i zrzuty pochodzą z trybu demo (wymyślone dokumenty, atrapa zamiast modelu).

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
Anthropic, a w trybie `router` do dostawców darmowych modeli (opis niżej). Lokalny głos to etap 5; do tego czasu nie traktuj ARGUS-a jak narzędzia w pełni offline
(tryby `--mozg lokalny` (domyślny), `--mozg ollama` i `--mozg atrapa` nie wysyłają nic poza przeglądarką,
o ile nie używasz mikrofonu).

Serwer odrzuca połączenia z cudzych stron (kontrola nagłówków `Origin` i `Host`): przyjmuje tylko `localhost`
i `127.0.0.1`.

## Co jest w etapie 2

Pamięć wiedzy: ARGUS indeksuje lokalne dokumenty, wyszukuje w nich i odpowiada z numerowanymi źródłami
(`[1]`, `[2]`). W interfejsie panel źródeł pokazuje fragmenty, z których powstała odpowiedź, a kliknięcie
źródła otwiera cały dokument. Szczegóły i wyniki oceny jakości w sekcji „Pamięć wiedzy” niżej.

## Co jest w etapie 3

Graf wiedzy i widok **Sieć**: ARGUS buduje z zaindeksowanych dokumentów sieć powiązań (dokumenty, narzędzia,
pojęcia, nazwy własne) i rysuje ją w HUD. Graf powstaje lokalnie, bez żadnych wywołań sieciowych i bez modelu
językowego, tylko z tekstu w indeksie. Po zadaniu pytania źródła odpowiedzi są podświetlone w sieci. Szczegóły
w sekcji „Sieć” niżej.

## Co jest w etapie 4

Agent i widok **Live**. W zakładce Live zlecasz zadanie na kilka kroków (np. „Znajdź w moich dokumentach,
co mam o prognozach, i zapisz krótką notatkę”). ARGUS sam wybiera narzędzia, a każdy krok widać na żywo:
co i po co robi, z jakimi argumentami i jaki dostał wynik.

| narzędzie | co robi | zgoda |
|-----------|---------|-------|
| `szukaj_w_dokumentach` | wyszukiwanie w pamięci wiedzy (to samo co przy pytaniach) | nie |
| `czytaj_dokument` | cały dokument z indeksu (do 4000 znaków) | nie |
| `szukaj_w_wikipedii` | polska Wikipedia: tytuł, wstęp, adres | nie |
| `pobierz_strone` | publiczna strona `https://` jako tekst | nie |
| `zapisz_notatke` | plik Markdown w `~/.argus/workspace/` (bez nadpisywania) | **tak** |

Jak to działa: model w każdym kroku odpowiada jednym obiektem JSON (`narzedzie` + `argumenty` albo
`odpowiedz`). Dzięki temu pętla działa z każdym mózgiem, który zwraca tekst: Darmowe, Bielik i Claude
(cytaty z trybu Lokalny nie wystarczą). Wyniki narzędzi wracają do modelu ogrodzone jak fragmenty dokumentów,
czyli jako dane, a nie polecenia. Ograniczenia: najwyżej 6 kroków, powtórzone wywołanie nie jest wykonywane
drugi raz, zły format odpowiedzi dostaje jedną poprawkę.

Bezpieczeństwo:
- zapis pliku czeka na kliknięcie „Zezwól” w HUD-zie (bez odpowiedzi przez 2 minuty jest odmową);
- `pobierz_strone` przyjmuje tylko `https://` do adresów publicznych: host, który rozwiązuje się na adres
  prywatny, pętlę albo link-local (np. router, 169.254.169.254), jest odrzucany także po przekierowaniu;
- każde użycie narzędzia trafia do `~/.argus/audyt.jsonl` (czas, zadanie, argumenty, wynik, zgoda);
- w trybie Darmowe kroki z wynikami narzędzi idą tylko do dostawców, którzy nie uczą modeli na danych
  (Groq) albo do Bielika.

Na Bieliku zadanie z trzema odczytami i zapisem notatki trwa około 50 s; małe modele czasem wybierają
niepotrzebny krok albo piszą notatkę częściowo z własnej wiedzy, więc oś kroków pokazuje, skąd co pochodzi.

![Widok Live w trybie demo: przykładowe zadania i narzędzia agenta](docs/live.png)

## Co jest w etapie 6

Widok **Dane** i eksport do **Power BI**. ARGUS zapisuje o każdym pytaniu i zadaniu agenta same liczby
(czas, mózg, czas odpowiedzi, liczba źródeł, trafność, długości, narzędzia i statusy kroków) w
`~/.argus/metryki.sqlite`. **Bez treści pytań i odpowiedzi.** Widok Dane pokazuje:
- KPI z 7 dni: pytania, mediana i p90 czasu odpowiedzi, trafienie w świat (odsetek pytań ze źródłami),
  zadania wykonane;
- pytania dziennie z 30 dni (po najechaniu dzień i liczba; pod wykresem tabela);
- czas odpowiedzi wg mózgu, użycie narzędzi agenta (z odmowami i błędami), dokumenty wg obszaru i typu.

Eksport w modelu gwiazdy (CSV, UTF-8 z BOM):

```bash
cd backend
uv run python -m argus.eksport          # Twoje dane -> ~/.argus/eksport (prywatne, poza repo)
uv run python -m argus.eksport --demo   # syntetyczne dane demo -> powerbi/dane
```

Tabele, relacje, miary DAX i strony raportu opisuje [powerbi/README.md](powerbi/README.md). W repo są tylko
syntetyczne dane demo.

![Widok Dane w trybie demo po kilku pytaniach](docs/dane.png)

## Co jest w etapie 7

Widok **Miasto**: świat wiedzy jako miasto 3D (three.js przez react-three-fiber). Dzielnica to obszar
(projekty, wiedza, kariera), budynek to dokument, a wysokość rośnie logarytmicznie z liczbą fragmentów.
Dokumenty z jednego folderu stoją obok siebie. W środku stoi wieża ARGUS-a, a na skraju antena
„internet”. Źródła ostatniej odpowiedzi świecą na czerwono. Gdy agent czyta dokument albo sięga do
internetu, z wieży leci tam dron: czerwony w trakcie kroku, przerywana linia po nim. Kliknięcie
budynku pokazuje dokument w podglądzie. Układ liczy czysta funkcja `ukladMiasta` (testy: brak nakładania,
budynki w swojej dzielnicy, powtarzalność).

![Widok Miasto w trybie demo: trzy dzielnice, wieża ARGUS i antena internetu](docs/miasto.png)

## Co jest w etapie 5

**Lokalne rozpoznawanie mowy.** Na Macu z procesorem Apple ARGUS rozpoznaje mowę Whisperem przez MLX
(`mlx-community/whisper-large-v3-turbo-q4`, ~0,5 GB), więc dźwięk nie opuszcza komputera. Wcześniej
rozpoznawaniem zajmował się Chrome w chmurze Google.
- Przeglądarka nagrywa mikrofon, sama wykrywa początek i koniec wypowiedzi (głośność z progiem
  dopasowanym do szumu tła) i wysyła surowe próbki (float32, 16 kHz) na `POST /api/rozpoznaj`.
- Na M4 Pro zdanie trwa ok. 0,5 s po załadowaniu modelu. Model ładuje się w tle przy starcie serwera.
- Nasłuch reaguje tylko na zdania ze słowem „Argus” (samo „Argus” czeka na następną wypowiedź).
  Spacja albo przycisk mikrofonu słucha jednego zdania bez słowa budzącego.
- Gdy ARGUS mówi, mikrofon jest ignorowany, żeby nie słyszał sam siebie.
- Odrzucane są typowe „halucynacje” Whispera na ciszy (np. „Dziękuję za uwagę”, „Napisy…”).

```bash
cd backend && uv sync --extra glos     # mlx-whisper; model pobiera się przy pierwszym użyciu
uv run argus                           # --rozpoznawanie auto (domyślnie): Whisper, jeśli zainstalowany
uv run argus --rozpoznawanie przegladarka   # po staremu: Web Speech API w Chrome
```

Na innym sprzęcie niż Mac z procesorem Apple (albo bez `--extra glos`) zostaje rozpoznawanie w Chrome.
Mowa ARGUS-a to nadal synteza przeglądarki (na macOS polski głos systemowy działa bez internetu).

Czego jeszcze nie ma: własnego głosu ARGUS-a i aplikacji desktopowej.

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
polecenia (ochrona przed wstrzyknięciem instrukcji z dokumentu). W trybach `--mozg lokalny` (domyślny),
`--mozg ollama` i `--mozg atrapa` nic nie wychodzi poza komputer. W trybie `--mozg router` pytania z fragmentami
dokumentów idą tylko do Groqa (według regulaminu nie uczy modeli na danych z API) albo do Bielika na tym
komputerze; Gemini, Mistral i OpenRouter w darmowych planach mogą uczyć się na danych, więc dostają tylko
pytania bez dokumentów.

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

## Sieć

![Widok Sieć w trybie demo: wybrany dokument i podświetlone źródła odpowiedzi](docs/siec.png)

Widok Sieć pokazuje graf wiedzy z indeksu. Węzły to **byty**, krawędzie to **relacje**.

Byty (pięć rodzajów):

- **grupa**: podfolder drugiego poziomu (np. „Rowery miejskie” w „Projekty”) albo folder najwyższego poziomu,
  w którym leżą luźne pliki (np. „Notatki”);
- **dokument**: jeden plik z indeksu (małe, prawie jednakowe węzły; wyróżniają się grupy i częste byty);
- **narzędzie**: technologia z wbudowanego słownika (Python, SQL, dbt, Docker i podobne), znajdowana jako
  całe słowo, więc „SQL” nie trafia w „PostgreSQL”, a „Git” w „GitHub”;
- **pojęcie**: fraza do trzech słów, wybrana przez TF-IDF, z odmianą sprowadzoną do jednego klucza
  (pierwsze 5 liter każdego słowa), więc „prognoza” i „prognozie” to jedno pojęcie, a nazwą jest najczęstsza forma;
- **nazwa własna**: skrót zapisany wielkimi literami, który występuje w co najmniej dwóch dokumentach
  (np. KPI, PSE).

Relacje: `zawiera` (grupa i dokument), `odwoluje_sie` (link między dokumentami), `uzywa` (dokument i narzędzie),
`wspomina` (dokument i pojęcie albo nazwa), `podobny` (dwa dokumenty o podobnej treści, liczone z uśrednionych embeddingów fragmentów)
oraz `wspolwystepuje` (dwa byty często razem w tych samych dokumentach).

Graf buduje się przy starcie z samego indeksu (który ma już zamaskowane dane wrażliwe), deterministycznie:
ten sam indeks daje ten sam JSON. Do aplikacji trafia przez `GET /api/graf`
(`{byty, relacje, statystyki}`). Świat demo daje 201 bytów i 402 relacje (35 dokumentów), tyle, ile wypisuje
log startowy. Powyżej 300 bytów graf jest przycinany do najważniejszych, a liczba pominiętych trafia
do `statystyki.pominiete_byty`.

Układ: każda grupa startuje w swoim miejscu na okręgu, jej dokumenty wokół niej, a pozostałe byty przy swoich
dokumentach; potem ForceAtlas2 (tryb LinLog) i usunięcie nakładania węzłów (noverlap). Układ jest powtarzalny,
więc z oddali widać skupiska grup z podpisami. Z oddali płótno pokazuje tylko krawędzie `zawiera`, `podobny`
i `odwoluje_sie` oraz podpisy kilku najważniejszych bytów; podpisy narzędzi, pojęć i dokumentów pojawiają się
po przybliżeniu, a pozostałe krawędzie po najechaniu lub wybraniu bytu (albo po włączeniu „Wszystkie powiązania”).

W widoku: filtry rodzajów bytów, wyszukiwarka, panel „Wybrany byt” z sąsiadami i przyciskiem „Podgląd”
dokumentu, podświetlenie dokumentów, z których powstała ostatnia odpowiedź, przyciski +/−/„Dopasuj”, legenda
kolorów i Esc do odznaczenia bytu. Klik w podpis skupiska przybliża kamerę na tę grupę.

### Jakość wyciągania bytów

Ocena na 10 dokumentach demo i 121 oczekiwanych bytach, które spisałem przed uruchomieniem ekstrakcji
(po przebiegu poprawiłem tylko etykiety niezgodne z tekstem). Liczby pochodzą z
[docs/ocena_grafu.md](docs/ocena_grafu.md), uśrednione po dokumentach.

| Wariant | Precyzja | Pełność | F1 |
|---|---|---|---|
| słownik narzędzi | 0,967 | 0,256 | 0,381 |
| słownik + frazy (pojęcia) | 0,452 | 0,323 | 0,374 |
| **słownik + frazy + skróty (ustawienie aplikacji)** | 0,516 | 0,435 | **0,467** |

Znane ograniczenia:

- Pojęcia wybiera TF-IDF, więc ARGUS nie rozumie znaczenia: łapie często powtarzane frazy, a gubi
  zwroty ważne, ale rzadkie, i dorzuca wyrazy pospolite („klientów”, „rozmowa”). Precyzja pełnego wariantu to
  zaledwie 0,516.
- Skróty rozpoznaję tylko zapisane wielkimi literami i tylko gdy są w co najmniej dwóch dokumentach;
  „dbt” czy „pandas” łapie słownik, ale nieznany skrót małymi literami albo występujący raz przepada.
- Graf ma limit 300 bytów; przy większym świecie reszta jest pomijana.
- Ocena to jedna osoba i 10 dokumentów: liczby są orientacyjne, a nie gwarancją na innych danych. Moje listy
  pomijają część narzędzi, które są w tekście, więc precyzja jest trochę zaniżona.
- Odmiana zmieniająca się przed 5. literą słowa rozdziela pojęcie na dwa (np. „grupa” i „grupę”).

Ocenę powtarzasz poleceniem `uv run python -m argus.graf.ocena` (w `backend/`).

## Wymagania

- [uv](https://docs.astral.sh/uv/) (Python 3.12+ ściąga sam)
- Node 20+
- Chrome (albo Edge), jeśli ma działać głos; na Macu z procesorem Apple opcjonalnie lokalny Whisper
  (`uv sync --extra glos`, model ~0,5 GB)
- Opcjonalnie model embeddingów (`cd backend && uv sync --extra ml`): sentence-transformers i model
  BAAI/bge-m3 (~2,2 GB, pobierany przy pierwszym starcie do cache Hugging Face). Bez niego ARGUS używa
  prostych embeddingów `hash`, wystarczających do trybu demo i testów, ale słabych jakościowo.
- Mózg, do wyboru:
  - `--mozg lokalny` (domyślny): bez modelu językowego. Odpowiada najtrafniejszymi zdaniami ze znalezionych
    fragmentów (wybiera zdanie z największą liczbą wspólnych słów z pytaniem) z przypisami [n]. Nie rozumie
    pytania i nie odpowiada z ogólnej wiedzy, ale nic nie wysyła i nie zużywa żadnych limitów;
  - `--mozg ollama`, zainstalowana [Ollama](https://ollama.com) z pobranym modelem: prawdziwy model językowy
    uruchomiony na tym komputerze, bez internetu i limitów. Domyślnie polski Bielik 11B
    (`ollama pull SpeakLeash/bielik-11b-v2.3-instruct:Q4_K_M`, ~6,7 GB, wygodnie działa od 16 GB RAM).
    Na Macu z M-procesorem pierwsza odpowiedź trwa ok. 12 s (ładowanie modelu), kolejne kilka sekund.
    Bywa, że powoła się na przypis, którego nie ma w źródłach, więc warto zerknąć do panelu źródeł;
  - `--mozg router`, klucze API w `~/.argus/klucze.json`: darmowe modele w chmurze pytane po kolei
    (Groq, Gemini, Mistral, OpenRouter, na końcu Bielik, jeśli Ollama działa). Gdy dostawca odpowie
    błędem 429 (limit wyczerpany), router przechodzi do następnego i przez czas z nagłówka `Retry-After`
    (bez nagłówka 15 minut) go pomija. Rozmowa ma wspólną historię, więc po przełączeniu kolejny model
    zna poprzednie pytania. W dzienniku HUD-a widać, kto odpowiedział i dlaczego nastąpiło przełączenie.
    Wystarczy jeden klucz, np. z [Groq](https://console.groq.com) (darmowy, bez karty):

    ```json
    {"groq": "gsk_...", "gemini": {"klucz": "AIza...", "model": "gemini-flash-lite-latest"}}
    ```

    Zamiast pliku można użyć zmiennych `GROQ_API_KEY`, `GEMINI_API_KEY`, `MISTRAL_API_KEY`,
    `OPENROUTER_API_KEY`. Limity darmowych planów często się zmieniają, dlatego router nie zakłada żadnych
    liczb, tylko reaguje na odmowę;
  - `--mozg claude`, zalogowany [Claude Code](https://claude.com/claude-code) (`claude auth login`): ARGUS woła `claude -p`
    na koncie Claude Code osoby, która go uruchamia. Pytania i odpowiedzi trafiają więc do Anthropic,
    a serwer ARGUS-a nasłuchuje tylko na `127.0.0.1`;
  - `--mozg atrapa`: atrapa, która odpowiada kilkoma gotowymi zdaniami. Wystarczy do obejrzenia interfejsu
    i do testów, nie wymaga niczego.

  Mózg można też zmienić w HUD-zie (przyciski Lokalny / Darmowe / Bielik / Claude nad polem polecenia). Niedostępny
  mózg jest wyłączony, a po najechaniu mówi dlaczego (np. Ollama nie działa, brakuje modelu albo kluczy API). Wybór
  działa od kolejnego pytania i jest zapamiętany w `~/.argus/mozg.json`; flaga `--mozg` przy starcie
  ma przed nim pierwszeństwo.

## Uruchomienie

```bash
cd backend && uv sync && cd ../frontend && npm install && cd ..
make dev
```

`make dev` startuje backend (port 8765) i Vite (port 5180). Otwórz http://localhost:5180 w Chrome.

Backend osobno, z opcjami:

```bash
cd backend
uv run argus                    # mózg lokalny (cytuje Twoje dokumenty, bez modelu)
uv run argus --mozg router      # darmowe modele po kolei (klucze w ~/.argus/klucze.json)
uv run argus --mozg ollama      # Bielik 11B w Ollamie (lokalnie, bez limitów)
uv run argus --mozg ollama --model llama3.2  # inny model z Ollamy
uv run argus --mozg claude      # prawdziwy Claude (zużywa limit subskrypcji)
uv run argus --mozg atrapa      # gotowe zdania, do testów
uv run argus --mozg claude --model opus  # inny model Claude
uv run argus --port 9000        # inny port
uv run argus --no-demo          # własne dokumenty z ~/.argus/ustawienia.toml (zamiast świata demo)
uv run argus --embedder hash    # bez modelu ML (szybki start, słabsze wyszukiwanie)
uv run argus --katalog ~/inny   # inny katalog na ustawienia i indeks (domyślnie ~/.argus)
```

Przy innym porcie Vite też musi wiedzieć, gdzie jest backend: `cd frontend && ARGUS_PORT=9000 npm run dev`.

Serwer słucha tylko na `127.0.0.1`. Po `npm run build` w `frontend/` backend sam podaje zbudowany interfejs
pod adresem http://127.0.0.1:8765, bez Vite.

### Telefon i tablet

HUD ma układ na wąskie ekrany: poniżej 1100 px panele układają się pod rdzeniem, a strona przewija się
w pionie. Można go dodać do ekranu głównego (manifest PWA, ikona ARGUS-a).

Żeby otworzyć ARGUS-a na telefonie w tej samej sieci Wi-Fi:

```bash
cd frontend && npm run build && cd ../backend
uv run argus --no-demo --siec-domowa
```

Przy starcie ARGUS wypisuje adres w rodzaju `http://192.168.1.20:8765/?klucz=…`. Klucz jest losowy, leży
w `~/.argus/klucz_dostepu` (prawa tylko dla właściciela) i nie zmienia się między uruchomieniami. Telefon
podaje go raz, dostaje ciasteczko (HttpOnly, SameSite=Strict, przez HTTPS także Secure) i dalej działa bez
klucza w adresie. Bez klucza każde zapytanie z innego urządzenia dostaje 401, a WebSocket jest zamykany.
Komputer, na którym działa ARGUS, klucza nie potrzebuje.

### Telefon jako aplikacja (HTTPS)

Bez szyfrowania przeglądarka telefonu nie da mikrofonu i nie zainstaluje HUD-a jako aplikacji. Z flagą `--https`
ARGUS tworzy w `~/.argus/tls` własny mały urząd certyfikacji i podpisuje nim certyfikat dla adresu komputera
w sieci (wszystko przez `openssl`, klucze z prawami tylko dla właściciela):

```bash
uv run argus --no-demo --siec-domowa --https
```

Jednorazowo na telefonie:

1. Otwórz adres `https://…/?klucz=…` wypisany przy starcie. Przeglądarka ostrzeże o nieznanym certyfikacie:
   przejdź dalej (to jeszcze nie jest zaufane połączenie, ale klucz już działa).
2. Pobierz `https://<adres>:8765/certyfikat-argus.crt` i zainstaluj go jako zaufany:
   - **iPhone / iPad**: Ustawienia → Pobrany profil → Instaluj, potem Ustawienia → Ogólne → To urządzenie →
     Ustawienia zaufania certyfikatów → włącz „ARGUS”;
   - **Android**: Ustawienia → Bezpieczeństwo → Szyfrowanie i dane logowania → Zainstaluj certyfikat → Certyfikat CA.
3. Otwórz adres jeszcze raz (już bez ostrzeżenia) i dodaj do ekranu głównego: Safari → Udostępnij →
   „Do ekranu początkowego”, Chrome → menu → „Zainstaluj aplikację”.

Od tej pory ARGUS na telefonie otwiera się z ikony, na pełnym ekranie, z mikrofonem (rozpoznaje Whisper na
komputerze, dźwięk nie wychodzi z sieci domowej). Service worker trzyma w pamięci tylko wygląd HUD-a, nigdy
odpowiedzi `/api`: gdy komputer jest wyłączony, aplikacja otwiera się i pokazuje stan „rozłączony”.

Certyfikat serwera ważny jest 397 dni i odnawia się sam (także gdy zmieni się adres komputera w sieci); urząd
zostaje ten sam, więc telefonu nie trzeba konfigurować drugi raz. Urząd ma ograniczenie nazw (Name Constraints):
podpisze tylko adresy prywatne (192.168.x.x, 10.x.x.x, 172.16–31.x.x, 100.64/10), `localhost` i nazwy `.local`,
więc nawet z jego kluczem nie da się podrobić certyfikatu obcej strony. Klucz (`~/.argus/tls/urzad.key`)
i tak zostaje na komputerze z prawami tylko dla właściciela; usunięcie
katalogu `~/.argus/tls` i certyfikatu z telefonu cofa wszystko. Poza domem ARGUS nie jest dostępny (to celowe:
asystent zna Twoje dokumenty).

## ARGUS w chmurze

Żeby ARGUS działał zawsze, także poza domem i przy wyłączonym Macu, może stać na darmowym serwerze
w chmurze. Telefon, tablet i Mac otwierają go wtedy jak aplikację, z tym samym HUD-em. Koszt: 0 zł.

```
iPhone / iPad / Mac ──Tailscale (prywatna sieć)──> serwer: tailscale serve (HTTPS *.ts.net)
                                                        └─> ARGUS --chmura na 127.0.0.1:8765 (Docker)
Mac ──argus-synchronizuj (rsync po Tailscale SSH)──> ~/.argus/dokumenty na serwerze
```

- **Serwer:** Oracle Cloud Always Free (maszyna Ampere A1, ARM, Ubuntu). ARGUS w Dockerze, `restart: always`.
- **Dostęp tylko z moich urządzeń.** Serwer nie ma publicznego portu ARGUS-a. `tailscale serve` wystawia go
  w prywatnym tailnecie z prawdziwym certyfikatem (Let's Encrypt), więc na telefonie nie trzeba instalować
  własnego certyfikatu. Do tego ARGUS wpuszcza tylko loginy Tailscale z listy `dozwoleni`
  (nagłówek `Tailscale-User-Login`, który dokleja serve); bez loginu odpowiada tylko `/api/zdrowie`.
- **Mózg:** Darmowe (Groq, Gemini, Mistral, OpenRouter) i Lokalny. Bielik i Claude są w HUD wyszarzone:
  Bielik potrzebuje mocnej karty graficznej, a Claude zalogowanego CLI.
- **Mowa:** faster-whisper na CPU serwera (`--rozpoznawanie faster-whisper`, domyślnie w chmurze) albo,
  świadomie, Whisper w Groq (`--rozpoznawanie groq`: nagrania wychodzą do Groq, który nie uczy na danych).
- **Dokumenty:** `argus-synchronizuj` na Macu wysyła na serwer tylko pliki, które skaner indeksu i tak by
  przeczytał (te same wykluczenia: bez `.env`, kluczy, haseł, dowiązań, plików powyżej 5 MB). Na serwerze
  folder jest lustrem. Potem restart kontenera (indeksacja przyrostowa) i kopia `~/.argus` z serwera
  do `~/.argus/kopia-chmury/<data>` na Macu. Folder wykreślony z ustawień znika też z serwera.

### Postawienie serwera

1. Załóż konto Oracle Cloud (Always Free; karta tylko do weryfikacji) i utwórz maszynę *VM.Standard.A1.Flex*
   z Ubuntu (2 rdzenie, 12 GB RAM wystarczą). Załóż konto Tailscale i w panelu włącz
   *DNS → HTTPS Certificates*.
2. Na serwerze (przez SSH z panelu Oracle):

   ```bash
   curl -fsSL https://raw.githubusercontent.com/maciej-bujalski/argus/main/deploy/postaw.sh | bash
   ```

   Skrypt instaluje Dockera i Tailscale (poprosi o zalogowanie), buduje kontener, włącza `tailscale serve`
   i wypisuje adres, np. `https://argus.twoj-tailnet.ts.net`. Można go uruchamiać ponownie: aktualizuje kod.
3. Klucze API na serwerze: `~/.argus/klucze.json` (np. `{"groq": "...", "gemini": "..."}`, `chmod 600`).
4. Na Macu dopisz do `~/.argus/ustawienia.toml` (adres i login wypisał skrypt):

   ```toml
   [chmura]
   adres = "argus.twoj-tailnet.ts.net"
   dozwoleni = ["ty@example.com"]
   ```

   i wyślij dokumenty: `cd backend && uv run argus-synchronizuj` (podgląd poleceń: `--na-sucho`).
   Synchronizację można puszczać ręcznie albo co godzinę: `uv run argus-synchronizuj --harmonogram` zapisuje
   zadanie launchd i wypisuje polecenie `launchctl`, które je włącza (działa, gdy Mac jest włączony). Domyślna
   reguła Tailscale SSH (`check`) co kilkanaście godzin prosi o ponowne zalogowanie w przeglądarce, więc
   do synchronizacji w tle zmień w panelu Tailscale (Access controls → ssh) akcję na `accept` dla
   własnych urządzeń. Kopia z serwera trafia do `~/.argus/kopia-chmury/<data>` (ostatnie 7 dni) i nigdy
   nie jest kasowana przez synchronizację.

### Aplikacja na iPhonie, iPadzie i Macu

- **iPhone / iPad:** zainstaluj Tailscale i zaloguj się tym samym kontem. W Safari otwórz adres serwera,
  potem Udostępnij → „Do ekranu początkowego”. ARGUS otwiera się z ikony, na pełnym ekranie, z mikrofonem.
  W ustawieniach Tailscale włącz „VPN na żądanie”, żeby połączenie wstawało samo.
- **Mac:** Tailscale z App Store, potem Safari → Plik → „Dodaj do Docka” (macOS 14 lub nowszy). ARGUS jest
  wtedy osobną aplikacją z ikoną i własnym oknem, bez paska przeglądarki.

Gdy serwer nie działa, aplikacja się otwiera i pokazuje stan „rozłączony”; lokalny ARGUS na Macu
(`make dev`) działa jak wcześniej.

### Ryzyka darmowego planu

- Oracle może odebrać darmową maszynę, która przez 7 dni prawie nie używa procesora (95. percentyl poniżej 20%).
  ARGUS nie generuje sztucznego obciążenia. Odtworzenie: nowa maszyna, `postaw.sh`, skopiowanie
  ostatniej kopii z `~/.argus/kopia-chmury/<data>` z Maca z powrotem i `argus-synchronizuj` (kilkanaście minut).
- Limity Always Free bywają zmieniane; projekt zakłada 2 rdzenie i 12 GB RAM. Pierwszy start pobiera
  modele (embeddingi bge-m3 i Whisper small, razem kilka GB) i indeksuje dokumenty.
- Jeśli bge-m3 na 2 rdzeniach indeksuje za wolno, w ustawieniach na Macu wpisz mniejszy model
  (`model = "intfloat/multilingual-e5-small"`, porównanie w [docs/ocena.md](docs/ocena.md)).

## Testy

```bash
make test                       # pytest (backend) + vitest (frontend)
make ocena                      # ocena wyszukiwania, zapis do docs/ocena.md (wolna, pobiera modele)
cd frontend && npx playwright test   # testy e2e w Chromium (albo: make e2e)
```

Testy backendu domyślnie pomijają testy z markerem `model` (wymagają pobranego modelu): `uv run pytest -m model`.

Zestawy: 690 testów backendu (pytest), 160 testów jednostkowych frontendu (vitest) i 15 testów e2e (Playwright).

Testy e2e same startują backend z atrapą i Vite na osobnych portach (8766/8767 i 5181/5182), więc nie
przeszkadzają włączonemu `make dev`. Zrzuty i GIF do README
(`docs/rdzen.png`, `docs/siec.png`, `docs/live.png`, `docs/miasto.png`, `docs/dane.png`, `docs/demo.gif`;
tryb demo, GIF wymaga `ffmpeg`): `cd frontend && npm run zrzut`.

## Struktura

```
backend/argus/
  __main__.py   polecenie `argus`, parametry
  serwer.py     FastAPI: /api/zdrowie, /api/swiat, /api/zrodlo, /api/graf, WebSocket /ws
  glos/rozpoznawanie.py  rozpoznawanie mowy (Whisper przez MLX, faster-whisper, Groq), dekodowanie nagrań, filtr halucynacji
  dostep.py     tryb --siec-domowa: klucz dostępu dla telefonu i tabletu
  tls.py        tryb --https: własny urząd certyfikacji i certyfikat serwera (openssl)
  chmura.py     tryb --chmura: dostęp tylko dla loginów Tailscale z listy
  synchronizacja.py  argus-synchronizuj: dokumenty z Maca na serwer (rsync), ustawienia serwera, kopia
  rozmowa.py    maszyna stanów jednej rozmowy, wyszukiwanie źródeł przed odpowiedzią
  mozg.py       MozgLokalny (cytaty bez modelu), MozgOllama (/api/chat, strumień), MozgClaude (claude -p) i MozgAtrapa
  router.py     MozgOpenAI (API zgodne z OpenAI, strumień SSE) i MozgRouter (kolejka darmowych modeli)
  wybor_mozgu.py  które mózgi są dostępne, aktualny wybór i jego zapis w ~/.argus/mozg.json
  swiat.py      model świata i dobór fokusu
  demo.py       generator świata demo
  osobowosc.py  instrukcja systemowa dla modelu
  metryki.py    metryki użycia (etap 6): pytania i zadania jako liczby w ~/.argus/metryki.sqlite
  eksport.py    eksport do Power BI (model gwiazdy w CSV) i syntetyczne dane demo
  agent/        agent (etap 4):
    narzedzia.py   narzędzia, ochrona przed SSRF, HTML na tekst
    petla.py       pętla kroków (JSON), parsowanie, limit kroków
    sesja.py       agent w połączeniu WebSocket: zgody z HUD-a, zatrzymanie
    audyt.py       dziennik audytu ~/.argus/audyt.jsonl
  graf/         graf wiedzy (etap 3):
    model.py       Byt, Relacja, Graf i zapis do JSON
    slownik.py     słownik narzędzi i aliasów
    struktura.py   grupy, dokumenty, linki, narzędzia
    frazy.py       pojęcia (TF-IDF), nazwy-skróty, współwystępowanie
    budowa.py      podobieństwo dokumentów, zbudowanie grafu, limit bytów
    ocena.py       ocena wyciągania bytów, generator docs/ocena_grafu.md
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
  glos.ts       rozpoznawanie (Web Speech) i synteza mowy
  glosLokalny.ts nagrywanie, wykrywanie mowy, wysyłka do Whispera (/api/rozpoznaj)
  hud/Zrodla.tsx panel źródeł odpowiedzi i podgląd dokumentu
  miasto/       widok Miasto: uklad.ts (dzielnice, budynki, cele dronów), Miasto.tsx (scena 3D, panel opisu)
  dane/Dane.tsx widok Dane: kafle KPI i wykresy SVG z /api/metryki
  live/Live.tsx widok Live: oś kroków agenta, prośba o zgodę, panel narzędzi
  siec/         widok Sieć (Sigma): graf.ts (logika), Siec.tsx (płótno), Panele.tsx (filtry, wybrany byt)
frontend/e2e/   testy Playwright
deploy/         serwer w chmurze: Dockerfile, compose.yaml, postaw.sh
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
| `mozg` | `aktualny`, `opcje`: lista obiektów `nazwa`, `etykieta`, `opis`, `dostepny`, `powod` | mózg tego połączenia i mózgi do wyboru (przy połączeniu i po zmianie) |
| `zadanie_start` | `id`, `tekst` | agent przyjął zadanie |
| `zadanie_krok` | `id`, `nr`, `mysl`, `narzedzie`, `argumenty`, `status` (`trwa` / `czeka` / `ok` / `blad` / `odmowa`), `wynik` | krok agenta (ten sam `nr` przychodzi ponownie z wynikiem) |
| `zgoda_prosba` | `id`, `zadanie`, `krok`, `narzedzie`, `argumenty`, `opis` | krok ryzykowny czeka na decyzję |
| `zadanie_koniec` | `id`, `odpowiedz`, `kroki`, `czas_s` | zadanie wykonane |
| `zadanie_blad` | `id`, `tekst` | zadanie przerwane (limit kroków, błąd modelu, zatrzymanie) |

Poza WebSocketem: `GET /api/glos` mówi, którego rozpoznawania mowy używać (`whisper` albo `przegladarka`),
`POST /api/rozpoznaj` przyjmuje surowe próbki float32 16 kHz mono (do 30 s) i zwraca `{tekst, czas_s}`,
`GET /api/metryki` zwraca metryki dla widoku Dane (`kpi`, `pytania_dziennie`, `mozgi`,
`narzedzia`, `swiat`), `GET /api/graf` zwraca graf wiedzy (`byty`, `relacje`, `statystyki`), a `GET /api/zrodlo?sciezka=<ścieżka względna>` zwraca `{sciezka, tekst}` dokumentu
z indeksu (404, gdy go tam nie ma; ścieżka jest tylko kluczem w indeksie, nigdy nie czyta dysku).

Z przeglądarki do serwera: `zapytaj` (`tekst`, do 2000 znaków), `reset` (nowa rozmowa), `mowienie_koniec`
(przeglądarka skończyła czytać odpowiedź), `mozg` (`nazwa`: zmiana mózgu od kolejnego pytania; nie w trakcie
odpowiedzi), `zadanie` (`tekst`: zadanie dla agenta), `zgoda` (`id`, `decyzja`: true/false),
`zadanie_stop` (zatrzymanie po bieżącym kroku).

## Plan

1. **Fundament** (gotowe): backend z WebSocketem, widok Rdzeń, strumieniowanie, tryb demo.
2. **Pamięć wiedzy** (gotowe): pipeline dokumentów, embeddingi, wyszukiwanie, odpowiedzi ze źródłami, raport jakości.
3. **Sieć** (gotowe): lokalny graf wiedzy i widok Sieć; wersja v0.1.
4. **Agent i Live** (gotowe): narzędzia, bramka zgód, dziennik audytu, widok Live.
5. **Głos lokalny** (rozpoznawanie gotowe): Whisper na tym komputerze, słowo budzące; własny głos później.
6. **Dane** (gotowe): metryki użycia, widok Dane, eksport do Power BI.
7. **Miasto** (gotowe): widok 3D generowany z grafu wiedzy, drony agenta.
8. **Mózg lokalny** (w toku): Bielik w Ollamie i kolejka darmowych modeli (`--mozg router`) już działają; dalej własny głos ARGUS-a.
9. **Chmura** (gotowe, czeka na pierwszy serwer): ARGUS na darmowym serwerze za Tailscale, aplikacja z ikony
   na iPhonie, iPadzie i Macu, synchronizacja dokumentów.
10. **Wydanie 1.0:** pełna dokumentacja i własny głos.
