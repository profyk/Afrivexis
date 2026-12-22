"""Public counts that are heavy to work out and the same for every visitor. Each copy of the API keeps its own for a few minutes."""
from __future__ import annotations

import time
from collections.abc import Awaitable, Callable
from typing import Any

from .config import settings

_store: dict[tuple, tuple[float, Any]] = {}


async def keep(key: tuple, work: Callable[[], Awaitable[Any]]) -> Any:
    found = _store.get(key)
    if found and found[0] > time.monotonic():
        return found[1]
    value = await work()
    _store.pop(key, None)
    if len(_store) >= 200:
        _store.pop(next(iter(_store)))
    _store[key] = (time.monotonic() + settings().stats_seconds, value)
    return value


def reset() -> None:
    _store.clear()
