"""Tells a business about new matches: one message a day at most, or one a week, or none. The match worker finds them, see services/match."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from .batch import Faults, each
from .db import Db, transaction
from .notify import notify_org

MORNING = 5  # UTC, which is 07:00 in South Africa and 06:00 in Nigeria
AT_ONCE = 5000
MONDAY = 0
# Local first: a seller from abroad waits in the background while somebody in Africa fits the same need well. One that the buyer saved stays where it is.
NOT_YET = """(m.near = 'abroad' and m.buyer_state in ('new','seen') and exists (select 1 from business_matches c where c.need_id = m.need_id and c.state = 'open' and c.closeness = 'close' and c.near <> 'abroad' and c.buyer_state <> 'dismissed'))"""
# What waits for each business. The other side and the need must still be there.
WAITING = f"""with fresh as (
    select m.buyer_org as org, 'buyer' as side, m.id, m.points, m.need_id, m.seller_org as other from business_matches m where m.state = 'open' and m.buyer_told_at is null and m.buyer_state = 'new' and not {NOT_YET}
    union all select m.seller_org, 'seller', m.id, m.points, m.need_id, m.buyer_org from business_matches m join organisations s on s.id = m.seller_org and not s.international where m.state = 'open' and m.seller_told_at is null and m.seller_state = 'new')
  select f.org as id, count(*) filter (where f.side = 'buyer') as sellers, count(*) filter (where f.side = 'seller') as buyers, (array_agg(n.title order by f.points desc, f.id))[1] as title, coalesce(s.how_often, 'daily') as how_often
  from fresh f join organisations o on o.id = f.org and o.status = 'active' join organisations x on x.id = f.other and x.status = 'active' join business_needs n on n.id = f.need_id and n.state = 'open' and n.expires_on >= current_date
  left join match_settings s on s.organisation_id = f.org where coalesce(s.how_often, 'daily') = any(%(h)s) and (s.told_on is null or s.told_on < %(d)s) group by f.org, s.how_often order by f.org limit %(n)s"""  # noqa: S608 - only words from this file


def words(r: dict[str, Any]) -> tuple[str, str]:
    many = lambda n, one, more: f"{n} {one if n == 1 else more}"  # noqa: E731
    parts = [*([many(r["sellers"], "business offers", "businesses offer") + " what you need"] if r["sellers"] else []), *([many(r["buyers"], "business needs", "businesses need") + " what you offer"] if r["buyers"] else [])]
    return " and ".join(parts), f"The best match: {r['title']}. See why it fits and what to ask. Nothing about you is shared until you decide."


async def tell(now: datetime | None = None) -> int:
    now = now or datetime.now(UTC)
    if now.hour < MORNING:
        return 0
    async with transaction() as db:
        if not await db.val("select enabled from feature_flags where key = 'business_matching'"):
            return 0
        rows = await db.all(WAITING, h=["daily", "weekly"] if now.weekday() == MONDAY else ["daily"], n=AT_ONCE, d=now.date())  # what is found later today waits for tomorrow

    async def one(db: Db, r: dict[str, Any]) -> None:
        day = now.date().isoformat()
        title, text = words(r)
        await notify_org(db, r["id"], "network.request", "business_matches", title, text, f"/orgs/{r['id']}/partners", f"business_matches:{r['id']}:{day}")
        await db.run("insert into match_settings (organisation_id, told_on) values (%(o)s, %(d)s) on conflict (organisation_id) do update set told_on = excluded.told_on", o=r["id"], d=now.date())
        for side in ("buyer", "seller"):
            await db.run(f"update business_matches m set {side}_told_at = now() where m.{side}_org = %(o)s and m.{side}_told_at is null and m.state = 'open' {f'and not {NOT_YET}' if side == 'buyer' else ''}", o=r["id"])  # noqa: S608
    faults = Faults()
    n = await each(faults, "business", rows, one)
    n += await still_true(faults, now)
    faults.report()
    return n


async def still_true(faults: Faults, now: datetime) -> int:
    """A week before a need ends, its owner is asked once whether it is still true."""
    async with transaction() as db:
        rows = await db.all("select n.id, n.organisation_id, n.title from business_needs n join organisations o on o.id = n.organisation_id and o.status = 'active' where n.state = 'open' and n.reminded_at is null and n.expires_on between %(d)s and %(d)s + 7 order by n.expires_on limit %(n)s", d=now.date(), n=AT_ONCE)

    async def one(db: Db, r: dict[str, Any]) -> None:
        await notify_org(db, r["organisation_id"], "network.request", "business_matches", "Do you still need this?", f"“{r['title']}” ends within a week. Keep it, or close it when you found what you need.", f"/orgs/{r['organisation_id']}/needs", f"need_ends:{r['id']}:{now.date()}")
        await db.run("update business_needs set reminded_at = now() where id = %(i)s", i=r["id"])
    return await each(faults, "need", rows, one)
