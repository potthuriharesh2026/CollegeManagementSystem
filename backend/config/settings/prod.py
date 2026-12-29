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

if MALWARE_SCANNER_BACKEND != "clamav":  # noqa: F405
    raise ImproperlyConfigured(
        "MALWARE_SCANNER_BACKEND must be set to 'clamav' in production."
    )

if S3_ACCESS_KEY_ID == "minioadmin" or S3_SECRET_ACCESS_KEY == "minioadmin":  # noqa: F405
    raise ImproperlyConfigured(
        "Default MinIO credentials must not be used in production."
    )

if globals().get("DEMO_AUTH_ENABLED", False):
    raise ImproperlyConfigured("DEMO_AUTH_ENABLED must be False in production.")

if globals().get("USE_FIXTURE_PROVIDERS", False):
    raise ImproperlyConfigured("USE_FIXTURE_PROVIDERS must be False in production.")

if not globals().get("DATABASES"):
    raise ImproperlyConfigured("DATABASES must be configured in production.")

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = _env_bool("SECURE_SSL_REDIRECT", default=True)  # noqa: F405
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
CSRF_TRUSTED_ORIGINS = _env_list("CSRF_TRUSTED_ORIGINS")  # noqa: F405
CELERY_TASK_ACKS_LATE = True
CELERY_TASK_REJECT_ON_WORKER_LOST = True
