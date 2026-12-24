from . import base as _base
from .base import *  # noqa: F403

DEBUG = True

if not _base.SECRET_KEY:
    SECRET_KEY = "dev-insecure-local-key-do-not-use-in-production-0123456789abcdef"  # noqa: S105

if not _base.CORS_ALLOWED_ORIGINS:
    CORS_ALLOWED_ORIGINS = ["http://localhost:3000", "http://localhost:5173"]
