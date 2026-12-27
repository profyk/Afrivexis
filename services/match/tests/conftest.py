"""The rules are tested without a database. The rest runs against a real local Supabase database, as the worker's own role."""
import os
import uuid
from urllib.parse import urlsplit

if os.environ.get("TEST_DATABASE_URL"):
    os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
os.environ.setdefault("DATABASE_URL", "postgresql://postgres:postgres@127.0.0.1:54322/postgres")
if urlsplit(os.environ["DATABASE_URL"]).hostname not in ("127.0.0.1", "localhost"):
    raise SystemExit("Tests erase data, so they only run against a database on this computer.")

import psycopg
import pytest
from psycopg.rows import dict_row

from match_worker.compare import known, next_change
from match_worker.db import close_pool, open_pool


async def sql(text: str, **kw) -> list[dict]:
    """As the owner of the database, for what the backend would do."""
    async with await psycopg.AsyncConnection.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as c:
        await c.execute("set search_path = app, public, extensions")
        cur = await c.execute(text, kw)
        return await cur.fetchall() if cur.description else []


@pytest.fixture(scope="session")
async def database():
    await open_pool()
    yield
    await close_pool()


@pytest.fixture
async def world(database):
    """Nothing to match but what the test puts there."""
    await sql("delete from business_needs")
    await sql("update organisations set status = 'suspended' where status = 'active'")
    for t in ("match_offers", "match_needs", "business_matches", "match_queue"):
        await sql(f"delete from {t}")
    await sql("update feature_flags set enabled = true where key = 'business_matching'")
    known.at = float("-inf")


async def business(country: str = "ZA", *sectors: str, published: bool = True) -> uuid.UUID:
    uid = uuid.uuid4()
    await sql("insert into users (id, email, display_name) values (%(u)s, %(e)s, 'Test Person')", u=uid, e=f"{uid.hex[:10]}@example.com")
    org = (await sql("insert into organisations (name, kind, country_code, status, created_by) values (%(n)s, 'registered', %(c)s, 'active', %(u)s) returning id", n=f"Business {uid.hex[:6]}", c=country, u=uid))[0]["id"]
    await sql("insert into company_profiles (organisation_id, slug) values (%(o)s, 'm-' || %(o)s::text) on conflict do nothing", o=org)
    await sql("update company_profiles set published = %(p)s where organisation_id = %(o)s", p=published, o=org)
    await sql("insert into company_sectors select %(o)s, id from sectors where code = any(%(s)s)", o=org, s=list(sectors))
    return org


async def abroad(country: str = "CN", *sectors: str) -> uuid.UUID:
    """A checked seller outside Africa with a plan, who may show products."""
    org = await business(country, *sectors)
    await sql("update organisations set international = true, supplies = true, buys = false, registration_number = 'T-1', official_url = 'https://example.com' where id = %(o)s", o=org)
    await sql("insert into verification_cases (organisation_id, level, status, decided_at, expires_on) values (%(o)s, 2, 'approved', now(), current_date + 300)", o=org)
    await sql("insert into subscriptions (organisation_id, plan_code) values (%(o)s, 'international')", o=org)
    return org


async def product(org: uuid.UUID, name: str = "NPK fertilizer, 50 kg bags", reach: tuple = ("NG",), kind: str = "product", **kw) -> uuid.UUID:
    vals = {"organisation_id": org, "kind": kind, "name": name, "delivers_to": list(reach), **kw}
    return (await sql(f"insert into company_offerings ({', '.join(vals)}) values ({', '.join(f'%({k})s' for k in vals)}) returning id", **vals))[0]["id"]


async def need(org: uuid.UUID, title: str = "Fertiliser for maize", country: str = "NG", **kw) -> uuid.UUID:
    vals = {"organisation_id": org, "kind": "product", "title": title, "country_code": country, **kw}
    return (await sql(f"insert into business_needs (created_by, {', '.join(vals)}) select created_by, {', '.join(f'%({k})s' for k in vals)} from organisations where id = %(organisation_id)s returning id", **vals))[0]["id"]


async def work() -> None:
    while await next_change():
        pass


async def found(state: str = "open") -> list[dict]:
    return await sql("select * from business_matches where state = %(s)s order by points desc, id", s=state)
