#!/usr/bin/env bash
# Полная установка Matrici Muziki на Ubuntu 22.04 / 24.04.
# Запускать на сервере из-под root после rsync проекта в /opt/matrici/app.
#
# Использование:
#   1. На Mac: rsync проект на сервер (см. deploy/README.md)
#   2. На сервере: cd /opt/matrici/app && bash deploy/install.sh
#
# Идемпотентен — можно запускать повторно, не сломает существующую установку.

set -euo pipefail

DOMAIN="matricimuziki.ru"
DOMAIN_WWW="www.matricimuziki.ru"
APP_USER="matrici"
APP_DIR="/opt/matrici"
APP_REPO="$APP_DIR/app"
APP_VENV="$APP_DIR/venv"
APP_ENV="$APP_DIR/.env"
DB_NAME="matrici"
DB_USER="matrici"

echo "==> 1/10 Обновление системы"
apt-get update -qq
apt-get upgrade -qq -y

echo "==> 2/10 Установка пакетов"
DEBIAN_FRONTEND=noninteractive apt-get install -qq -y \
    python3 python3-venv python3-pip python3-dev \
    nginx postgresql postgresql-contrib \
    certbot python3-certbot-nginx \
    git curl rsync ufw \
    build-essential libpq-dev libjpeg-dev zlib1g-dev

echo "==> 3/10 Пользователь и каталоги"
if ! id "$APP_USER" &>/dev/null; then
    adduser --system --group --home "$APP_DIR" --shell /bin/bash "$APP_USER"
fi
mkdir -p "$APP_DIR" "$APP_REPO" /var/log/matrici /run/matrici
chown -R "$APP_USER:$APP_USER" "$APP_DIR" /var/log/matrici /run/matrici

echo "==> 4/10 PostgreSQL"
sudo -u postgres psql -tc "SELECT 1 FROM pg_roles WHERE rolname='$DB_USER'" | grep -q 1 || \
    sudo -u postgres createuser "$DB_USER"
sudo -u postgres psql -tc "SELECT 1 FROM pg_database WHERE datname='$DB_NAME'" | grep -q 1 || \
    sudo -u postgres createdb -O "$DB_USER" "$DB_NAME"

# Генерируем пароль БД, если ещё не создан .env
if [ ! -f "$APP_ENV" ]; then
    # hex без спецсимволов и переводов строк — безопасно для .env / bash
    DB_PASS=$(openssl rand -hex 24)
    SECRET=$(openssl rand -hex 48)
    sudo -u postgres psql -c "ALTER USER $DB_USER WITH PASSWORD '$DB_PASS';"
    cat > "$APP_ENV" << EOF
DJANGO_SECRET_KEY=$SECRET
DJANGO_DEBUG=0
DJANGO_ALLOWED_HOSTS=$DOMAIN,$DOMAIN_WWW
DJANGO_SSL_REDIRECT=1
POSTGRES_DB=$DB_NAME
POSTGRES_USER=$DB_USER
POSTGRES_PASSWORD=$DB_PASS
POSTGRES_HOST=127.0.0.1
POSTGRES_PORT=5432
EOF
    chmod 640 "$APP_ENV"
    chown "$APP_USER:$APP_USER" "$APP_ENV"
    echo "    Создан $APP_ENV с автогенерированными секретами"
else
    echo "    $APP_ENV уже существует — оставляю как есть"
fi

echo "==> 5/10 Python venv + зависимости"
if [ ! -d "$APP_VENV" ]; then
    sudo -u "$APP_USER" python3 -m venv "$APP_VENV"
fi
sudo -u "$APP_USER" "$APP_VENV/bin/pip" install -q -U pip wheel
sudo -u "$APP_USER" "$APP_VENV/bin/pip" install -q -r "$APP_REPO/requirements.txt"

echo "==> 6/10 Миграции БД и сборка статики"
cd "$APP_REPO"
set -a; source "$APP_ENV"; set +a
sudo -u "$APP_USER" -E "$APP_VENV/bin/python" manage.py migrate --noinput
sudo -u "$APP_USER" -E "$APP_VENV/bin/python" manage.py collectstatic --noinput

echo "==> 7/10 systemd unit для gunicorn"
cp "$APP_REPO/deploy/gunicorn.service" /etc/systemd/system/matrici.service
systemctl daemon-reload
systemctl enable --now matrici.service
systemctl restart matrici.service
sleep 2
systemctl is-active matrici.service || { echo "Gunicorn не стартовал, журнал:"; journalctl -u matrici --no-pager -n 30; exit 1; }

echo "==> 8/10 nginx-конфиг"
cp "$APP_REPO/deploy/nginx.conf" "/etc/nginx/sites-available/$DOMAIN"
ln -sf "/etc/nginx/sites-available/$DOMAIN" "/etc/nginx/sites-enabled/$DOMAIN"
rm -f /etc/nginx/sites-enabled/default
nginx -t
systemctl reload nginx

echo "==> 9/10 Firewall"
ufw allow OpenSSH || true
ufw allow http   || true
ufw allow https  || true
yes | ufw enable || true

echo "==> 10/10 HTTPS-сертификат (Let's Encrypt)"
# Запустится, только если DNS уже указывает на наш сервер.
SERVER_IP=$(curl -s ifconfig.me || true)
DNS_IP=$(getent ahosts "$DOMAIN" | head -n1 | awk '{print $1}' || true)
if [ -n "$DNS_IP" ] && [ "$DNS_IP" = "$SERVER_IP" ]; then
    certbot --nginx -n --agree-tos --register-unsafely-without-email \
        -d "$DOMAIN" -d "$DOMAIN_WWW" --redirect || \
        echo "    certbot завершился с ошибкой — посмотрите /var/log/letsencrypt/"
else
    echo "    DNS ещё не указывает на сервер ($DNS_IP vs $SERVER_IP)."
    echo "    Когда A-запись обновится, выполните:"
    echo "      certbot --nginx -d $DOMAIN -d $DOMAIN_WWW --redirect"
fi

echo ""
echo "✓ Установка завершена."
echo "  Сайт:   https://$DOMAIN"
echo "  Логи:   /var/log/matrici/{access,error}.log"
echo "  Команды:"
echo "    systemctl restart matrici   — перезапуск Django"
echo "    systemctl reload  nginx     — перечитать nginx-конфиг"
echo "    journalctl -u matrici -f    — живые логи приложения"
