"""The feed of one person. The thinking is done by a program of its own, services/feed, and this file is all the backend knows about it.

We write down what someone did (`did`), ask for a new list (`_ask`) and show the list that is ready (`page`). Every post in it is checked again, so nothing that is sold, hidden or taken down is shown.
When there is no list, because the worker is down or just started, people see the newest posts of their country and industries. Nobody ever waits longer than `PATIENCE`."""
from __future__ import annotations

import asyncio
import base64
import binascii
import json
import time
from datetime import UTC, date, datetime, timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

from . import feed
from .batch import Faults, each
from .db import Db, transaction
from .errors import invalid
from .notify import notify

if TYPE_CHECKING:
    from .context import Ctx

FRESH, TOO_OLD = timedelta(minutes=10), timedelta(hours=6)
PATIENCE, LOOK = 1.2, .1  # seconds
WAITING = 200  # so that nobody can fill the table by pressing one button all day
KINDS = {"tenders": "tenders", "funding": "funding", "support": "training and support", "jobs": "paid work", "trade": "buyers", "projects": "community projects", "produce": "harvests", "products": "products", "transport": "transport", "mining": "mining, oil and gas", "events": "events",
         "stories": "merchant news", "tutorials": "tutorials", "work": "finished work", "campaigns": "free teaching", "headlines": "outside news", "lessons": "lessons"}


async def on(db: Db, uid: UUID) -> bool:
    """Only when it is switched on for everyone, and this person did not switch it off."""
    async with db.system():
        return bool(await db.val("select p.personalise and (select bool_and(enabled) from app.feature_flags where key in ('feed', 'feed_personal')) from app.user_profiles p where p.user_id = %(u)s", u=uid))


async def did(db: Db, uid: UUID, kind: str, item: UUID, what: str) -> None:
    """One line for the worker, which reads it within seconds and removes it. Nothing is written for someone who switched this off."""
    if await on(db, uid):
        async with db.system():
            await db.run("insert into app.feed_signals (user_id, kind, item_id, what) select %(u)s, %(k)s, %(i)s, %(w)s where (select count(*) from app.feed_signals where user_id = %(u)s) < %(m)s", u=uid, k=kind, i=item, w=what, m=WAITING)


async def changed(db: Db, uid: UUID) -> None:
    """Someone chose other topics, industries or another place, so the list they have no longer fits."""
    async with db.system():
        await db.run("update app.feed_ready set stale = true where user_id = %(u)s", u=uid)
        await _ask(db, uid)


async def _ask(db: Db, uid: UUID) -> None:
    await db.run("insert into app.feed_queue (user_id) select user_id from app.user_profiles where user_id = %(u)s and personalise on conflict (user_id) do nothing", u=uid)


async def forget(db: Db, uid: UUID, everything: bool = False) -> None:
    """Erases what was learned. `everything` also removes the list, for someone who switches this off."""
    async with db.system():
        for t in ("feed_signals", "feed_tastes", "feed_shown", *(("feed_queue", "feed_ready", "feed_notices") if everything else ())):
            await db.run(f"delete from app.{t} where user_id = %(u)s", u=uid)  # noqa: S608 - names come from code


# ---------- The list ----------
async def _list(db: Db, uid: UUID) -> dict[str, Any] | None:
    return await db.one("select made_at, stale, picks from app.feed_ready where user_id = %(u)s", u=uid)


async def _fresh_list(ctx: Ctx) -> dict[str, Any] | None:
    """The list to start with. Waits a moment for a better one, but only when the worker is there to make it."""
    async with ctx.db.system() as db:
        have = await _list(db, ctx.uid)
        now = await db.val("select clock_timestamp()")
        if have and not have["stale"] and have["made_at"] > now - FRESH:
            return have
        await _ask(db, ctx.uid)
        alive = await db.val("select last_run_at > now() - interval '40 seconds' from app.job_runs where name = 'feed_worker'")
    if alive:
        uid, until = ctx.uid, time.monotonic() + PATIENCE
        async with ctx.db.away():
            while time.monotonic() < until:
                await asyncio.sleep(LOOK)
                async with transaction() as db:
                    new = await _list(db, uid)
                if new and not new["stale"] and new["made_at"] > now:
                    return new
    return have if have and have["made_at"] > now - TOO_OLD else None


def _read_place(text: str | None) -> tuple[datetime, int] | None:
    """Where someone is in their list. Another kind of cursor belongs to the newest posts, which come after the list."""
    try:
        d = json.loads(base64.urlsafe_b64decode((text or "") + "=" * (-len(text or "") % 4)))
        if "list" not in d:
            return None
        made, n = datetime.fromisoformat(d["list"]), int(d["n"])
        if made.tzinfo is None or n < 0:
            raise ValueError("not a place")
        return made, n
    except (ValueError, KeyError, TypeError, AttributeError, binascii.Error, RecursionError) as e:
        raise invalid("cursor", "Start again from the top of the feed.") from e


def _write_place(made: datetime, n: int) -> str:
    return base64.urlsafe_b64encode(json.dumps({"list": made.isoformat(), "n": n}, separators=(",", ":")).encode()).decode().rstrip("=")


async def page(ctx: Ctx, names: list[str], who: feed.Person, *, size: int, cursor: str | None, country: str | None, show_pictures: bool) -> dict[str, Any]:
    """The list first, best post first. After it, everything else, newest first, so that the feed never just stops."""
    more = {"size": size, "cursor": cursor, "who": who, "country": country, "show_pictures": show_pictures}
    if not await on(ctx.db, ctx.uid):
        return {**await feed.page(ctx.db, names, view="all", **more), "order": "newest"}  # type: ignore[arg-type]
    place = _read_place(cursor) if cursor else None
    if cursor:
        async with ctx.db.system() as db:
            have = await _list(db, ctx.uid)
    else:
        have = await _fresh_list(ctx)
    if not have or (cursor and not place):
        out = await feed.page(ctx.db, names, view="all" if have else "for_you", skip=[UUID(i) for _, i, _ in have["picks"]] if have else None, **more)  # type: ignore[arg-type]
        return {**out, "order": "personal" if have else "newest"}
    picks = [(g, UUID(i), why) for g, i, why in have["picks"]]
    other = bool(place and place[0] != have["made_at"])
    at = place[1] if place and not other else 0
    async with ctx.db.system() as db:
        if other:  # a new list was made while someone was reading the old one. Leave out what they just saw
            seen = {(r["kind"], r["item_id"]) for r in await db.all("select kind, item_id from app.feed_shown where user_id = %(u)s and last_at > now() - interval '3 hours'", u=who.id)}
            picks = [p for p in picks if (feed.kind_of(p[0]), p[1]) not in seen]
        chosen: list[dict[str, Any]] = []
        full: dict[tuple[str, UUID], dict[str, Any]] = {}
        while len(chosen) < size and at < len(picks):
            part = picks[at:at + size * 2]
            wanted = [(feed.kind_of(g), i) for g, i, _ in part if g in names]
            open_now = await feed.cards(db, wanted, show_pictures)
            kept = await _allowed(db, who.id, open_now)
            for g, i, why in part:
                at += 1
                key = (feed.kind_of(g), i)
                c = open_now.get(key)
                if g in names and c and key in kept and country in (None, c.get("country_code")):
                    chosen.append({"grp": g, "id": i, "org": c["merchant"]["id"] if c["merchant"] else None, "why": why})
                    full[key] = c
                    if len(chosen) == size:
                        break
        await _say_why(db, chosen, full)
        items = await feed.dress(db, chosen, full, who)
        await _was_shown(db, who.id, list(full))
    following: str | None
    if at < len(picks):
        following = _write_place(place[0], 0) if other and place else _write_place(have["made_at"], at)
    elif len(items) < size:
        rest = await feed.page(ctx.db, names, view="all", skip=[UUID(i) for _, i, _ in have["picks"]], **{**more, "size": size - len(items), "cursor": None})  # type: ignore[arg-type]
        items, following = items + rest["items"], rest["next"]
    else:
        following = feed.write_cursor(feed.Place(datetime.now(UTC).date(), {}))
    return {"items": items, "next": following, "order": "personal"}


async def _allowed(db: Db, uid: UUID, found: dict[tuple[str, UUID], dict[str, Any]]) -> set[tuple[str, UUID]]:
    """Someone may have hidden a post, or our team may have removed it, after the list was made."""
    ids = [i for _, i in found]
    orgs = {c["merchant"]["id"] for c in found.values() if c["merchant"]}
    no = {(r["kind"], r["item_id"]) for r in await db.all("select kind, item_id from app.feed_removed where item_id = any(%(i)s) union all select kind, item_id from app.feed_marks where user_id = %(u)s and mark = 'hidden' and item_id = any(%(a)s)", u=uid, i=ids, a=[*ids, *orgs])}
    return {k for k, c in found.items() if k not in no and not (c["merchant"] and ("merchant", c["merchant"]["id"]) in no)}


async def _was_shown(db: Db, uid: UUID, keys: list[tuple[str, UUID]]) -> None:
    """So that a post that was there three times makes room for another. Opening the page twice within an hour counts once."""
    await db.run("""insert into app.feed_shown as s (user_id, kind, item_id, times) select %(u)s, k, i, 1 from unnest(%(k)s::text[], %(i)s::uuid[]) x(k, i) order by k, i
        on conflict (user_id, kind, item_id) do update set times = least(s.times + 1, 99), last_at = now() where s.last_at < now() - interval '1 hour' or s.times = 0""", u=uid, k=[k for k, _ in keys], i=[i for _, i in keys])


# ---------- Why am I seeing this? ----------
async def names_of(db: Db, tags: list[str]) -> dict[str, str]:
    """What we call a tag when we talk to people. The ones that no longer exist are missing."""
    by: dict[str, list[str]] = {}
    for t in tags:
        by.setdefault(t[0], []).append(t[2:])
    out = {f"w:{w}": f"“{w}”" for w in by.get("w", ())} | {f"k:{k}": KINDS[k] for k in by.get("k", ()) if k in KINDS}
    for letter, sql in (("t", "select code as id, name from app.feed_topics where code = any(%(x)s)"), ("s", "select code as id, name from app.sectors where code = any(%(x)s)"),
                        ("o", "select id::text, name from app.organisations where id::text = any(%(x)s) and status = 'active'"), ("r", "select id::text, name from app.country_regions where id::text = any(%(x)s)")):
        if letter in by:
            out |= {f"{letter}:{r['id']}": r["name"] for r in await db.all(sql, x=by[letter])}
    return out


TAG = {"topic": "t:", "label": "t:", "industry": "s:", "region": "r:", "learned": "", "crowd": ""}
SAY = {"topic": "You chose {}", "industry": "You chose {}", "label": "Fits what you told us about yourself", "region": "In {}", "crowd": "People who chose {} saved or shared this", "learned": "You often look at {}", "country": "In your country", "reaches": "Also for your country", "closing": "Closes soon", "different": "Something different, so that you don’t miss other chances"}


async def _say_why(db: Db, chosen: list[dict[str, Any]], full: dict[tuple[str, UUID], dict[str, Any]]) -> None:
    names = await names_of(db, [TAG[r] + n for p in chosen for r, n in p["why"] if r in TAG and n])
    for p in chosen:
        merchant, out = full[feed.kind_of(p["grp"]), p["id"]]["merchant"], []
        for r, n in p["why"]:
            if r == "follow" and merchant:
                out.append(f"You follow {merchant['name']}")
            elif r in SAY and ("{}" not in SAY[r] or TAG[r] + n in names):
                out.append(SAY[r].format(names.get(TAG.get(r, "") + n, "")))
        p["why"] = list(dict.fromkeys(out))


# ---------- Once a day ----------
async def tell_matches(day: date | None = None) -> int:
    """Sends what the worker found. A post that is gone since then is not announced."""
    async with transaction() as db:
        if not await db.val("select bool_and(enabled) from feature_flags where key in ('feed', 'feed_personal')"):
            return 0
        rows = await db.all("select n.user_id, n.day, n.posts, n.kind, n.item_id from feed_notices n join user_profiles p on p.user_id = n.user_id and p.personalise join users u on u.id = n.user_id and u.status = 'active' where n.told_at is null and n.day = %(d)s order by n.user_id limit 5000", d=day or datetime.now(UTC).date())
        found = await feed.cards(db, list({(r["kind"], r["item_id"]) for r in rows}), False) if rows else {}

    async def tell(db: Db, r: dict[str, Any]) -> None:
        if c := found.get((r["kind"], r["item_id"])):
            await notify(db, r["user_id"], "for_you", "A new post fits you well" if r["posts"] == 1 else f"{r['posts']} new posts fit you well", c["title"], "/feed?view=for_you", f"for_you:{r['day']}")
        await db.run("update feed_notices set told_at = now() where user_id = %(u)s and day = %(d)s", u=r["user_id"], d=r["day"])
    faults = Faults()
    n = await each(faults, "match", rows, tell)
    faults.report()
    return n
