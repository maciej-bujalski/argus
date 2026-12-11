#!/usr/bin/env bash
# Stawia ARGUS-a na świeżym serwerze Ubuntu (np. Oracle Cloud Always Free, Ampere A1).
# Uruchom na serwerze jako zwykły użytkownik z sudo:
#   curl -fsSL https://raw.githubusercontent.com/maciej-bujalski/argus/main/deploy/postaw.sh | bash
# Można uruchamiać wiele razy: aktualizuje repo i przebudowuje kontener.
set -euo pipefail

REPO="${ARGUS_REPO:-https://github.com/maciej-bujalski/argus.git}"
KATALOG="$HOME/argus"
DANE="$HOME/.argus"
NAZWA="${ARGUS_NAZWA:-argus}"  # nazwa maszyny w tailnecie: https://<nazwa>.<tailnet>.ts.net

echo "== 1/5 Docker"
if ! command -v docker >/dev/null || ! command -v rsync >/dev/null || ! command -v git >/dev/null; then
  sudo apt-get update -q
  sudo apt-get install -y -q docker.io docker-compose-v2 git rsync
fi
sudo usermod -aG docker "$USER"  # argus-synchronizuj restartuje kontener bez sudo (także gdy Docker już był)

echo "== 2/5 Tailscale (prywatna sieć: serwer nie ma żadnego publicznego portu ARGUS-a)"
if ! command -v tailscale >/dev/null; then
  curl -fsSL https://tailscale.com/install.sh | sh
fi
# --ssh: Mac łączy się przez Tailscale SSH (argus-synchronizuj), bez otwierania portu 22 na świat
sudo tailscale up --ssh --hostname="$NAZWA"

echo "== 3/5 Kod"
if [ -d "$KATALOG/.git" ]; then
  git -C "$KATALOG" pull --ff-only
else
  git clone "$REPO" "$KATALOG"
fi

# adres w tailnecie i login właściciela serwera (do listy dozwolonych)
read -r ADRES LOGIN < <(tailscale status --json | python3 -c '
import json, sys
s = json.load(sys.stdin)
ja = s["Self"]
print(ja["DNSName"].rstrip("."), s["User"][str(ja["UserID"])]["LoginName"])')
if [ -z "${ADRES:-}" ] || [ -z "${LOGIN:-}" ]; then
  echo "Nie udało się odczytać adresu i loginu z Tailscale (czy 'tailscale up' się powiodło?)." >&2
  exit 1
fi

echo "== 4/5 Kontener"
mkdir -p "$DANE/dokumenty"
chmod 700 "$DANE"
if [ ! -f "$DANE/ustawienia.toml" ]; then
  # na start pusty świat; foldery dopisze argus-synchronizuj z Maca
  cat > "$DANE/ustawienia.toml" <<KONIEC
[chmura]
adres = "$ADRES"
dozwoleni = ["$LOGIN"]
KONIEC
fi
cat > "$KATALOG/deploy/.env" <<KONIEC
ARGUS_DANE=$DANE
UID=$(id -u)
GID=$(id -g)
KONIEC
sudo docker compose -f "$KATALOG/deploy/compose.yaml" up -d --build

echo "== 5/5 HTTPS w tailnecie"
# certyfikat *.ts.net od Let's Encrypt; wymaga włączonego HTTPS w panelu Tailscale (DNS -> HTTPS Certificates)
sudo tailscale serve --bg 8765

cat <<KONIEC

Gotowe. ARGUS będzie pod adresem: https://$ADRES (wpuszcza: $LOGIN)
Zostało (opis w README, sekcja „ARGUS w chmurze”):
  1. Klucze API na serwerze: $DANE/klucze.json, np. {"groq": "...", "gemini": "..."}; chmod 600.
  2. Na Macu w ~/.argus/ustawienia.toml ta sama sekcja:
       [chmura]
       adres = "$ADRES"
       dozwoleni = ["$LOGIN"]
  3. Na Macu: cd backend && uv run argus-synchronizuj
Pierwszy start pobiera modele (kilka GB) i indeksuje dokumenty: to potrwa kilkanaście minut.
KONIEC
