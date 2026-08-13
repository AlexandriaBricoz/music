#!/usr/bin/env bash
# Обновление проекта на сервере после правок кода. Запускать из /opt/matrici/app.
set -euo pipefail

APP_DIR="/opt/matrici"
APP_REPO="$APP_DIR/app"
APP_VENV="$APP_DIR/venv"
APP_ENV="$APP_DIR/.env"
APP_USER="matrici"

cd "$APP_REPO"
set -a; source "$APP_ENV"; set +a

echo "==> Обновляю зависимости (если есть новые)"
sudo -u "$APP_USER" "$APP_VENV/bin/pip" install -q -r requirements.txt

echo "==> Миграции"
sudo -u "$APP_USER" -E "$APP_VENV/bin/python" manage.py migrate --noinput

echo "==> Сборка статики"
sudo -u "$APP_USER" -E "$APP_VENV/bin/python" manage.py collectstatic --noinput

echo "==> Перезапуск gunicorn"
systemctl restart matrici.service
sleep 1
systemctl is-active matrici.service && echo "✓ Готово" || echo "✗ Сервис не стартовал"
