# ARGUS na serwerze w chmurze (linux/arm64 na Oracle Ampere). Na amd64 też zadziała, ale pip pobierze
# torch z CUDA (kilka GB więcej), bo projekt nie przypina wersji CPU.
# Budowa: docker compose -f deploy/compose.yaml up -d --build (robi to deploy/postaw.sh).

# 1. HUD: zbudowany frontend (statyczne pliki w frontend/dist)
FROM node:22-slim AS hud
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# 2. Backend z modelem embeddingów i rozpoznawaniem mowy na CPU
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.12 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy \
    # modele (embeddingi, Whisper) w wolumenie: pobierają się raz, nie przy każdej budowie
    HF_HOME=/dane/hf \
    HOME=/tmp \
    PYTHONUNBUFFERED=1
WORKDIR /app/backend
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project --extra ml --extra serwer
COPY backend/ ./
RUN uv sync --frozen --no-dev --extra ml --extra serwer
COPY --from=hud /app/frontend/dist /app/frontend/dist

# ~/.argus serwera: ustawienia.toml, klucze.json, dokumenty, indeks, metryki
VOLUME /dane
CMD ["/app/backend/.venv/bin/argus", "--chmura", "--katalog", "/dane"]
