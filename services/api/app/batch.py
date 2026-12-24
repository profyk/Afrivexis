"""Many small pieces of work, where one that fails must never stop the others."""
from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable, Iterable
from typing import Any

from .db import Db, transaction

log = logging.getLogger("afrivexis.batch")


class Faults:
    """Collects what went wrong, and says so at the end. The job then shows as failed on the System health page, with everything else done."""

    def __init__(self) -> None:
        self.found: list[str] = []

    def add(self, what: str, e: Exception) -> None:
        log.error("%s failed", what, exc_info=e)
        self.found.append(f"{what}: {type(e).__name__}")

    def report(self) -> None:
        if self.found:
            raise RuntimeError(f"{len(self.found)} failed, the rest is done. {'; '.join(self.found[:5])}")

    async def guard(self, what: str, items: Iterable[dict[str, Any]], work: Callable[[dict[str, Any]], Awaitable[Any]]) -> int:
        """Does the work for every item, whatever happens to the others. Answers how many are done."""
        done = 0
        for x in items:
            try:
                await work(x)
                done += 1
            except Exception as e:  # noqa: BLE001 - one bad record must not stop the rest
                self.add(f"{what} {x.get('id') or x.get('user_id') or ''}".strip(), e)
        return done


async def each(faults: Faults, what: str, items: Iterable[dict[str, Any]], work: Callable[[Db, dict[str, Any]], Awaitable[Any]]) -> int:
    """The same, and every item gets its own transaction."""
    async def alone(x: dict[str, Any]) -> None:
        async with transaction() as db:
            await work(db, x)
    return await faults.guard(what, items, alone)
