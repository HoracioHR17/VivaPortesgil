#!/usr/bin/env bash
# Respalda base de datos y fotografias. Uso: ./scripts/respaldo.sh [carpeta_destino]
set -euo pipefail
cd "$(dirname "$0")/.."
DESTINO=${1:-respaldos}; SELLO=$(date +%Y%m%d-%H%M%S)
URL=$(grep '^DATABASE_OWNER_URL=' .env | cut -d= -f2-)
umask 077; mkdir -p "$DESTINO" media
pg_dump --format=custom --no-owner --no-privileges --file="$DESTINO/vp-$SELLO.dump" "$URL"
tar -czf "$DESTINO/vp-$SELLO-media.tar.gz" media
echo "$DESTINO/vp-$SELLO.dump"
