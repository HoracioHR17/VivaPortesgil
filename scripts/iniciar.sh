#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
.venv/bin/python manage.py tareas_diarias
exec .venv/bin/python manage.py runserver "${1:-127.0.0.1:8000}"
