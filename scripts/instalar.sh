#!/usr/bin/env bash
# Instalacion local (Linux). Uso: bash scripts/instalar.sh [--demo]
# Requiere python3 (>=3.12) con venv y PostgreSQL 16+ en ejecucion. Pide sudo solo para crear roles y base.
set -euo pipefail
cd "$(dirname "$0")/.."

command -v psql >/dev/null || { echo "Falta PostgreSQL: sudo apt install postgresql"; exit 1; }
python3 -c 'import sys; sys.exit(sys.version_info < (3, 12))' || { echo "Se requiere Python 3.12+"; exit 1; }
[ -f .env ] && { echo "Ya existe .env: la instalacion ya se hizo. Use bash scripts/actualizar.sh"; exit 1; }

python3 -m venv .venv || { echo "Falta venv: sudo apt install python3-venv"; exit 1; }
.venv/bin/pip install -q -r requirements.txt

aleatoria() { python3 -c 'import secrets; print(secrets.token_urlsafe(32))'; }
OWNER=$(aleatoria); APP=$(aleatoria)

sudo -u postgres psql -v ON_ERROR_STOP=1 -q <<SQL
DO \$\$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='vp_owner') THEN CREATE ROLE vp_owner LOGIN CREATEDB; END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='vp_app') THEN CREATE ROLE vp_app LOGIN; END IF;
END \$\$;
ALTER ROLE vp_owner PASSWORD '$OWNER';
ALTER ROLE vp_app PASSWORD '$APP';
SELECT 'CREATE DATABASE vivaportesgil OWNER vp_owner' WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname='vivaportesgil')\gexec
SQL

umask 077
cat > .env <<ENV
DJANGO_SECRET_KEY=$(aleatoria)
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
DATABASE_URL=postgres://vp_app:$APP@localhost:5432/vivaportesgil
DATABASE_OWNER_URL=postgres://vp_owner:$OWNER@localhost:5432/vivaportesgil
TIME_ZONE=America/Mexico_City
CORREO_COMPROBANTES=pagos@ejemplo.com
ENV

bash scripts/actualizar.sh
if [ "${1:-}" = "--demo" ]; then
  .venv/bin/python manage.py datos_demo
else
  echo "Cree la cuenta del administrador:"; .venv/bin/python manage.py createsuperuser
fi
echo "Listo. Inicie con: bash scripts/iniciar.sh"
