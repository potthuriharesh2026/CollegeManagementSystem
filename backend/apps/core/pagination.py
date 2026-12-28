from __future__ import annotations

import msgspec


class PageMeta(msgspec.Struct):
    """Standard pagination metadata for list endpoints."""

    page: int
    page_size: int
    total: int
    total_pages: int


def build_page_meta(*, page: int, page_size: int, total: int) -> PageMeta:
    """Compute bounded pagination metadata."""
    safe_page = max(1, page)
    safe_size = max(1, min(page_size, 100))
    total_pages = max(1, (total + safe_size - 1) // safe_size) if total > 0 else 1
    return PageMeta(
        page=safe_page,
        page_size=safe_size,
        total=total,
        total_pages=total_pages,
    )
