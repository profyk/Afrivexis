"""Request limits. In memory for one instance; shared through Redis when REDIS_URL is set."""
from __future__ import annotations

import time

from redis.asyncio import Redis

from .config import settings
from .errors import ApiError

_hits: dict[str, tuple[int, int]] = {}
_redis: Redis | None = None


async def hit(name: str, who: str, limit: int, seconds: int) -> None:
    global _redis
    window = int(time.time()) // seconds
    key = f"rl:{name}:{who}"
    if settings().redis_url:
        _redis = _redis or Redis.from_url(settings().redis_url)
        count = await _redis.incr(f"{key}:{window}")
        if count == 1:
            await _redis.expire(f"{key}:{window}", seconds)
    else:
        if len(_hits) > 50_000:
            _hits.clear()
        start, count = _hits.get(key, (window, 0))
        count = count + 1 if start == window else 1
        _hits[key] = (window, count)
    if count > limit:
        raise ApiError(429, "too_many_requests", "Too many requests. Please wait a moment and try again.")


def reset() -> None:
    _hits.clear()
