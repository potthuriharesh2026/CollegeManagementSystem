from __future__ import annotations

import logging
import threading
import time

import redis
from django.conf import settings

_log = logging.getLogger(__name__)
_MEM_LOCK = threading.Lock()
_MEM_WINDOWS: dict[str, list[float]] = {}


def check_and_increment_rate_limit(
    bucket: str,
    identifier: str,
    *,
    limit: int,
    window_seconds: int,
) -> bool:
    """Increment sliding/fixed counter for (bucket, identifier); return True if within limit."""
    key = f"cmbackend:rl:{bucket}:{identifier}"
    try:
        client = redis.Redis.from_url(
            settings.REDIS_URL,
            socket_connect_timeout=0.3,
            socket_timeout=0.3,
        )
        try:
            pipe = client.pipeline()
            pipe.incr(key)
            pipe.ttl(key)
            count, ttl = pipe.execute()
            if int(ttl) < 0:
                client.expire(key, window_seconds)
            return int(count) <= limit
        finally:
            client.close()
    except Exception as exc:
        _log.debug("Redis rate-limit fallback for %s: %s", bucket, exc)

    now = time.monotonic()
    cutoff = now - window_seconds
    with _MEM_LOCK:
        hits = [ts for ts in _MEM_WINDOWS.get(key, []) if ts > cutoff]
        hits.append(now)
        _MEM_WINDOWS[key] = hits
        return len(hits) <= limit


def get_rate_limit_count(bucket: str, identifier: str, *, window_seconds: int) -> int:
    """Return current hit count in window without incrementing."""
    key = f"cmbackend:rl:{bucket}:{identifier}"
    try:
        client = redis.Redis.from_url(
            settings.REDIS_URL,
            socket_connect_timeout=0.3,
            socket_timeout=0.3,
        )
        try:
            val = client.get(key)
            return int(val) if val is not None else 0
        finally:
            client.close()
    except Exception as exc:
        _log.debug("Redis rate-limit read fallback for %s: %s", bucket, exc)

    now = time.monotonic()
    cutoff = now - window_seconds
    with _MEM_LOCK:
        hits = [ts for ts in _MEM_WINDOWS.get(key, []) if ts > cutoff]
        _MEM_WINDOWS[key] = hits
        return len(hits)


def clear_rate_limit(bucket: str, identifier: str | None = None) -> None:
    """Clear rate-limit state for an identifier or bucket prefix."""
    prefix = (
        f"cmbackend:rl:{bucket}:{identifier}"
        if identifier is not None
        else f"cmbackend:rl:{bucket}:"
    )
    try:
        client = redis.Redis.from_url(
            settings.REDIS_URL,
            socket_connect_timeout=0.3,
            socket_timeout=0.3,
        )
        try:
            if identifier is not None:
                client.delete(prefix)
            else:
                keys = list(client.scan_iter(match=f"{prefix}*"))
                if keys:
                    client.delete(*keys)
        finally:
            client.close()
    except Exception as exc:
        _log.debug("Redis rate-limit clear fallback for %s: %s", bucket, exc)

    with _MEM_LOCK:
        if identifier is not None:
            _MEM_WINDOWS.pop(prefix, None)
        else:
            for k in [k for k in _MEM_WINDOWS if k.startswith(prefix)]:
                _MEM_WINDOWS.pop(k, None)
