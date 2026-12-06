# ARGUS

Osobisty asystent, który ma znać „mój świat”: projekty, notatki, dokumenty, plany. Rozmawiasz z nim tekstem
(albo głosem w Chrome), a on odpowiada na bieżąco i pokazuje na ekranie, o czym myśli. Interfejs to HUD
w klimacie filmowych interfejsów science fiction: świecący rdzeń, wokół niego węzły wiedzy, panele z danymi.

![Widok Rdzeń w trybie demo](docs/rdzen.png)

Projekt jest w trakcie budowy. Poniżej to, co działa po etapie 1, i plan reszty.

## Co jest w etapie 1

- **Widok Rdzeń:** trójwymiarowa scena (three.js) z węzłami wiedzy, panele z dziennikiem zdarzeń, fokusem
  i aktywnością z 24 godzin, pasek stanu połączenia.
- **Odpowiedzi strumieniowane:** tekst pojawia się w trakcie pisania przez model, a stan rdzenia
  (Czuwanie, Analiza, Transmisja) idzie z backendu.
- **Świat demo:** wymyślony świat fikcyjnej „Ady Nowak”, żeby wszystko dało się pokazać bez prawdziwych danych.
  Własne dane autora to etap 2.
- **Głos w Chrome:** rozpoznawanie mowy i słowo budzące „Argus” oraz czytanie odpowiedzi na głos
  (wbudowane w przeglądarkę, więc tylko Chrome/Edge).
- **Odporność na awarie:** po zerwaniu połączenia pasek pokazuje „offline” i frontend łączy się ponownie
  co 2 sekundy; mózg niedostępny albo zbyt długie pytanie kończy się komunikatem, a nie zawieszonym ekranem.

Prywatność: rozpoznawanie mowy w Chrome działa w chmurze Google, a w trybie `claude` treść rozmów idzie do
Anthropic. Lokalny głos i lokalny model to etapy 5 i 8; do tego czasu nie traktuj ARGUS-a jak narzędzia
w pełni offline (tryb `--mozg atrapa` nie wysyła nic poza przeglądarką, o ile nie używasz mikrofonu).

Serwer odrzuca połączenia z cudzych stron (kontrola nagłówków `Origin` i `Host`): przyjmuje tylko `localhost`
i `127.0.0.1`.

Czego jeszcze nie ma: pamięci wiedzy, własnych danych, narzędzi i agenta, lokalnego głosu i modelu.

## Wymagania

- [uv](https://docs.astral.sh/uv/) (Python 3.12+ ściąga sam)
- Node 20+
- Chrome (albo Edge), jeśli ma działać głos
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
```

Przy innym porcie Vite też musi wiedzieć, gdzie jest backend: `cd frontend && ARGUS_PORT=9000 npm run dev`.

Serwer słucha tylko na `127.0.0.1`. Po `npm run build` w `frontend/` backend sam podaje zbudowany interfejs
pod adresem http://127.0.0.1:8765, bez Vite.

## Testy

```bash
make test                       # pytest (backend) + vitest (frontend)
cd frontend && npx playwright test   # testy e2e w Chromium (albo: make e2e)
```

Testy e2e same startują backend z atrapą i Vite na osobnych portach (8766/8767 i 5181/5182), więc nie
przeszkadzają włączonemu `make dev`. Zrzut do README: `cd frontend && npm run zrzut`.

## Struktura

```
backend/argus/
  __main__.py   polecenie `argus`, parametry
  serwer.py     FastAPI: /api/zdrowie, /api/swiat, WebSocket /ws
  rozmowa.py    maszyna stanów jednej rozmowy
  mozg.py       MozgClaude (claude -p, strumień) i MozgAtrapa
  swiat.py      model świata i dobór fokusu
  demo.py       generator świata demo
  osobowosc.py  instrukcja systemowa dla modelu
frontend/src/
  App.tsx       układ HUD i obsługa rozmowy
  Scena.tsx     scena 3D (rdzeń, węzły, etykiety)
  polaczenie.ts WebSocket, ponowne łączenie, reduktor zdarzeń
  glos.ts       rozpoznawanie i synteza mowy
frontend/e2e/   testy Playwright
```

## Protokół zdarzeń

Przez WebSocket `/ws` płyną obiekty JSON z polem `typ`.

Z serwera do przeglądarki:

| typ | pola | znaczenie |
|-----|------|-----------|
| `stan` | `stan`: `czuwanie` / `mysle` / `mowie` | zmiana stanu rdzenia |
| `pytanie` | `tekst` | potwierdzenie przyjętego pytania |
| `fokus` | `wezel` | węzeł świata, którego dotyczy pytanie (tylko gdy coś pasuje; przy rozmowie ogólnej brak) |
| `fragment` | `tekst` | kolejny kawałek odpowiedzi |
| `odpowiedz` | `tekst`, `czas_s` | cała odpowiedź i czas jej wygenerowania |
| `dziennik` | `czas`, `tekst`, `rodzaj` | wpis do dziennika zdarzeń |
| `blad` | `tekst` | błąd (mózg niedostępny, pusty albo za długi tekst) |

Z przeglądarki do serwera: `zapytaj` (`tekst`, do 2000 znaków), `reset` (nowa rozmowa), `mowienie_koniec`
(przeglądarka skończyła czytać odpowiedź).

## Plan

1. **Fundament** (ten etap): backend z WebSocketem, widok Rdzeń, strumieniowanie, tryb demo.
2. **Pamięć wiedzy:** pipeline dokumentów, embeddingi, wyszukiwanie, odpowiedzi ze źródłami, raport jakości.
3. **Sieć:** graf wiedzy i widok Sieć; po nim pierwsza publiczna wersja v0.1.
4. **Agent i Live:** narzędzia, bramka zgód, dziennik audytu, widok Live.
5. **Głos lokalny:** rozpoznawanie, słowo budzące i głos bez chmury.
6. **Dane:** metryki aktywności, widok Dane, eksport do Power BI.
7. **Miasto:** widok 3D generowany z danych.
8. **Mózg lokalny:** Ollama jako pełnoprawna alternatywa dla Claude.
9. **Wydanie 1.0:** aplikacja desktopowa i pełna dokumentacja.
