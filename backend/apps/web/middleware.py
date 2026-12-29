"""Shared router middleware scoped ONLY to Django template web routes."""

from __future__ import annotations

from django.contrib.messages.middleware import MessageMiddleware
from django.contrib.sessions.middleware import SessionMiddleware
from django.middleware.csrf import CsrfViewMiddleware
from django_bolt.middleware.django_adapter import DjangoMiddlewareStack


def build_web_middleware() -> list[DjangoMiddlewareStack]:
    """Return the Django middleware stack applied strictly to web routers."""
    return [
        DjangoMiddlewareStack([SessionMiddleware, CsrfViewMiddleware, MessageMiddleware]),
    ]
