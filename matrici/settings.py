from pathlib import Path
import os

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY",
    "django-insecure-CHANGE-ME-please-replace-in-production-7$#fk2!@",
)

DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"

# В DEBUG разрешаем всё, в проде — только из переменной окружения, через запятую.
if DEBUG:
    ALLOWED_HOSTS = ["*"]
else:
    ALLOWED_HOSTS = [h.strip() for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "").split(",") if h.strip()]

CSRF_TRUSTED_ORIGINS = [
    f"https://{h}" for h in ALLOWED_HOSTS if h not in ("*", "")
] + [
    f"http://{h}" for h in ALLOWED_HOSTS if h not in ("*", "")
]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.forms",   # чтобы FORM_RENDERER=TemplatesSetting нашёл встроенные виджеты
    "core",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "matrici.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.site_globals",
            ],
        },
    },
]

WSGI_APPLICATION = "matrici.wsgi.application"

# Production-БД определяется через env-переменные. По умолчанию — SQLite (локально).
if os.environ.get("POSTGRES_DB"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME":     os.environ["POSTGRES_DB"],
            "USER":     os.environ["POSTGRES_USER"],
            "PASSWORD": os.environ["POSTGRES_PASSWORD"],
            "HOST":     os.environ.get("POSTGRES_HOST", "127.0.0.1"),
            "PORT":     os.environ.get("POSTGRES_PORT", "5432"),
            "CONN_MAX_AGE": 60,
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

AUTH_USER_MODEL = "core.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "ru-ru"
TIME_ZONE = "Europe/Moscow"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "my_courses"
LOGOUT_REDIRECT_URL = "landing"

# E-mail: если задан DJANGO_EMAIL_HOST — используем SMTP (прод), иначе консоль (dev).
if os.environ.get("DJANGO_EMAIL_HOST"):
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_HOST = os.environ["DJANGO_EMAIL_HOST"]
    EMAIL_PORT = int(os.environ.get("DJANGO_EMAIL_PORT", "587"))
    EMAIL_HOST_USER = os.environ.get("DJANGO_EMAIL_USER", "")
    EMAIL_HOST_PASSWORD = os.environ.get("DJANGO_EMAIL_PASSWORD", "")
    EMAIL_USE_TLS = os.environ.get("DJANGO_EMAIL_TLS", "1") == "1"
    EMAIL_USE_SSL = os.environ.get("DJANGO_EMAIL_SSL", "0") == "1"
    EMAIL_TIMEOUT = int(os.environ.get("DJANGO_EMAIL_TIMEOUT", "20"))
else:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

DEFAULT_FROM_EMAIL = os.environ.get(
    "DJANGO_DEFAULT_FROM_EMAIL",
    "Матрицы Музыки Белецкого <noreply@matricimuziki.ru>",
)
SERVER_EMAIL = DEFAULT_FROM_EMAIL

# Production-режим: безопасность и HTTPS
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = os.environ.get("DJANGO_SSL_REDIRECT", "1") == "1"
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31536000  # 1 год
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
    X_FRAME_OPTIONS = "SAMEORIGIN"
    # Лимит на загрузку файлов. Файлы (multipart file uploads) исключаются из
    # DATA_UPLOAD_MAX_MEMORY_SIZE, поэтому реальный потолок задаёт nginx
    # (client_max_body_size 2G). Здесь оставляем большой запас на не-файловые
    # поля формы и раздутые CKEditor-payloads.
    DATA_UPLOAD_MAX_MEMORY_SIZE = 200 * 1024 * 1024   # 200 МБ
    FILE_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024    # 10 МБ (порог до диска)

# Кастомные виджеты форм используют шаблоны из templates/panel/ — нужен TemplatesSetting.
FORM_RENDERER = "django.forms.renderers.TemplatesSetting"

# ---- T-Kassa (Тинькофф Эквайринг) ----
# Ключи выдаются в личном кабинете T-Kassa (developer.tbank.ru).
# Пока TBANK_TERMINAL_KEY пустой, кнопка «Оплатить» покажет ошибку конфигурации.
TBANK_TERMINAL_KEY = os.environ.get("TBANK_TERMINAL_KEY", "")
TBANK_PASSWORD = os.environ.get("TBANK_PASSWORD", "")
TBANK_API_URL = os.environ.get("TBANK_API_URL", "https://securepay.tinkoff.ru/v2/")
# Параметры фискального чека (54-ФЗ). СНО: osn|usn_income|usn_income_outcome|envd|esn|patent.
TBANK_TAXATION = os.environ.get("TBANK_TAXATION", "usn_income")
# Ставка НДС в позиции: none|vat0|vat10|vat20|vat110|vat120. Для УСН — "none".
TBANK_NDS = os.environ.get("TBANK_NDS", "none")
