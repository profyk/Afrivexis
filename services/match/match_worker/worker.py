"""Runs the match worker: `python -m match_worker.worker`, or with `--once` to do everything that waits and stop."""
from __future__ import annotations

import asyncio
import logging
import signal
import sys
from collections.abc import Awaitable, Callable

from . import config
from .compare import next_change, stuck, sweep
from .db import close_pool, open_pool, transaction

log = logging.getLogger("afrivexis.match")
IDLE = 1  # seconds between two looks at an empty queue
JOBS: dict[str, tuple[float, Callable[[], Awaitable[int]]]] = {"match_worker_sweep": (120, sweep), "match_worker_stuck": (600, stuck)}  # name -> (seconds between runs, work)


async def report(name: str, n: int = 0, error: str | None = None) -> None:
    """Shown under System health in the admin panel."""
    async with transaction() as db:
        await db.run("""insert into job_runs (name, last_run_at, last_ok, last_error, last_count) values (%(j)s, now(), %(ok)s, %(e)s, %(n)s)
            on conflict (name) do update set last_run_at = now(), last_ok = excluded.last_ok, last_error = excluded.last_error, last_count = excluded.last_count""", j=name, ok=error is None, e=error, n=n)


async def run_job(name: str) -> None:
    async with transaction() as lock:  # held while the work runs in its own transactions, so only one copy does it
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


async def _answer(stop: asyncio.Event) -> None:
    while not stop.is_set():
        try:
            if not await next_change():
                await _sleep(stop, IDLE)
        except Exception:  # noqa: BLE001
            log.exception("the queue could not be read")
            await _sleep(stop, 5)


async def main(once: bool) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    if config.SENTRY_DSN:
        import sentry_sdk
        sentry_sdk.init(config.SENTRY_DSN, environment=config.ENVIRONMENT, send_default_pii=False)
    await open_pool()
    try:
        if once:
            for name in JOBS:
                await run_job(name)
            while await next_change():
                pass
            return
        stop = asyncio.Event()
        for sig in (signal.SIGTERM, signal.SIGINT):
            asyncio.get_running_loop().add_signal_handler(sig, stop.set)
        log.info("the match worker is ready")
        await asyncio.gather(_every(stop, 10, lambda: report("match_worker")), *(_answer(stop) for _ in range(config.AT_ONCE)),
                             *(_every(stop, seconds, lambda name=name: run_job(name)) for name, (seconds, _) in JOBS.items()))  # type: ignore[misc]
    finally:
        await close_pool()


if __name__ == "__main__":
    asyncio.run(main("--once" in sys.argv))
