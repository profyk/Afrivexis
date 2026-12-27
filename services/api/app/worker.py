"""Runs the background jobs: `python -m app.worker`, or `python -m app.worker --once` for a scheduler."""
from __future__ import annotations

import asyncio
import logging
import signal
import sys
import time

from .config import settings
from .db import close_pool, open_pool, pool
from .jobs import JOBS

# These wait on outside services or have much to do, so they run beside the others and must not hold up emails.
SLOW = {"payments", "imports", "country_figures", "media_checks", "video_links", "push", "push_receipts", "whatsapp", "webhooks", "alerts", "reminders", "projects", "privacy", "storage_trash", "feed_offers", "followers", "feed_matches", "business_matches"}
log = logging.getLogger("afrivexis.worker")


async def run_job(name: str) -> None:
    async with pool().connection() as conn:
        await conn.set_autocommit(True)
        got = await (await conn.execute("select pg_try_advisory_lock(hashtext(%s)) as ok", (f"job:{name}",))).fetchone()
        if not got["ok"]:  # type: ignore[index, call-overload]
            return
        try:
            started = time.monotonic()
            n, error = 0, None
            try:
                n = await JOBS[name][1]()
            except Exception as e:
                error = f"{type(e).__name__}: {e}"[:500]
                raise
            finally:
                await conn.execute("insert into app.job_runs values (%s, now(), %s, %s, %s) on conflict (name) do update set last_run_at = now(), last_ok = excluded.last_ok, last_error = excluded.last_error, last_count = excluded.last_count", (name, error is None, error, n or 0))
            if n:
                log.info("%s: %s in %.1fs", name, n, time.monotonic() - started)
        except Exception:
            log.exception("job %s failed", name)
        finally:
            await conn.execute("select pg_advisory_unlock(hashtext(%s))", (f"job:{name}",))
            await conn.set_autocommit(False)


async def main(once: bool) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    if settings().sentry_dsn:
        import sentry_sdk
        sentry_sdk.init(settings().sentry_dsn, environment=settings().environment, send_default_pii=False)
    await open_pool()
    stop = asyncio.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        asyncio.get_running_loop().add_signal_handler(sig, stop.set)
    due = dict.fromkeys(JOBS, 0.0)
    # Each running job holds one connection for its lock and uses one more. Without a limit they could all wait for each other.
    room = asyncio.Semaphore(max(1, (settings().db_pool_max - 2) // 2))

    async def run_beside(name: str) -> None:
        async with room:
            await run_job(name)
    beside: dict[str, asyncio.Task[None]] = {}
    while not stop.is_set():
        for name, (every, _) in JOBS.items():
            if time.monotonic() >= due[name] and not stop.is_set():
                if name in SLOW and not once:
                    if name in beside and not beside[name].done():
                        continue
                    beside[name] = asyncio.create_task(run_beside(name))
                else:
                    await run_job(name)
                due[name] = time.monotonic() + every
        if once:
            break
        try:
            await asyncio.wait_for(stop.wait(), 5)
        except TimeoutError:
            pass
    for task in beside.values():
        task.cancel()
    await asyncio.gather(*beside.values(), return_exceptions=True)
    await close_pool()


if __name__ == "__main__":
    asyncio.run(main("--once" in sys.argv))
