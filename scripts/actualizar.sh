#!/usr/bin/env bash
# Aplica migraciones con el rol duenno y repone los permisos del rol de ejecucion.
set -euo pipefail
cd "$(dirname "$0")/.."
URL=$(grep '^DATABASE_OWNER_URL=' .env | cut -d= -f2-)
DATABASE_URL="$URL" .venv/bin/python manage.py migrate
psql "$URL" -q -v ON_ERROR_STOP=1 -f scripts/permisos.sql
