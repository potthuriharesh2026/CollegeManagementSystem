from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403

DEBUG = False

if not SECRET_KEY or len(SECRET_KEY) < 32:  # noqa: F405
    raise ImproperlyConfigured(
        "DJANGO_SECRET_KEY must be set and at least 32 characters in production."
    )

if not ALLOWED_HOSTS or "*" in ALLOWED_HOSTS:  # noqa: F405
    raise ImproperlyConfigured(
        "ALLOWED_HOSTS must be explicitly configured without '*' in production."
    )

if CORS_ALLOW_ALL_ORIGINS:  # noqa: F405
    raise ImproperlyConfigured("CORS_ALLOW_ALL_ORIGINS must remain False in production.")

if (
    not FINANCE_WEBHOOK_SECRET  # noqa: F405
    or len(FINANCE_WEBHOOK_SECRET) < 16  # noqa: F405
    or FINANCE_WEBHOOK_SECRET == SECRET_KEY  # noqa: F405
):
    raise ImproperlyConfigured(
        "FINANCE_WEBHOOK_SECRET must be set independently of DJANGO_SECRET_KEY in production."
    )

SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
