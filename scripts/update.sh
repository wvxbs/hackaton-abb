#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
temp_file=
trap '[[ -z "$temp_file" ]] || rm -f "$temp_file"' EXIT
if [[ ${1:-} != "--init" ]]; then
  git pull --ff-only
fi

if [[ ! -f .env ]]; then
  cp .env.example .env
  echo "Criado .env a partir de .env.example"
fi
chmod 600 .env

for entry in CREDS_KEY:32 CREDS_IV:16 JWT_SECRET:32 JWT_REFRESH_SECRET:32 FINGERPRINT_BRIDGE_TOKEN:32; do
  key=${entry%%:*}
  bytes=${entry#*:}
  if ! awk -F= -v key="$key" '$1 == key { value = substr($0, index($0, "=") + 1) } END { exit !(length(value) > 0) }' .env; then
    secret=$(openssl rand -hex "$bytes")
    temp_file=$(mktemp ./.env.tmp.XXXXXXXX)
    chmod 600 "$temp_file"
    if grep -q "^${key}=" .env; then
      awk -v key="$key" -v value="$secret" '$0 ~ "^" key "=" { print key "=" value; next } { print }' .env > "$temp_file"
    else
      cat .env > "$temp_file"
      printf '%s=%s\n' "$key" "$secret" >> "$temp_file"
    fi
    mv "$temp_file" .env
    temp_file=
    echo "Gerado $key no .env"
  fi
done

if [[ ${1:-} == "--init" ]]; then
  echo "Configure GOOGLE_KEY, APP_DATA_DIR e a URL pública antes de subir os serviços."
  exit 0
fi

docker compose config --quiet
docker compose up -d --build
docker compose ps
