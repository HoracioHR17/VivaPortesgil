#!/usr/bin/env bash
# Restaura en la base indicada (por defecto la de .env). BORRA su contenido actual.
# Uso: ./scripts/restaurar.sh respaldos/vp-FECHA.dump [url_destino_con_rol_duenno]
set -euo pipefail
cd "$(dirname "$0")/.."
ARCHIVO=${1:?Indique el archivo .dump}
URL=${2:-$(grep '^DATABASE_OWNER_URL=' .env | cut -d= -f2-)}
read -r -p "Se reemplazara TODO en ${URL##*@}. Escriba RESTAURAR: " r
[ "$r" = RESTAURAR ] || exit 1
psql "$URL" -q -v ON_ERROR_STOP=1 -c 'DROP SCHEMA public CASCADE; CREATE SCHEMA public;'
pg_restore --exit-on-error --no-owner --no-privileges --dbname="$URL" "$ARCHIVO"
psql "$URL" -q -v ON_ERROR_STOP=1 -f scripts/permisos.sql
FOTOS=${ARCHIVO%.dump}-media.tar.gz
if [ -f "$FOTOS" ] && [ $# -lt 2 ]; then tar -xzf "$FOTOS"; fi
echo "Restauracion terminada."
