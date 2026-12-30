import os
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(BASE_DIR / ".env")


def _env_list(name: str, default: str = "") -> list[str]:
    raw = os.environ.get(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _build_database_config() -> dict[str, Any]:
    database_url = os.environ.get("DATABASE_URL", "").strip()
    options: dict[str, Any] = {}

    if database_url:
        parsed = urlparse(database_url)
        query = parse_qs(parsed.query)
        host = parsed.hostname or "localhost"
        port = str(parsed.port or "5432")
        name = unquote(parsed.path.lstrip("/")) or "postgres"
        user = unquote(parsed.username or "")
        password = unquote(parsed.password or "")

        sslmode = (
            query.get("sslmode", [None])[0]
            or os.environ.get("POSTGRES_SSLMODE", "").strip()
            or None
        )
    else:
        host = os.environ.get("POSTGRES_HOST", "localhost")
        port = os.environ.get("POSTGRES_PORT", "5432")
        name = os.environ.get("POSTGRES_DB", "cmbackend")
        user = os.environ.get("POSTGRES_USER", "cm_app")
        password = os.environ.get("POSTGRES_PASSWORD", "cm_app_password")
        sslmode = os.environ.get("POSTGRES_SSLMODE", "").strip() or None

    is_supabase = host.endswith(".supabase.com") or host.endswith(".supabase.co")
    is_transaction_pooler = port == "6543" or (is_supabase and "pooler." in host and port == "6543")

    if not sslmode and is_supabase:
        sslmode = "require"
    if sslmode:
        options["sslmode"] = sslmode

    disable_server_side_cursors = _env_bool(
        "DB_DISABLE_SERVER_SIDE_CURSORS", default=is_transaction_pooler
    )
    default_conn_max_age = "0" if is_transaction_pooler else "60"
    conn_max_age = int(os.environ.get("DB_CONN_MAX_AGE", default_conn_max_age))

    config: dict[str, Any] = {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": name,
        "USER": user,
        "PASSWORD": password,
        "HOST": host,
        "PORT": port,
        "CONN_MAX_AGE": conn_max_age,
        "DISABLE_SERVER_SIDE_CURSORS": disable_server_side_cursors,
    }
    if options:
        config["OPTIONS"] = options
    return config


SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
DEBUG = os.environ.get("DJANGO_DEBUG", "false").lower() == "true"
ALLOWED_HOSTS = _env_list("ALLOWED_HOSTS", "localhost,127.0.0.1")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django_bolt",
    "apps.core",
    "apps.system",
    "apps.communication",
    "apps.academic",
    "apps.hr",
    "apps.finance",
    "apps.admission",
    "apps.teaching",
    "apps.examination",
    "apps.campus_ops",
    "apps.student_dev",
    "apps.placement",
    "apps.research",
    "apps.graduation",
    "apps.alumni",
    "apps.accreditation",
    "apps.portal",
    "apps.web",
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

ROOT_URLCONF = "config.urls"
AUTH_USER_MODEL = "system.User"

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
            ],
        },
    },
]

DATABASES = {
    "default": _build_database_config(),
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 12},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Kolkata"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATIC_ROOT.mkdir(parents=True, exist_ok=True)
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# django-bolt configuration
BOLT_API = ["config.api:api"]
BOLT_MAX_UPLOAD_SIZE = int(os.environ.get("BOLT_MAX_UPLOAD_SIZE", str(10 * 1024 * 1024)))
BOLT_ALLOWED_HOSTS = ALLOWED_HOSTS

# Strict CORS
CORS_ALLOWED_ORIGINS = _env_list("CORS_ALLOWED_ORIGINS")
CORS_ALLOW_ALL_ORIGINS = False
CORS_ALLOW_CREDENTIALS = True
CORS_ALLOW_HEADERS = [
    "Authorization",
    "Content-Type",
    "Idempotency-Key",
    "X-API-Key",
    "X-Request-ID",
]

# Redis & Celery
REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
CELERY_BROKER_URL = os.environ.get("CELERY_BROKER_URL", REDIS_URL)
CELERY_RESULT_BACKEND = os.environ.get("CELERY_RESULT_BACKEND", "redis://localhost:6379/1")
CELERY_TASK_SERIALIZER = "json"
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = TIME_ZONE

# S3 / MinIO Object Storage
S3_ENDPOINT_URL = os.environ.get("S3_ENDPOINT_URL", "http://localhost:9000")
S3_ACCESS_KEY_ID = os.environ.get("S3_ACCESS_KEY_ID", "minioadmin")
S3_SECRET_ACCESS_KEY = os.environ.get("S3_SECRET_ACCESS_KEY", "minioadmin")
S3_BUCKET_NAME = os.environ.get("S3_BUCKET_NAME", "cm-documents")
S3_REGION_NAME = os.environ.get("S3_REGION_NAME", "us-east-1")
S3_PRESIGNED_EXPIRY_SECONDS = int(os.environ.get("S3_PRESIGNED_EXPIRY_SECONDS", "300"))

# Uploads & Malware Scanner
MALWARE_SCANNER_BACKEND = os.environ.get("MALWARE_SCANNER_BACKEND", "stub")
CLAMAV_HOST = os.environ.get("CLAMAV_HOST", "localhost")
CLAMAV_PORT = int(os.environ.get("CLAMAV_PORT", "3310"))
ALLOWED_UPLOAD_MIME_TYPES = {
    "application/pdf",
    "image/jpeg",
    "image/png",
    "image/webp",
    "text/csv",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}

# Auth / MFA
JWT_ACCESS_EXPIRES_SECONDS = int(os.environ.get("JWT_ACCESS_EXPIRES_SECONDS", "900"))
JWT_REFRESH_EXPIRES_SECONDS = int(os.environ.get("JWT_REFRESH_EXPIRES_SECONDS", "604800"))
MFA_ISSUER_NAME = os.environ.get("MFA_ISSUER_NAME", "CollegeManagementSystem")
FINANCE_WEBHOOK_SECRET = os.environ.get("FINANCE_WEBHOOK_SECRET", "")

LOG_LEVEL = os.environ.get("API_LOG_LEVEL", "INFO")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {
        "request_id": {
            "()": "apps.core.logging.RequestIdFilter",
        },
    },
    "formatters": {
        "json": {
            "()": "apps.core.logging.JsonFormatter",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "filters": ["request_id"],
            "formatter": "json",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": LOG_LEVEL,
    },
    "loggers": {
        "django": {
            "handlers": ["console"],
            "level": LOG_LEVEL,
            "propagate": False,
        },
        "apps": {
            "handlers": ["console"],
            "level": LOG_LEVEL,
            "propagate": False,
        },
    },
}
