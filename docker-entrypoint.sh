#!/usr/bin/env bash
set -euo pipefail

python manage.py migrate --noinput
python manage.py carregar_dados_iniciais   # idempotente

exec python manage.py runserver 0.0.0.0:8000
