"""Learns from what people do: which topics, industries, words, kinds of posts and merchants they come back to.

What someone did is worth more or less, and fades by half every 30 days. A post about health, belief or origin teaches nothing."""
from __future__ import annotations

from collections import defaultdict
from typing import Any
from uuid import UUID

from .db import Db, transaction
from .lists import FADE_DAYS
from .reader import SENSITIVE_INDUSTRIES

BATCH = 500
WORTH = {"opened": 1.0, "saved": 3.0, "unsaved": -3.0, "shared": 2.0, "followed": 4.0, "unfollowed": -4.0, "hidden": -4.0, "unhidden": 4.0}
UNDOES = {"unsaved": "saved", "unhidden": "hidden"}
SHARE = {"t": 1.0, "s": 1.0, "w": .5, "k": .3, "o": .5}  # one action says something about the subject, and less about a single word, a kind of post or a merchant
MOST = 20.0


async def _tags(db: Db, kind: str, item: UUID) -> dict[str, float]:
    if kind == "merchant":
        industries = [r["code"] for r in await db.all("select s.code from company_sectors c join sectors s on s.id = c.sector_id where c.organisation_id = %(o)s", o=item)]
        return {} if SENSITIVE_INDUSTRIES & set(industries) else {f"o:{item}": 1.0, **{f"s:{s}": .5 for s in industries}}
    # Every tender has the topic Tenders. That says no more than the kind of post, which counts for less.
    p = await db.one("select grp, organisation_id, sensitive, array(select t from unnest(tags) t where t <> all(select 't:' || code from feed_topics where i.grp = any(kinds))) as tags from feed_index i where kind = %(k)s and item_id = %(i)s", k=kind, i=item)
    if not p or p["sensitive"]:
        return {}
    return {t: SHARE[t[0]] for t in [*p["tags"], f"k:{p['grp']}", *([f"o:{p['organisation_id']}"] if p["organisation_id"] else [])]}


async def _did(db: Db, uid: UUID, s: dict[str, Any]) -> bool:
    """Whether this is new. Opening the same post ten times says the same as opening it once."""
    before = set(await db.val("select did from feed_shown where user_id = %(u)s and kind = %(k)s and item_id = %(i)s", u=uid, k=s["kind"], i=s["item_id"]) or ())
    after = before - {UNDOES[s["what"]]} if s["what"] in UNDOES else before | {s["what"]}
    if after == before:
        return False
    await db.run("insert into feed_shown (user_id, kind, item_id, did) values (%(u)s, %(k)s, %(i)s, %(d)s) on conflict (user_id, kind, item_id) do update set did = excluded.did, last_at = now()", u=uid, k=s["kind"], i=s["item_id"], d=sorted(after))
    return True


async def learn() -> int:
    async with transaction() as db:
        rows = await db.all("delete from feed_signals where id in (select id from feed_signals order by id limit %(n)s for update skip locked) returning *", n=BATCH)
        people: dict[UUID, list[dict[str, Any]]] = defaultdict(list)
        for r in sorted(rows, key=lambda r: r["id"]):
            people[r["user_id"]].append(r)
        on = {r["user_id"] for r in await db.all("select user_id from user_profiles where user_id = any(%(u)s) and personalise", u=list(people))}
        for uid in sorted(people):  # in one fixed order, so that two workers never wait for each other
            if uid not in on:
                continue
            change: dict[str, float] = defaultdict(float)
            for s in people[uid]:
                if s["kind"] != "merchant" and not await _did(db, uid, s):
                    continue
                for tag, share in (await _tags(db, s["kind"], s["item_id"])).items():
                    change[tag] += WORTH[s["what"]] * share
            await db.many("""insert into feed_tastes (user_id, tag, score) values (%(u)s, %(t)s, %(n)s) on conflict (user_id, tag) do update
                set score = greatest(-%(m)s::float8, least(%(m)s::float8, feed_tastes.score * power(0.5, extract(epoch from now() - feed_tastes.at) / 86400 / %(d)s)::float8 + excluded.score)), at = now()""",
                          [{"u": uid, "t": t, "n": max(-MOST, min(MOST, n)), "m": MOST, "d": FADE_DAYS} for t, n in sorted(change.items()) if n])
            await db.run("update feed_ready set stale = true where user_id = %(u)s and not stale", u=uid)
        return len(rows)


CROWDS = """insert into feed_crowds (kind, item_id, crowd, people)
select s.kind, s.item_id, c.crowd, count(distinct s.user_id) from feed_shown s
  join feed_index i on i.kind = s.kind and i.item_id = s.item_id and not i.sensitive
  join user_profiles p on p.user_id = s.user_id and p.personalise and p.country_code is not null
  cross join lateral (
    select p.country_code || '|s:' || x.code as crowd from user_sectors u join sectors x on x.id = u.sector_id where u.user_id = s.user_id and x.code <> all(%(never)s)
    union select p.country_code || ':' || p.region_id || '|s:' || x.code from user_sectors u join sectors x on x.id = u.sector_id where u.user_id = s.user_id and p.region_id is not null and x.code <> all(%(never)s)
    union select p.country_code || '|t:' || t.code from user_topics t where t.user_id = s.user_id) c
where s.did <> '{}' and s.did && '{saved,shared}'
  and not exists (select 1 from organisation_members m where m.user_id = s.user_id and m.organisation_id = i.organisation_id and m.status = 'active')
group by 1, 2, 3 having count(distinct s.user_id) >= 5"""


async def count_crowds() -> int:
    """How many people of one place and one interest kept or shared a post. Fewer than five is never written down, and a merchant's own people do not count for its posts."""
    async with transaction() as db:
        await db.run("delete from feed_crowds")
        return await db.run(CROWDS, never=sorted(SENSITIVE_INDUSTRIES))


async def forget() -> int:
    """Removes what is too old or too weak to matter."""
    async with transaction() as db:
        n = await db.run("delete from feed_shown where last_at < now() - interval '30 days'")
        n += await db.run("delete from feed_tastes where abs(score) * power(0.5, extract(epoch from now() - at) / 86400 / %(d)s) < 0.2", d=FADE_DAYS)
        n += await db.run("delete from feed_tastes t using (select user_id, tag, row_number() over (partition by user_id order by abs(score) * power(0.5, extract(epoch from now() - at) / 86400 / %(d)s) desc, tag) as place from feed_tastes) r where r.user_id = t.user_id and r.tag = t.tag and r.place > 300", d=FADE_DAYS)
        n += await db.run("delete from feed_ready where made_at < now() - interval '7 days'")
        n += await db.run("delete from feed_tries where asked_at < now() - interval '1 day'")
        n += await db.run("delete from feed_notices where day < current_date - 7")
        return n
