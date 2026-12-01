"""
Django settings for Wine Vault project.
Global artisan wine marketplace.
"""

import os
from datetime import timedelta
from pathlib import Path
from typing import Any, Literal

import dj_database_url
from django.core.exceptions import ImproperlyConfigured
from django.core.management.utils import get_random_secret_key

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR: Path = Path(__file__).resolve().parent.parent

# Load environment variables from .env if present
env_file = BASE_DIR / ".env"
if env_file.exists():
    try:
        from dotenv import load_dotenv

        load_dotenv(env_file)
    except ImportError:
        with open(env_file, encoding="utf-8") as _f:
            for _line in _f:
                _line = _line.strip()
                if _line and not _line.startswith("#") and "=" in _line:
                    _k, _v = _line.split("=", 1)
                    os.environ.setdefault(_k.strip(), _v.strip())

# SECURITY: DEBUG must default to False for commercial production safety
DEBUG: bool = os.getenv("DJANGO_DEBUG", "False").lower() in ("true", "1")

# SECURITY: Secret key is loaded strictly from environment in production
_secret_key = os.getenv("SECRET_KEY", "").strip()
if not _secret_key:
    if not DEBUG:
        raise ImproperlyConfigured("SECRET_KEY environment variable is required in production!")
    _secret_key = get_random_secret_key()

SECRET_KEY: str = _secret_key

# Allowed hosts and CSRF trusted origins (strict production-first 12-Factor config)
# SECURITY: Zero wildcards and zero localhost hosts in production (DEBUG=False)
ALLOWED_HOSTS: list[str] = [
    host.strip()
    for host in os.getenv("ALLOWED_HOSTS", "").split(",")
    if host.strip()
]
_railway_domain: str = os.getenv("RAILWAY_PUBLIC_DOMAIN", "").strip()
if _railway_domain:
    if _railway_domain not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append(_railway_domain)
    if "healthcheck.railway.app" not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append("healthcheck.railway.app")
if DEBUG:
    for _dev_host in ("localhost", "127.0.0.1"):
        if _dev_host not in ALLOWED_HOSTS:
            ALLOWED_HOSTS.append(_dev_host)

CSRF_TRUSTED_ORIGINS: list[str] = [
    origin.strip()
    for origin in os.getenv("CSRF_TRUSTED_ORIGINS", "").split(",")
    if origin.strip()
]
if _railway_domain:
    _railway_origin = f"https://{_railway_domain}"
    if _railway_origin not in CSRF_TRUSTED_ORIGINS:
        CSRF_TRUSTED_ORIGINS.append(_railway_origin)
if DEBUG:
    for _dev_origin in ("http://localhost", "http://127.0.0.1"):
        if _dev_origin not in CSRF_TRUSTED_ORIGINS:
            CSRF_TRUSTED_ORIGINS.append(_dev_origin)

# Reverse proxy SSL header for Railway (забезпечує коректне визначення HTTPS)
SECURE_PROXY_SSL_HEADER: tuple[str, str] = ("HTTP_X_FORWARDED_PROTO", "https")


# Application definition

INSTALLED_APPS: list[str] = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third-party бібліотеки API та безпеки (Ітерація 9):
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    # Домени Wine Vault:
    "accounts",
    "wines",
    "orders",
]

MIDDLEWARE: list[str] = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "config.middleware.ContentSecurityPolicyMiddleware",
]

ROOT_URLCONF: str = "config.urls"

TEMPLATES: list[dict[str, Any]] = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "orders.context_processors.cart_context",
                "wines.context_processors.notifications_context",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"


# Database
# Use PostgreSQL from DATABASE_URL if provided (Railway), else fallback to SQLite
database_url: str | None = os.getenv("DATABASE_URL")
if database_url:
    _default_db: dict[str, Any] = dict(
        dj_database_url.config(
            default=database_url,
            conn_max_age=600,
            conn_health_checks=True,
        )
    )
else:
    _default_db = {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }

DATABASES: dict[str, Any] = {
    "default": _default_db,
}


# Password validation
# https://docs.djangoproject.com/en/5.2/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS: list[dict[str, str]] = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]


# Internationalization (Мова та часовий пояс)
LANGUAGE_CODE: str = "uk"
TIME_ZONE: str = "Europe/Kyiv"
USE_I18N: bool = True
USE_TZ: bool = True
FORMAT_MODULE_PATH: list[str] = ["config.formats"]


# Static files (CSS, JavaScript, Images)
STATIC_URL: str = "static/"
STATICFILES_DIRS: list[Path] = [BASE_DIR / "static"]
STATIC_ROOT: Path = BASE_DIR / "staticfiles"
STATIC_ROOT.mkdir(parents=True, exist_ok=True)

# Media files (Railway Volume /app/media)
MEDIA_URL: str = "/media/"
MEDIA_ROOT: Path = Path(os.getenv("MEDIA_ROOT", str(BASE_DIR / "media")))
MEDIA_ROOT.mkdir(parents=True, exist_ok=True)

STORAGES: dict[str, dict[str, Any]] = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedStaticFilesStorage",
    },
}

# Default primary key field type
DEFAULT_AUTO_FIELD: str = "django.db.models.BigAutoField"

# Маршрути автентифікації сомельє
LOGIN_URL: str = "login"
LOGIN_REDIRECT_URL: str = "wine-list"  # після входу сомельє потрапляє у свій винний льох
LOGOUT_REDIRECT_URL: str = "index"      # після виходу повертаємо на головну сторінку винного льоху

# Session Security & Timeout (Обмеження сесії адмінки та сомельє до 24 годин)
SESSION_COOKIE_AGE: int = 86400  # 24 години в секундах (24 * 60 * 60)
SESSION_EXPIRE_AT_BROWSER_CLOSE: bool = False
SESSION_COOKIE_HTTPONLY: bool = True
SESSION_COOKIE_SECURE: bool = not DEBUG
SESSION_COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"

# CSRF Cookie Security (аналогічно сесії)
CSRF_COOKIE_SECURE: bool = not DEBUG
CSRF_COOKIE_HTTPONLY: bool = True
CSRF_COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"

# SSL/TLS Security Headers (для production на Railway)
# SECURITY: Enable SSL redirect in production
SECURE_SSL_REDIRECT: bool = not DEBUG
# SECURITY: HTTP Strict Transport Security (HSTS) - 1 год на production
SECURE_HSTS_SECONDS: int = 31536000 if not DEBUG else 0  # 365 днів на prod, 0 на dev
SECURE_HSTS_INCLUDE_SUBDOMAINS: bool = not DEBUG
SECURE_HSTS_PRELOAD: bool = not DEBUG

# SECURITY: Additional XSS, nosniff, and clickjacking headers
SECURE_CONTENT_TYPE_NOSNIFF: bool = True
SECURE_BROWSER_XSS_FILTER: bool = True
X_FRAME_OPTIONS: str = "DENY"

# SECURITY: Content Security Policy (базова конфіг для захисту від XSS)
SECURE_CONTENT_SECURITY_POLICY: dict[str, list[str]] = {
    "default-src": ["'self'"],
    "script-src": ["'self'", "'unsafe-inline'"],  # TODO: видалити unsafe-inline у майбутньому
    "style-src": ["'self'", "'unsafe-inline'"],   # TODO: видалити unsafe-inline у майбутньому
    "img-src": ["'self'", "data:", "https:"],
    "font-src": ["'self'", "data:"],
    "connect-src": ["'self'"],
    "frame-ancestors": ["'none'"],
}

# ==============================================================================
# EMAIL NOTIFICATIONS (GMAIL SMTP / CONSOLE FALLBACK) — ІТЕРАЦІЯ 6
# ==============================================================================
EMAIL_HOST_USER: str = os.getenv("EMAIL_HOST_USER", "").strip()
EMAIL_HOST_PASSWORD: str = os.getenv("EMAIL_HOST_PASSWORD", "").strip()

_use_smtp = bool(EMAIL_HOST_USER and EMAIL_HOST_PASSWORD)

EMAIL_BACKEND: str = (
    "django.core.mail.backends.smtp.EmailBackend"
    if _use_smtp
    else "django.core.mail.backends.console.EmailBackend"
)
EMAIL_HOST: str = "smtp.gmail.com"
EMAIL_PORT: int = 587
EMAIL_USE_TLS: bool = True
EMAIL_TIMEOUT: int = 10
DEFAULT_FROM_EMAIL: str = (
    f"Wine Vault <{EMAIL_HOST_USER}>"
    if _use_smtp
    else "Wine Vault <noreply@wine-vault.local>"
)

# ==============================================================================
# REST FRAMEWORK & SIMPLEJWT (ІТЕРАЦІЯ 9)
# ==============================================================================
REST_FRAMEWORK: dict[str, Any] = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticatedOrReadOnly",
    ),
    "DEFAULT_THROTTLE_CLASSES": (
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ),
    "DEFAULT_THROTTLE_RATES": {
        "anon": "120/minute",
        "user": "600/minute",
    },
    "EXCEPTION_HANDLER": "config.exceptions.rfc9457_exception_handler",
}

SIMPLE_JWT: dict[str, Any] = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=30),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "ALGORITHM": "HS256",
    "SIGNING_KEY": SECRET_KEY,
    "AUTH_HEADER_TYPES": ("Bearer",),
}

# ==============================================================================
# AUDIT & SECURITY LOGGING
# ==============================================================================
LOGGING: dict[str, Any] = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "[{asctime}] {levelname} [{name}:{lineno}] {message}",
            "style": "{",
        },
        "simple": {
            "format": "{levelname} {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "verbose",
        },
    },
    "loggers": {
        "django.security": {
            "handlers": ["console"],
            "level": "WARNING",
            "propagate": False,
        },
        "django.request": {
            "handlers": ["console"],
            "level": "ERROR",
            "propagate": False,
        },
        "config": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "orders": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
    },
}




