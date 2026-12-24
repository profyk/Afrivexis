"""Runs the feed worker: `python -m feed_worker.worker`, or with `--once` to do everything that waits and stop."""
from __future__ import annotations

import asyncio
import logging
import signal
import sys
from collections.abc import Awaitable, Callable

from . import config
from .daily import find_matches
from .db import close_pool, open_pool, transaction
from .learn import count_crowds, forget, learn
from .lists import next_list, next_try
from .posts import drop_closed, read_new

log = logging.getLogger("afrivexis.feed")
IDLE = .25  # seconds between two looks at the queue
# name -> (seconds between runs, work). Only one worker at a time does each of these.
JOBS: dict[str, tuple[float, Callable[[], Awaitable[int]]]] = {"feed_worker_posts": (60, read_new), "feed_worker_closed": (900, drop_closed), "feed_worker_crowds": (600, count_crowds), "feed_worker_daily": (900, find_matches), "feed_worker_forget": (21600, forget)}


async def report(name: str, n: int = 0, error: str | None = None) -> None:
    """Shown under System health in the admin panel. The backend also reads `feed_worker` here, to know whether it makes sense to wait for a list."""
    async with transaction() as db:
        await db.run("insert into job_runs values (%(j)s, now(), %(ok)s, %(e)s, %(n)s) on conflict (name) do update set last_run_at = now(), last_ok = excluded.last_ok, last_error = excluded.last_error, last_count = excluded.last_count", j=name, ok=error is None, e=error, n=n)


async def run_job(name: str) -> None:
    async with transaction() as lock:  # held while the work runs in its own transactions
        if not await lock.val("select pg_try_advisory_xact_lock(hashtext(%(k)s))", k=f"job:{name}"):
            return
        try:
            await report(name, await JOBS[name][1]())
        except Exception as e:  # noqa: BLE001 - the next run may work, and the other jobs must go on
            log.exception("%s failed", name)
            await report(name, error=f"{type(e).__name__}: {e}"[:500])


async def _sleep(stop: asyncio.Event, seconds: float) -> None:
    try:
        await asyncio.wait_for(stop.wait(), seconds)
    except TimeoutError:
        pass


async def _every(stop: asyncio.Event, seconds: float, work: Callable[[], Awaitable[object]]) -> None:
    while not stop.is_set():
        try:
            await work()
        except Exception:  # noqa: BLE001 - the database may be away for a moment
            log.exception("a round failed")
            await _sleep(stop, 5)
        await _sleep(stop, seconds)


async def _answer(stop: asyncio.Event, work: Callable[[], Awaitable[bool]]) -> None:
    while not stop.is_set():
        try:
            if not await work():
                await _sleep(stop, IDLE)
        except Exception:  # noqa: BLE001
            log.exception("the queue could not be read")
            await _sleep(stop, 5)


async def _learn_all() -> int:
    n = 0
    while got := await learn():
        n += got
    return n


async def main(once: bool) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    if config.SENTRY_DSN:
        import sentry_sdk
        sentry_sdk.init(config.SENTRY_DSN, environment=config.ENVIRONMENT, send_default_pii=False)
    await open_pool()
    try:
        if once:
            await run_job("feed_worker_posts")
            await run_job("feed_worker_closed")
            await _learn_all()
            for name in ("feed_worker_crowds", "feed_worker_daily", "feed_worker_forget"):
                await run_job(name)
            while await next_list() or await next_try():
                pass
            return
        stop = asyncio.Event()
        for sig in (signal.SIGTERM, signal.SIGINT):
            asyncio.get_running_loop().add_signal_handler(sig, stop.set)
        log.info("the feed worker is ready")
        await asyncio.gather(
            _every(stop, 10, lambda: report("feed_worker")), _every(stop, 1, _learn_all), _answer(stop, next_try),
            *(_answer(stop, next_list) for _ in range(config.LISTS_AT_ONCE)),
            *(_every(stop, seconds, lambda name=name: run_job(name)) for name, (seconds, _) in JOBS.items()))  # type: ignore[misc]
    finally:
        await close_pool()


if __name__ == "__main__":
    asyncio.run(main("--once" in sys.argv))
