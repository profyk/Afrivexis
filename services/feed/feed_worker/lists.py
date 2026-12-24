"""Makes the ready list of one person: collects a few hundred posts that may fit, lets rank.py put them in order, and writes the result down."""
from __future__ import annotations

import logging
import math
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from psycopg.types.json import Jsonb

from . import rank
from .db import Db, transaction
from .posts import GROUPS
from .reader import SENSITIVE_INDUSTRIES

log = logging.getLogger("afrivexis.feed.lists")
FADE_DAYS = 30
# Reads a small slice of each kind with an index, whatever the number of posts, and never the whole table.
MAY_FIT = """
with g as (select unnest(%(groups)s::text[]) as grp),
found as (
  select x.kind, x.item_id from g cross join lateral (select kind, item_id from feed_index i where i.country_code = %(c)s and i.grp = g.grp order by i.at desc limit 25) x
  union select x.kind, x.item_id from g cross join lateral (select kind, item_id from (select kind, item_id, tags, at from feed_index i where i.country_code = %(c)s and i.grp = g.grp order by i.at desc limit 400) r where r.tags && %(tags)s order by at desc limit 30) x
  union select x.kind, x.item_id from g cross join lateral (select kind, item_id from feed_index i where i.grp = g.grp order by i.at desc limit 15) x
  union select x.kind, x.item_id from g cross join lateral (select kind, item_id from (select kind, item_id, tags, at from feed_index i where i.grp = g.grp order by i.at desc limit 200) r where r.tags && %(tags)s order by at desc limit 15) x
  union (select kind, item_id from feed_index where region_id = %(r)s order by at desc limit 40)
  union (select kind, item_id from feed_index where organisation_id = any(%(orgs)s) order by at desc limit 60)
  union select kind, item_id from (select kind, item_id, tags, until from feed_index where country_code = %(c)s and until between now() + interval '1 day' and now() + interval '14 days' order by until limit 300) r where r.tags && %(tags)s
  union (select kind, item_id from feed_crowds where crowd = any(%(crowds)s) order by people desc limit 60)
  union (select kind, item_id from feed_index where grp = 'lessons' order by md5(item_id::text || %(day)s) limit 40)
)
select i.kind, i.item_id, i.grp, i.at, i.until, i.organisation_id, i.country_code, i.region_id, i.reaches, i.tags, coalesce(s.times, 0) as times, coalesce(s.did, '{}') as did,
  (select jsonb_object_agg(c.crowd, c.people) from feed_crowds c where c.kind = i.kind and c.item_id = i.item_id and c.crowd = any(%(crowds)s)) as crowds
from found f join feed_index i using (kind, item_id) left join feed_shown s on s.user_id = %(u)s and s.kind = i.kind and s.item_id = i.item_id
where (i.until is null or i.until > now())
  and not exists (select 1 from feed_removed x where x.kind = i.kind and x.item_id = i.item_id)
  and not exists (select 1 from feed_marks m where m.user_id = %(u)s and m.mark = 'hidden' and ((m.kind = i.kind and m.item_id = i.item_id) or (m.kind = 'merchant' and m.item_id = i.organisation_id)))
  and not (i.kind = 'lesson' and exists (select 1 from learning_progress l where l.user_id = %(u)s and l.article_id = i.item_id))"""


async def _industries(db: Db, codes: list[str]) -> dict[str, str]:
    """A chosen industry also counts for its parts and for what it is part of."""
    rows = await db.all("select distinct x.code, s.code as chosen from sectors s join sectors x on x.id in (s.id, s.parent_id) or x.parent_id = s.id where s.code = any(%(c)s) order by x.code, s.code", c=codes)
    out = {r["code"]: r["chosen"] for r in rows}
    return out | {c: c for c in codes if c in out}


async def person(db: Db, uid: UUID) -> rank.Who | None:
    p = await db.one("select p.country_code, p.region_id, p.labels from user_profiles p join users u on u.id = p.user_id and u.status = 'active' where p.user_id = %(u)s and p.personalise", u=uid)
    if not p:
        return None
    tastes = await db.all("select tag, score * power(0.5, extract(epoch from now() - at) / 86400 / %(d)s)::float8 as score from feed_tastes where user_id = %(u)s", u=uid, d=FADE_DAYS)
    return rank.Who(
        p["country_code"], p["region_id"], frozenset(r["code"] for r in await db.all("select t.code from user_topics t join feed_topics f on f.code = t.code and f.active where t.user_id = %(u)s", u=uid)),
        await _industries(db, [r["code"] for r in await db.all("select s.code from user_sectors u join sectors s on s.id = u.sector_id where u.user_id = %(u)s", u=uid)]), tuple(p["labels"]),
        frozenset(r["organisation_id"] for r in await db.all("select organisation_id from follows where user_id = %(u)s order by created_at desc limit 1000", u=uid)), {r["tag"]: r["score"] for r in tastes})


async def rules(db: Db, country: str | None, region: UUID | None) -> dict[str, float]:
    rows = await db.all("select weights from feed_rules where country_code is null or (country_code = %(c)s and (region_id is null or region_id = %(r)s)) order by country_code nulls first, region_id nulls first", c=country, r=region)
    return rank.weights(*(r["weights"] for r in rows))


def _tags(who: rank.Who) -> list[str]:
    liked = sorted((t for t, n in who.tastes.items() if n > .5 and t[0] in "tsw"), key=lambda t: -who.tastes[t])[:25]
    lean = [t for x in who.labels for t in rank.LABELS.get(x, ())]
    return [*(f"t:{t}" for t in sorted({*who.topics, *lean})), *(f"s:{s}" for s in who.industries), *liked]


async def choose(db: Db, who: rank.Who, w: dict[str, float], uid: UUID | None, now: datetime, most: int = rank.LIST) -> list[rank.Pick]:
    mine = [c for c in rank.crowds(who) if c.split("|s:")[-1] not in SENSITIVE_INDUSTRIES]
    rows = await db.all(MAY_FIT, groups=list(GROUPS[:-1]), c=who.country, r=who.region, tags=_tags(who), orgs=list(who.follows), crowds=mine, day=now.date().isoformat(), u=uid)
    posts = [rank.Post(r["kind"], r["item_id"], r["grp"], r["at"], r["until"], r["organisation_id"], r["country_code"], r["region_id"], tuple(r["reaches"]), tuple(r["tags"]), r["times"], tuple(x for x in r["did"] if x != "hidden"), r["crowds"] or {}) for r in rows]
    return rank.order(posts, who, w, now, f"{uid}{now.date()}", most)


async def make(db: Db, uid: UUID) -> bool:
    who = await person(db, uid)
    if not who:
        await db.run("delete from feed_ready where user_id = %(u)s", u=uid)
        return False
    now = datetime.now(UTC)
    picks = await choose(db, who, await rules(db, who.country, who.region), uid, now)
    await db.run("insert into feed_ready (user_id, made_at, stale, picks) values (%(u)s, clock_timestamp(), false, %(p)s) on conflict (user_id) do update set made_at = excluded.made_at, stale = false, picks = excluded.picks", u=uid, p=Jsonb([[p.post.grp, str(p.post.id), rank.why(p)] for p in picks]))
    return True


async def next_list() -> bool:
    """Takes the person who waits longest. Several workers can do this side by side. Answers whether there was anyone."""
    uid = None
    try:
        async with transaction() as db:
            uid = await db.val("delete from feed_queue where user_id = (select user_id from feed_queue order by asked_at limit 1 for update skip locked) returning user_id")
            if not uid:
                return False
            await make(db, uid)
    except Exception:
        if not uid:
            raise
        log.exception("a list failed")  # leave the queue, or it would be tried for ever and nobody else would have a turn
        async with transaction() as db:
            await db.run("delete from feed_queue where user_id = %(u)s", u=uid)
    return True


async def next_try() -> bool:
    """A made-up person from the admin panel, with every point counted out."""
    async with transaction() as db:
        t = await db.one("select id, person, weights from feed_tries where result is null order by asked_at limit 1 for update skip locked")
        if not t:
            return False
        try:
            async with db.conn.transaction():
                p: dict[str, Any] = t["person"]
                region = UUID(p["region_id"]) if p.get("region_id") else None
                who = rank.Who(p.get("country_code"), region, frozenset(p.get("topics") or ()), await _industries(db, p.get("industries") or []), tuple(p.get("labels") or ()))
                w = rank.weights(await rules(db, who.country, region), t["weights"])
                picks = await choose(db, who, w, None, datetime.now(UTC), 40)
                result: dict[str, Any] = {"weights": w, "picks": [{"grp": x.post.grp, "id": str(x.post.id), "points": round(x.points, 1), "parts": [[r, n, round(v, 1)] for r, n, v in x.parts], "why": rank.why(x)} for x in picks]}
        except Exception as e:  # noqa: BLE001 - our team sees that it failed, and the next one still gets its turn
            log.exception("a preview failed")
            result = {"error": type(e).__name__}
        await db.run("update feed_tries set result = %(r)s where id = %(i)s", r=Jsonb(result), i=t["id"])
    return True


def faded(score: float, days: float) -> float:
    return score * math.pow(.5, days / FADE_DAYS)
