from __future__ import annotations

import logging
import threading
import time

import redis
from django.conf import settings

_log = logging.getLogger(__name__)
_MEM_LOCK = threading.Lock()
_MEM_WINDOWS: dict[str, list[float]] = {}

_POOL_LOCK = threading.Lock()
_REDIS_POOLS: dict[str, redis.ConnectionPool] = {}

_INCR_WITH_EXPIRE_LUA = """
local current = redis.call('INCR', KEYS[1])
if current == 1 then
    redis.call('EXPIRE', KEYS[1], tonumber(ARGV[1]))
end
return current
"""


def _get_redis_client() -> redis.Redis:
    url = settings.REDIS_URL
    with _POOL_LOCK:
        pool = _REDIS_POOLS.get(url)
        if pool is None:
            pool = redis.ConnectionPool.from_url(
                url,
                socket_connect_timeout=0.3,
                socket_timeout=0.3,
                max_connections=32,
            )
            _REDIS_POOLS[url] = pool
    return redis.Redis(connection_pool=pool)


def check_and_increment_rate_limit(
    bucket: str,
    identifier: str,
    *,
    limit: int,
    window_seconds: int,
) -> bool:
    """Increment atomic counter for (bucket, identifier); return True if within limit."""
    key = f"cmbackend:rl:{bucket}:{identifier}"
    try:
        client = _get_redis_client()
        count = client.eval(_INCR_WITH_EXPIRE_LUA, 1, key, int(window_seconds))
        return int(count) <= limit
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
        client = _get_redis_client()
        val = client.get(key)
        return int(val) if val is not None else 0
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
        client = _get_redis_client()
        if identifier is not None:
            client.delete(prefix)
        else:
            keys = list(client.scan_iter(match=f"{prefix}*"))
            if keys:
                client.delete(*keys)
    except Exception as exc:
        _log.debug("Redis rate-limit clear fallback for %s: %s", bucket, exc)

    with _MEM_LOCK:
        if identifier is not None:
            _MEM_WINDOWS.pop(prefix, None)
        else:
            for k in [k for k in _MEM_WINDOWS if k.startswith(prefix)]:
                _MEM_WINDOWS.pop(k, None)
