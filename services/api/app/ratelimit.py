"""Request limits. In memory for one instance; shared through Redis when REDIS_URL is set."""
from __future__ import annotations

import logging
import time

from redis.asyncio import Redis
from redis.exceptions import RedisError

from .config import settings
from .errors import ApiError

log = logging.getLogger("afrivexis.ratelimit")
MOST = 50_000
_hits: dict[str, tuple[float, int]] = {}  # key -> (when its window ends, how many)
_redis: Redis | None = None


async def hit(name: str, who: str, limit: int, seconds: int) -> None:
    window = int(time.time()) // seconds
    key, ends = f"rl:{name}:{who}", (window + 1) * seconds
    count = await _shared(f"{key}:{window}", seconds) if settings().redis_url else None
    if (count if count is not None else _count(key, ends)) > limit:
        raise ApiError(429, "too_many_requests", "Too many requests. Please wait a moment and try again.")


async def _shared(key: str, seconds: int) -> int | None:
    """None when Redis does not answer. Each server then counts for itself, so the limits stay and the API keeps working."""
    global _redis
    _redis = _redis or Redis.from_url(settings().redis_url, socket_timeout=1, socket_connect_timeout=1)
    try:
        async with _redis.pipeline(transaction=True) as p:  # together, so a count can never stay without an end
            return int((await p.incr(key).expire(key, seconds).execute())[0])
    except (RedisError, OSError, TimeoutError):
        log.warning("Redis does not answer, counting on this server")
        return None


def _count(key: str, ends: float) -> int:
    old = _hits.pop(key, None)
    count = old[1] + 1 if old and old[0] == ends else 1
    if len(_hits) >= MOST:
        _make_room()
    _hits[key] = (ends, count)  # last in line, because it was used last
    return count


def _make_room() -> None:
    """Drops what is over, then what was used longest ago. Someone who floods us with new names can't wipe the count of everyone."""
    now = time.time()
    for k in [k for k, (ends, _) in _hits.items() if ends <= now]:
        del _hits[k]
    for k in list(_hits)[: max(0, len(_hits) - MOST * 9 // 10)]:
        del _hits[k]


def reset() -> None:
    _hits.clear()
