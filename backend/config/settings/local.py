from . import base as _base
from .base import *  # noqa: F403

DEBUG = True

if not _base.SECRET_KEY:
    SECRET_KEY = "dev-insecure-local-key-do-not-use-in-production-0123456789abcdef"  # noqa: S105

if not _base.CORS_ALLOWED_ORIGINS:
    CORS_ALLOWED_ORIGINS = ["http://localhost:3000", "http://localhost:5173"]

# Real database mode: NO fake nodb auth, NO hardcoded fixture data.
DEMO_AUTH_ENABLED = False
USE_FIXTURE_PROVIDERS = False
SHOW_DEMO_CREDENTIALS = _base._env_bool("SHOW_DEMO_CREDENTIALS", default=True)

# HttpOnly signed-cookie sessions for web pages (keeps /api JWT untouched).
SESSION_ENGINE = "django.contrib.sessions.backends.signed_cookies"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = False
SESSION_COOKIE_AGE = 60 * 60 * 8
CSRF_COOKIE_HTTPONLY = False
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = False
MESSAGE_STORAGE = "django.contrib.messages.storage.cookie.CookieStorage"

STATIC_URL = "/static/"
STATICFILES_DIRS = [_base.BASE_DIR / "apps" / "web" / "static"]
