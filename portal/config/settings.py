import os
import sys
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# Load local .env for development without overriding explicit environment variables.
load_dotenv(BASE_DIR / ".env")

DEFAULT_SECRET_KEY = "dev-only-change-me"
DEFAULT_INTERNAL_KEY = "change-me"
_IS_TEST_RUN = "pytest" in sys.modules or (len(sys.argv) > 1 and sys.argv[1] == "test")


def _csv_env(name: str, default: str = "") -> list[str]:
    raw = os.environ.get(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


def _int_env(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if not raw:
        return default
    return int(raw)


def _pem_env(name: str) -> str:
    return os.environ.get(name, "").replace("\\n", "\n").strip()


def validate_production_secrets(*, debug: bool, secret_key: str, internal_key: str) -> None:
    """Fail closed when DEBUG is disabled and required secrets are missing or defaults."""
    if debug:
        return
    if not secret_key.strip() or secret_key == DEFAULT_SECRET_KEY:
        raise ImproperlyConfigured(
            "DJANGO_SECRET_KEY must be set to a strong value when DJANGO_DEBUG is false."
        )
    if not internal_key.strip() or internal_key == DEFAULT_INTERNAL_KEY:
        raise ImproperlyConfigured(
            "PORTAL_INTERNAL_KEY must be set to a strong value when DJANGO_DEBUG is false."
        )


SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", DEFAULT_SECRET_KEY)
DEBUG = os.environ.get("DJANGO_DEBUG", "false").lower() == "true"
ALLOWED_HOSTS = _csv_env("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = _csv_env("CSRF_TRUSTED_ORIGINS")
PUBLIC_BASE_URL = os.environ.get("PUBLIC_BASE_URL", "http://localhost:8002").rstrip("/")
INTERNAL_KEY = os.environ.get("PORTAL_INTERNAL_KEY", DEFAULT_INTERNAL_KEY)
JWT_PUBLIC_KEY = _pem_env("JWT_PUBLIC_KEY")
DB_CONNECT_TIMEOUT_SECONDS = _int_env("DB_CONNECT_TIMEOUT_SECONDS", 10)
TRUSTED_PROXY_COUNT = max(0, _int_env("TRUSTED_PROXY_COUNT", 0))

if not _IS_TEST_RUN:
    validate_production_secrets(
        debug=DEBUG,
        secret_key=SECRET_KEY,
        internal_key=INTERNAL_KEY,
    )

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "django.contrib.sessions",
    "django.contrib.staticfiles",
    "rest_framework",
    "core",
    "statements",
    "insights",
    "webview",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
            ],
        },
    },
]

LANGUAGE_CODE = "en"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedStaticFilesStorage",
    },
}

# Secure defaults; cookies are HTTPS-only whenever DEBUG is disabled.
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = not DEBUG
CSRF_FAILURE_VIEW = "webview.auth.csrf_failure"
X_FRAME_OPTIONS = "DENY"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": ["core.permissions.HasInternalKey"],
    "EXCEPTION_HANDLER": "core.errors.drf_exception_handler",
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
}


def parse_database_url(url: str | None, connect_timeout: int = 10) -> dict:
    """Build Django DATABASES['default'] config from DATABASE_URL (SQLite fallback if unset)."""
    if not url:
        return {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}
    parsed = urlparse(url)
    query = parse_qs(parsed.query)
    sslmode = query.get("sslmode", ["require"])[0]
    return {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": parsed.path.lstrip("/"),
        "USER": unquote(parsed.username) if parsed.username else "",
        "PASSWORD": unquote(parsed.password) if parsed.password else "",
        "HOST": parsed.hostname or "",
        "PORT": parsed.port or 5432,
        "CONN_MAX_AGE": 60,
        "CONN_HEALTH_CHECKS": True,
        "OPTIONS": {
            "sslmode": sslmode,
            "connect_timeout": connect_timeout,
        },
    }


DATABASES = {
    "default": parse_database_url(os.environ.get("DATABASE_URL"), DB_CONNECT_TIMEOUT_SECONDS)
}
