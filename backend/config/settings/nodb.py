"""No-database settings for Phases 1-5 (Django templates + fixture providers).

Uses signed-cookie sessions, demo auth, and fixture data providers with zero
dependency on PostgreSQL, SQLite, Redis, Celery, S3/MinIO, or ClamAV.
NEVER use this settings module in production.
"""

from __future__ import annotations

import os

from .base import *  # noqa: F403

DEBUG = True
SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY",
    "nodb-dev-only-secret-key-do-not-use-in-production-32bytes!",
)
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "testserver"]

# Strictly no database until Phase 6.
DATABASES: dict[str, object] = {}

# Signed-cookie sessions + cookie messages (no DB tables needed).
SESSION_ENGINE = "django.contrib.sessions.backends.signed_cookies"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = False
SESSION_COOKIE_AGE = 60 * 60 * 8  # 8 hours
CSRF_COOKIE_HTTPONLY = False  # HTMX/JS reads X-CSRFToken cookie
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = False
MESSAGE_STORAGE = "django.contrib.messages.storage.cookie.CookieStorage"

# Explicitly enable fake/demo auth and fixture providers for nodb dev only.
DEMO_AUTH_ENABLED = True
USE_FIXTURE_PROVIDERS = True

# In nodb mode, avoid Redis/Celery/S3/ClamAV dependencies.
CELERY_TASK_ALWAYS_EAGER = True
CELERY_BROKER_URL = "memory://"
CELERY_RESULT_BACKEND = "cache+memory://"
MALWARE_SCANNER_BACKEND = "stub"

# Add apps.web if not already present (base.py will include it once registered).
INSTALLED_APPS = list(INSTALLED_APPS)  # noqa: F405
if "apps.web" not in INSTALLED_APPS:
    INSTALLED_APPS.append("apps.web")

# Configure templates directory + static files for native Rust static handler.
STATIC_URL = "/static/"
STATICFILES_DIRS: list[object] = [BASE_DIR / "apps" / "web" / "static"]  # noqa: F405
# APP_DIRS=True in base.py discovers apps/web/templates and apps/web/static automatically.

# Keep middleware empty of DB-backed auth for web router checks; web router applies
# SessionMiddleware, CsrfViewMiddleware, and MessageMiddleware selectively.
CORS_ALLOW_ALL_ORIGINS = False
CORS_ALLOWED_ORIGINS = []

# Explicit dev-safe security headers.
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
