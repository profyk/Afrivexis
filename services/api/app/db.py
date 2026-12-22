"""Database access.

Every request runs in one transaction as the `app_user` role with `app.user_id` set, so row-level
security filters whatever the code asks for. `ctx.system()` steps out of that role for the few
actions that write other people's rows (notifications, memberships), and only after a check.
"""
from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from psycopg import AsyncConnection
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool

from .config import settings

_pool: AsyncConnectionPool | None = None


async def open_pool() -> None:
    global _pool
    if _pool is None:
        _pool = AsyncConnectionPool(
            settings().database_url,
            min_size=1,
            max_size=settings().db_pool_max,
            open=False,
            # prepare_threshold=None keeps this safe behind Supabase's transaction pooler
            kwargs={"row_factory": dict_row, "prepare_threshold": None},
        )
        await _pool.open(wait=True)


async def close_pool() -> None:
    global _pool
    if _pool:
        await _pool.close()
        _pool = None


def pool() -> AsyncConnectionPool:
    if _pool is None:
        raise RuntimeError("Database pool is not open")
    return _pool


def _adapt(params: dict[str, Any] | None) -> dict[str, Any] | None:
    return {k: Jsonb(v) if isinstance(v, dict) else v for k, v in params.items()} if params else None


class Db:
    def __init__(self, conn: AsyncConnection):
        self.conn = conn
        self._system_depth = 0
        self._as_user = False

    async def all(self, sql: str, **params: Any) -> list[dict[str, Any]]:
        cur = await self.conn.execute(sql, _adapt(params))  # type: ignore[arg-type]
        return await cur.fetchall()  # type: ignore[return-value]

    async def one(self, sql: str, **params: Any) -> dict[str, Any] | None:
        cur = await self.conn.execute(sql, _adapt(params))  # type: ignore[arg-type]
        return await cur.fetchone()  # type: ignore[return-value]

    async def val(self, sql: str, **params: Any) -> Any:
        row = await self.one(sql, **params)
        return next(iter(row.values())) if row else None

    async def run(self, sql: str, **params: Any) -> int:
        return (await self.conn.execute(sql, _adapt(params))).rowcount  # type: ignore[arg-type]

    async def page(self, sql: str, page: int, size: int, **params: Any) -> dict[str, Any]:
        """`sql` must select `count(*) over() as total_`."""
        rows = await self.all(f"{sql} limit %(limit_)s offset %(offset_)s", limit_=size, offset_=(page - 1) * size, **params)
        total = rows[0]["total_"] if rows else 0
        for r in rows:
            r.pop("total_")
        return {"items": rows, "total": total, "page": page, "size": size}

    async def insert(self, table: str, returning: str = "id", **values: Any) -> dict[str, Any]:
        cols = ", ".join(values)
        marks = ", ".join(f"%({c})s" for c in values)
        row = await self.one(f"insert into {table} ({cols}) values ({marks}) returning {returning}", **values)  # noqa: S608 - names come from code
        assert row
        return row

    async def update(self, table: str, where: dict[str, Any], values: dict[str, Any], returning: str = "*") -> dict[str, Any] | None:
        if not values:
            cond = " and ".join(f"{c} = %({c})s" for c in where)
            return await self.one(f"select {returning} from {table} where {cond}", **where)  # noqa: S608
        sets = ", ".join(f"{c} = %({c})s" for c in values)
        cond = " and ".join(f"{c} = %(w_{c})s" for c in where)
        return await self.one(
            f"update {table} set {sets} where {cond} returning {returning}",  # noqa: S608
            **values,
            **{f"w_{k}": v for k, v in where.items()},
        )

    async def become_user(self, user_id: str | None, staff: bool) -> None:
        await self.conn.execute(
            "select set_config('app.user_id', %s, true), set_config('app.staff', %s, true)", (user_id or "", "on" if staff else "off")
        )
        await self.conn.execute("set local role app_user")
        self._as_user = True

    @asynccontextmanager
    async def system(self) -> AsyncIterator[Db]:
        if self._system_depth == 0 and self._as_user:
            await self.conn.execute("reset role")
        self._system_depth += 1
        try:
            yield self
        finally:
            self._system_depth -= 1
            if self._system_depth == 0 and self._as_user and not self.conn.info.transaction_status.name == "INERROR":
                await self.conn.execute("set local role app_user")


@asynccontextmanager
async def transaction() -> AsyncIterator[Db]:
    """A system transaction, for workers and the start of each request."""
    async with pool().connection() as conn, conn.transaction():
        await conn.execute("set local search_path = app, public, extensions")
        yield Db(conn)
