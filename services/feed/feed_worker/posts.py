"""Reads every new or changed post once, and forgets the posts that are no longer public."""
from __future__ import annotations

import asyncio
from collections import Counter
from typing import Any
from uuid import UUID

from psycopg.types.json import Jsonb

from . import reader
from .db import Db, transaction

BATCH, AT_ONCE = 200, 10_000  # the newest first, so a long import never keeps today's posts waiting


async def known(db: Db) -> reader.Known:
    regions = await db.all("select id, country_code, code, name from country_regions")
    names: dict[str, tuple[tuple[str, Any], ...]] = {}
    for r in regions:
        names[r["country_code"]] = (*names.get(r["country_code"], ()), (reader.plain(r["name"]), r["id"]))
    return reader.Known(
        topics={r["code"]: (tuple(r["kinds"]), tuple(reader.plain(w) for w in r["words"])) for r in await db.all("select code, kinds, words from feed_topics where active order by sort, code")},
        parents={r["code"]: r["parent"] for r in await db.all("select s.code, p.code as parent from sectors s left join sectors p on p.id = s.parent_id")},
        regions={(r["country_code"], r["code"]): r["id"] for r in regions}, names=names, words={}, posts=0)


def understand(k: reader.Known, posts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for p in posts:
        r = reader.read(k, group=p["grp"], title=p["title"], text=p["body"] or "", industries=p["industries"], country=p["country_code"], place=p["place"] or "", groups_for=p["people"] or (), lesson=p["lesson"])
        out.append({**{c: p[c] for c in ("kind", "id", "grp", "organisation_id", "country_code", "at", "until", "changed_at")}, "reaches": p["reaches"] or [], "region_id": p["region_id"] or r.region, "tags": r.tags, "sensitive": r.sensitive})
    return out


async def _to_read(db: Db) -> list[dict[str, Any]]:
    """New or changed posts, or all of them when our topics changed. After a week again, because a merchant may have chosen other industries since."""
    return await db.all("""select p.grp, p.id, i.item_id is null as new from feed_posts p left join feed_index i on i.kind = p.kind and i.item_id = p.id
        where i.item_id is null or i.changed_at < p.changed_at or i.read_at < (select max(updated_at) from feed_topics) or (i.read_at < now() - interval '7 days' and i.at > now() - interval '30 days')
        order by p.at desc limit %(n)s""", n=AT_ONCE)


async def _batch(db: Db, k: reader.Known, group: str, new: dict[UUID, bool]) -> int:
    posts = [{**p, "new": new[p["id"]]} for p in await db.all("select * from feed_posts where grp = %(g)s and id = any(%(i)s)", g=group, i=list(new))]
    fresh = Counter(w for p in posts if p["new"] for w in reader.words(p["title"], p["body"] or ""))
    if n := sum(p["new"] for p in posts):
        fresh[""] = n
        # In one fixed order, so that two copies of the worker never wait for each other.
        await db.run("insert into feed_words (word, posts) select key, value::int from jsonb_each_text(%(w)s) order by key on conflict (word) do update set posts = feed_words.posts + excluded.posts", w=Jsonb(fresh))
    wanted = {"", *(w for p in posts for w in reader.words(p["title"], p["body"] or ""))}
    counts = {r["word"]: r["posts"] for r in await db.all("select word, posts from feed_words where word = any(%(w)s)", w=list(wanted))}
    rows = await asyncio.to_thread(understand, k._replace(words=counts, posts=counts.get("", 0)), posts)  # beside the lists, which people wait for
    await db.many("""insert into feed_index (kind, item_id, grp, organisation_id, country_code, region_id, reaches, at, until, tags, sensitive, changed_at)
        values (%(kind)s, %(id)s, %(grp)s, %(organisation_id)s, %(country_code)s, %(region_id)s, %(reaches)s, %(at)s, %(until)s, %(tags)s, %(sensitive)s, %(changed_at)s)
        on conflict (kind, item_id) do update set grp = excluded.grp, organisation_id = excluded.organisation_id, country_code = excluded.country_code, region_id = excluded.region_id, reaches = excluded.reaches, at = excluded.at, until = excluded.until,
          tags = excluded.tags, sensitive = excluded.sensitive, changed_at = excluded.changed_at, read_at = now()""", rows)
    return len(posts)


GROUPS = ("tenders", "funding", "support", "jobs", "trade", "projects", "produce", "products", "transport", "mining", "events", "stories", "tutorials", "work", "campaigns", "headlines", "lessons")


async def read_new() -> int:
    n = 0
    async with transaction() as db:
        k, waiting = await known(db), await _to_read(db)
    groups: dict[str, list[dict[str, Any]]] = {}
    for r in waiting:
        groups.setdefault(r["grp"], []).append(r)
    for group, rows in groups.items():
        for i in range(0, len(rows), BATCH):
            async with transaction() as db:
                n += await _batch(db, k, group, {r["id"]: r["new"] for r in rows[i:i + BATCH]})
    return n


async def drop_closed() -> int:
    """Forgets what is no longer public. Nobody sees such a post in the meantime, because the backend checks each one again."""
    n = 0
    for group in GROUPS:
        async with transaction() as db:
            n += await db.run("delete from feed_index i where i.grp = %(g)s and not exists (select 1 from feed_posts p where p.grp = %(g)s and p.id = i.item_id)", g=group)
    return n
