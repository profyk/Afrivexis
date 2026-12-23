"""Reads the official sources into a local database, for scripts/saved_pages.py.

    uv run python -m scripts.official_sources            # country figures from the World Bank
    uv run python -m scripts.official_sources --tenders  # and South Africa's open tenders
"""
import asyncio
import sys
from urllib.parse import urlsplit

from app.config import settings
from app.db import close_pool, open_pool, transaction
from app.importers import country_figures, run_import


async def main(tenders: bool) -> None:
    if urlsplit(settings().database_url).hostname not in ("127.0.0.1", "localhost"):
        raise SystemExit("This switches an import on, so it only runs against a database on this computer.")
    await open_pool()
    print(f"{await country_figures.update()} country figures")
    if tenders:
        async with transaction() as db:
            await db.run("update data_sources set import_enabled = true where code = 'etenders_za'")
        result = await run_import("etenders_za")
        print(result)
        if result["error"]:
            raise SystemExit("The tender service stopped before the end.")
    await close_pool()


if __name__ == "__main__":
    asyncio.run(main("--tenders" in sys.argv))
