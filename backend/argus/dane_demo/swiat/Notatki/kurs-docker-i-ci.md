# Docker i CI: ściąga

## Docker w pigułce

Obraz to szablon, kontener to uruchomiona instancja. Plik `Dockerfile` opisuje kroki budowy. Każda instrukcja tworzy warstwę i warstwy są buforowane, więc kolejność ma znaczenie: najpierw kopiuję `pyproject.toml` i instaluję zależności, dopiero potem kod, żeby zmiana jednej linii nie unieważniała instalacji bibliotek.

Dobre praktyki:

- obraz bazowy `python:3.12-slim` zamiast pełnego (mniej o około 700 MB),
- uruchamiać proces jako użytkownik bez uprawnień administratora,
- plik `.dockerignore` z katalogami `.git`, `.venv` i danymi,
- budowa wieloetapowa (multi-stage): w pierwszym etapie kompiluję zależności, w drugim kopiuję tylko wynik.

## docker compose

Plik `compose.yaml` opisuje zestaw usług: aplikacja, baza danych, kolejka. Przykład z projektu sklepu: PostgreSQL z wolumenem, Metabase na porcie 3000 i skrypt ładujący dane, który czeka na zdrowie bazy (`depends_on` z warunkiem `service_healthy`).

## Ciągła integracja

Na GitHubie używam GitHub Actions. Przepływ pracy dla projektu w Pythonie:

1. checkout kodu,
2. instalacja `uv` i zależności z blokadą wersji,
3. `ruff check` i `ruff format --check`,
4. `pytest` z pokryciem,
5. opcjonalnie budowa obrazu Dockera.

Cache zależności skraca przebieg z 2 minut 40 sekund do 55 sekund.

## Sekrety

Klucze i hasła nigdy nie trafiają do repozytorium. W Actions trzymam je w sekretach repozytorium i przekazuję przez zmienne środowiskowe. Lokalnie plik `.env` jest dodany do `.gitignore`. Warto zainstalować skaner sekretów jako hook przed commitem.

## Czego jeszcze nie umiem

Orkiestracja w Kubernetesie to dla mnie na razie teoria. Wystarczy mi świadomość, jak działa: pod, wdrożenie, usługa. Praktyka dopiero, gdy będzie potrzebna w pracy.
