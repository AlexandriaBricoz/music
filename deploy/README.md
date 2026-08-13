# Деплой проекта Matrici Muziki на сервер

Что вы получите:
- Django + gunicorn под systemd
- PostgreSQL
- nginx как обратный прокси с HTTPS (Let's Encrypt)
- Раздачу статики и медиа nginx-ом напрямую

## Что нужно до начала

- Сервер на Timeweb: Ubuntu 22.04/24.04, root-доступ.
- Купленный домен `matricimuziki.ru` с A-записями `@` и `www` → IP сервера.
- SSH-ключ с Mac уже залит в `/root/.ssh/authorized_keys` на сервере.

## Шаги (запускать на Mac в корне проекта)

### 1. Передать проект на сервер по rsync

```bash
rsync -avz --exclude 'venv' --exclude '__pycache__' --exclude 'db.sqlite3' \
      --exclude 'media' --exclude 'staticfiles' --exclude '.git' \
      --exclude 'figma_refs' --exclude '.DS_Store' \
      ./ root@77.95.201.30:/opt/matrici/app/
```

(Каталог `/opt/matrici/app/` будет создан скриптом если не существует — но rsync создаст его сам.)

### 2. Запустить установку на сервере

```bash
ssh root@77.95.201.30 'cd /opt/matrici/app && bash deploy/install.sh'
```

Скрипт делает:
1. Обновление apt
2. Установка Python 3, nginx, PostgreSQL, certbot
3. Создание пользователя `matrici`
4. Создание БД `matrici` с автогенерированным паролем
5. Создание `/opt/matrici/.env` с секретами (если ещё нет)
6. Установка зависимостей в venv
7. Миграции + collectstatic
8. systemd-юнит `matrici.service`
9. nginx-конфиг + reload
10. Файрвол (открыты только 22, 80, 443)
11. Let's Encrypt-сертификат, если DNS уже работает

Время: ~5–10 минут.

### 3. Создать суперпользователя для админки

```bash
ssh root@77.95.201.30 'cd /opt/matrici/app && \
    set -a; source /opt/matrici/.env; set +a; \
    sudo -u matrici -E /opt/matrici/venv/bin/python manage.py createsuperuser'
```

### 4. Проверить

```bash
ssh root@77.95.201.30 'systemctl status matrici nginx --no-pager | head -30'
```

Откройте https://matricimuziki.ru в браузере.

## Обновление после правок

```bash
# С Mac:
rsync -avz --exclude '.git' --exclude 'venv' --exclude '__pycache__' \
      --exclude 'db.sqlite3' --exclude 'media' --exclude 'staticfiles' \
      ./ root@77.95.201.30:/opt/matrici/app/

# На сервере:
ssh root@77.95.201.30 'bash /opt/matrici/app/deploy/update.sh'
```

## Полезные команды на сервере

```bash
systemctl restart matrici            # перезапуск Django
systemctl reload  nginx              # перечитать nginx-конфиг
journalctl -u matrici -f             # живые логи приложения
tail -f /var/log/matrici/error.log   # ошибки gunicorn
```

## Бэкап БД

```bash
ssh root@77.95.201.30 'sudo -u matrici pg_dump matrici' > backup-$(date +%F).sql
```

Восстановление:
```bash
ssh root@77.95.201.30 'sudo -u matrici psql matrici' < backup-2026-06-28.sql
```

## После деплоя — закрыть лазейки

1. Поменять пароль root в личном кабинете Timeweb (он больше не нужен — заходим по ключу).
2. Удалить файл с паролем на Mac: `rm ~/.timeweb_root_pass`.
3. Опционально — отключить парольный вход в SSH:
   ```bash
   ssh root@77.95.201.30 "sed -i 's/^#*PasswordAuthentication.*/PasswordAuthentication no/' /etc/ssh/sshd_config && systemctl reload sshd"
   ```
