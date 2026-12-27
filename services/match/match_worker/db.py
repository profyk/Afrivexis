"""The database, as the role `match_worker`. That role can't read people, email addresses, phone numbers, messages or files."""
from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from psycopg import AsyncConnection
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from . import config

_pool: AsyncConnectionPool | None = None


async def open_pool() -> None:
    global _pool
    if _pool is None:
        # prepare_threshold=None keeps this safe behind Supabase's transaction pooler
        _pool = AsyncConnectionPool(config.DATABASE_URL, min_size=1, max_size=config.AT_ONCE + 5, open=False, kwargs={"row_factory": dict_row, "prepare_threshold": None})
        await _pool.open(wait=True)


async def close_pool() -> None:
    global _pool
    if _pool:
        await _pool.close()
        _pool = None


class Db:
    def __init__(self, conn: AsyncConnection) -> None:
        self.conn = conn

    async def all(self, sql: str, **params: Any) -> list[dict[str, Any]]:
        return await (await self.conn.execute(sql, params)).fetchall()  # type: ignore[arg-type,return-value]

    async def one(self, sql: str, **params: Any) -> dict[str, Any] | None:
        return await (await self.conn.execute(sql, params)).fetchone()  # type: ignore[arg-type,return-value]

    async def val(self, sql: str, **params: Any) -> Any:
        row = await self.one(sql, **params)
        return next(iter(row.values())) if row else None

    async def run(self, sql: str, **params: Any) -> int:
        return (await self.conn.execute(sql, params)).rowcount  # type: ignore[arg-type]

    async def many(self, sql: str, rows: list[dict[str, Any]]) -> None:
        if rows:
            async with self.conn.cursor() as c:
                await c.executemany(sql, rows)  # type: ignore[arg-type]


@asynccontextmanager
async def transaction() -> AsyncIterator[Db]:
    if _pool is None:
        raise RuntimeError("The database is not open")
    async with _pool.connection() as conn, conn.transaction():
        await conn.execute("select set_config('search_path', 'app, public, extensions', true), set_config('statement_timeout', '120s', true), set_config('role', 'match_worker', true)")
        yield Db(conn)
