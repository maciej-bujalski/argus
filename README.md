# ARGUS

Osobisty asystent głosowy i tekstowy, budowany od zera krok po kroku.

## Idea

ARGUS to nie jeden model, tylko **system**: mózg (model językowy) + pamięć + narzędzia + głos.
Mózg da się wymienić, a reszta zostaje. Dlatego zaczynamy od gotowego modelu przez API,
a własne modele dokładamy tam, gdzie ma to sens.

## Struktura

- `backend/`: serwer w Pythonie (FastAPI), pakiet `argus`
- `frontend/`: interfejs HUD (Vite, React, TypeScript, three.js)

## Uruchomienie

Wymaga zalogowanego Claude Code (`claude auth login`) i [uv](https://docs.astral.sh/uv/).

```bash
cd backend && uv sync && uv run python -m argus.serwer
```

Potem otwórz w Chrome: http://127.0.0.1:8765. Rozpoznawanie mowy działa w Chrome i Edge.

- Przycisk mikrofonu albo przytrzymana spacja: jedno polecenie głosowe.
- „Nasłuch Argus”: ARGUS cały czas nasłuchuje i reaguje na swoje imię („Argus, która godzina?”).
- Testy backendu: `make test`
