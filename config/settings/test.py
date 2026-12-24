import os

from .base import *  # noqa: F403

DEBUG = False
TESTING = True
SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY",
    "test-only-secret-key-not-for-prod-0123456789abcdefghijklmnopqrstuvwxyz",
)
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "testserver"]
CORS_ALLOWED_ORIGINS = ["http://localhost:3000"]

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]

CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True
MALWARE_SCANNER_BACKEND = "stub"
STORAGE_BACKEND = "memory"

# Tests run against PostgreSQL so migrations, constraints, and RLS policies are verified natively.
DATABASES["default"]["USER"] = os.environ.get("POSTGRES_TEST_USER", "postgres")  # noqa: F405
DATABASES["default"]["PASSWORD"] = os.environ.get("POSTGRES_TEST_PASSWORD", "postgres_password")  # noqa: F405
DATABASES["default"]["HOST"] = os.environ.get("POSTGRES_HOST", "localhost")  # noqa: F405
DATABASES["default"]["PORT"] = os.environ.get("POSTGRES_PORT", "5432")  # noqa: F405
