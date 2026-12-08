#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
DATABASE_URL=$(grep '^DATABASE_OWNER_URL=' .env | cut -d= -f2-) .venv/bin/python manage.py test "$@"
