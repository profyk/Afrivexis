"""The rules are tested without a database. The rest runs against a real local Supabase database, as the worker's own role."""
import os
import uuid
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit

if os.environ.get("TEST_DATABASE_URL"):
    os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
os.environ.setdefault("DATABASE_URL", "postgresql://postgres:postgres@127.0.0.1:54322/postgres")
if urlsplit(os.environ["DATABASE_URL"]).hostname not in ("127.0.0.1", "localhost"):
    raise SystemExit("Tests erase data, so they only run against a database on this computer.")

import psycopg
import pytest
from psycopg.rows import dict_row

from feed_worker.db import close_pool, open_pool

MINE = ("feed_index", "feed_words", "feed_signals", "feed_tastes", "feed_shown", "feed_crowds", "feed_queue", "feed_ready", "feed_notices", "feed_tries", "feed_removed")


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
    """Nothing in the feed but what the test puts there, apart from the lessons."""
    await sql("update opportunities set status = 'archived' where status in ('verified_active', 'unverified_lead', 'upcoming')")
    await sql("update organisations set status = 'suspended' where status = 'active'")
    await sql("delete from headlines")
    await sql("delete from feed_offers")
    await sql("update user_profiles set personalise = false")  # people from other tests stay out of the counts
    await sql("delete from job_runs where name like 'feed_worker%%'")
    await sql("update feature_flags set enabled = true where key in ('feed', 'feed_personal')")
    for t in MINE:
        await sql(f"delete from {t}")


async def person(country: str = "ZA", region: str | None = None, topics: tuple = (), sectors: tuple = (), labels: tuple = ()) -> uuid.UUID:
    uid = uuid.uuid4()
    await sql("insert into users (id, email, display_name) values (%(u)s, %(e)s, 'Test Person')", u=uid, e=f"{uid.hex[:10]}@example.com")
    await sql("insert into user_profiles (user_id) values (%(u)s) on conflict do nothing", u=uid)
    await sql("update user_profiles set country_code = %(c)s, region_id = (select id from country_regions where country_code = %(c)s and code = %(r)s), labels = %(l)s where user_id = %(u)s", u=uid, c=country, r=region, l=list(labels))
    await sql("insert into user_topics (user_id, code) select %(u)s, code from feed_topics where code = any(%(t)s)", u=uid, t=list(topics))
    await sql("insert into user_sectors select %(u)s, id from sectors where code = any(%(s)s)", u=uid, s=list(sectors))
    return uid


async def merchant(*sectors: str, country: str = "ZA", people: tuple = ()) -> uuid.UUID:
    org = (await sql("insert into organisations (name, kind, country_code, status, created_by) values (%(n)s, 'registered', %(c)s, 'active', %(u)s) returning id", n=f"Merchant {uuid.uuid4().hex[:6]}", c=country, u=people[0] if people else await person(country)))[0]["id"]
    await sql("insert into company_profiles (organisation_id, slug) values (%(o)s, 'm-' || %(o)s::text) on conflict do nothing", o=org)
    await sql("insert into company_sectors select %(o)s, id from sectors where code = any(%(s)s)", o=org, s=list(sectors))
    for p in people:
        await sql("insert into organisation_members (organisation_id, user_id) values (%(o)s, %(p)s) on conflict do nothing", o=org, p=p)
    return org


async def notice(title: str, text: str = "See the notice.", *, category: str = "procurement", kind: str = "tender", country: str = "ZA", region: str | None = None, hours: float = 1, closes: float | None = 40, sectors: tuple = (), org=None, place: str | None = None) -> uuid.UUID:
    now = datetime.now(UTC)
    oid = (await sql("""insert into opportunities (ref, category, type, title, description, buyer_name, country_code, region_id, location, closes_at, status, first_published_at, submitted_by_org, source_id, source_url, verified_at)
        values (%(f)s, %(g)s, %(k)s, %(t)s, %(d)s, 'Example Buyer', %(c)s, (select id from country_regions where country_code = %(c)s and code = %(r)s), %(p)s, %(e)s, 'unverified_lead', %(a)s, %(o)s, (select id from data_sources limit 1), 'https://example.org', now()) returning id""",
                     f=f"T-{uuid.uuid4().hex[:10]}", g=category, k=kind, t=title, d=text, c=country, r=region, p=place, e=now + timedelta(days=closes) if closes else None, a=now - timedelta(hours=hours), o=org))[0]["id"]
    await sql("insert into opportunity_sectors select %(i)s, id from sectors where code = any(%(s)s)", i=oid, s=list(sectors))
    return oid


async def signal(uid, item, what: str, kind: str = "opportunity") -> None:
    await sql("insert into feed_signals (user_id, kind, item_id, what) values (%(u)s, %(k)s, %(i)s, %(w)s)", u=uid, k=kind, i=item, w=what)
