"""The news feed, what people save and hide in it, and the headlines our team adds."""
import asyncio
from datetime import date, timedelta
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Path, Query
from psycopg.types.json import Jsonb
from pydantic import Field, StringConstraints

from .. import feed, feed_personal
from ..context import Ctx, Public, User
from ..db import Db, transaction
from ..errors import ApiError, conflict, forbidden, invalid, not_found
from ..sources import must_be_open
from .common import In, Page, Reason, Short, Size
from .meta import sponsored

router = APIRouter(tags=["feed"])
desk = APIRouter(prefix="/desk/feed", tags=["feed desk"])
Show = Literal["tenders", "funding", "jobs", "trade", "offers", "news", "work", "events", "learn"]
Kind = Literal["opportunity", "story", "showcase", "produce", "product", "transport", "extractive", "event", "campaign", "lesson", "headline"]
Country = Annotated[str, Field(pattern="^[A-Z]{2}$")]


async def _open_groups(ctx: Ctx, show: str | None) -> list[str]:
    async with ctx.db.system() as db:
        on = {r["key"] for r in await db.all("select key from feature_flags where enabled or (staff_preview and %(s)s)", s=ctx.staff)}
    return [n for n, g in feed.GROUPS.items() if (g.flag is None or g.flag in on) and show in (None, g.show)] + ([feed.LESSONS] if show in (None, "learn") else [])


@router.get("/feed")
async def read(ctx: Public, view: Literal["all", "for_you", "following"] = "all", show: Show | None = None, country: Country | None = None, cursor: Annotated[str | None, Query(max_length=4000)] = None, size: Annotated[int, Query(ge=1, le=40)] = 20):
    """Everything is newest first and mixed. "For you" is in the order that fits the person, see feed_personal.py. `next` is the cursor of the following page. Someone signed in never sees what they hid."""
    await ctx.feature("feed")
    who = await feed.person(ctx.db, ctx.uid) if ctx.maybe_user or view != "all" else None
    names, show_pictures = await _open_groups(ctx, show), await ctx.on("media")
    if view == "for_you" and who and await ctx.on("feed_personal"):
        out = await feed_personal.page(ctx, names, who, size=size, cursor=cursor, country=country, show_pictures=show_pictures)
    else:
        out = {**await feed.page(ctx.db, names, size=size, cursor=cursor, who=who, view=view, country=country, show_pictures=show_pictures), "order": "newest"}
    out["sponsor"] = next(iter(await sponsored("feed", ctx)), None) if not cursor and view != "following" else None
    out["you"] = {"country_code": who.country, "sectors": bool(who.sectors), "follows": who.follows, **(await ctx.db.one("select personalise, exists (select 1 from user_topics where user_id = %(u)s) as topics from user_profiles where user_id = %(u)s", u=who.id) or {})} if who else None
    return out


# ---------- Saving and hiding ----------
class MarkIn(In):
    kind: Kind | Literal["merchant"]
    item_id: UUID
    mark: Literal["saved", "hidden"]


@router.put("/feed/marks")
async def mark(body: MarkIn, ctx: User):
    await ctx.feature("feed")
    if body.kind == "merchant" and body.mark == "saved":
        raise invalid("mark", "Follow a merchant instead.")
    if body.kind == "opportunity" and body.mark == "saved":
        raise invalid("kind", "Save an opportunity on its own page, so that we can remind you.")
    async with ctx.db.system() as db:
        if not (await db.val("select 1 from organisations where id = %(i)s and status = 'active'", i=body.item_id) if body.kind == "merchant" else await feed.cards(db, [(body.kind, body.item_id)], False)):
            raise not_found("This post")
    if await ctx.db.val("select count(*) from feed_marks where user_id = %(u)s and mark = %(m)s", u=ctx.uid, m=body.mark) >= 2000:
        raise conflict("full", "Your list is full. Remove something first.")
    await ctx.db.run("insert into feed_marks (user_id, kind, item_id, mark) values (%(u)s, %(k)s, %(i)s, %(m)s) on conflict do nothing", u=ctx.uid, k=body.kind, i=body.item_id, m=body.mark)
    await feed_personal.did(ctx.db, ctx.uid, body.kind, body.item_id, body.mark)
    return {"ok": True}


@router.delete("/feed/marks/{mark}/{kind}/{item}")
async def unmark(mark: Literal["saved", "hidden"], kind: Kind | Literal["merchant"], item: UUID, ctx: User):
    if await ctx.db.run("delete from feed_marks where user_id = %(u)s and mark = %(m)s and kind = %(k)s and item_id = %(i)s", u=ctx.uid, m=mark, k=kind, i=item):
        await feed_personal.did(ctx.db, ctx.uid, kind, item, "unsaved" if mark == "saved" else "unhidden")
    return {"ok": True}


@router.delete("/feed/hidden")
async def show_all_again(ctx: User):
    """Brings back single posts. Merchants stay hidden until the person chooses each one."""
    await ctx.db.run("delete from feed_marks where user_id = %(u)s and mark = 'hidden' and kind <> 'merchant'", u=ctx.uid)
    await feed_personal.changed(ctx.db, ctx.uid)
    return {"ok": True}


# ---------- What someone chose, and what the feed learned ----------
class SignalIn(In):
    kind: Kind
    item_id: UUID
    what: Literal["opened", "shared"]


@router.post("/feed/signals")
async def signal(body: SignalIn, ctx: User):
    """Someone opened or shared a post from their feed. Saving, following and hiding are noticed by themselves."""
    await feed_personal.did(ctx.db, ctx.uid, body.kind, body.item_id, body.what)
    return {"ok": True}


@router.get("/feed/settings")
async def settings(ctx: User):
    """Everything the feed knows about a person, in words they can check."""
    await ctx.feature("feed")
    mine = await ctx.db.one("select personalise, country_code, region_id from user_profiles where user_id = %(u)s", u=ctx.uid)
    assert mine
    async with ctx.db.system() as db:
        topics = await db.all("select t.code, t.name, t.area, t.hint, u.user_id is not null as chosen from feed_topics t left join user_topics u on u.code = t.code and u.user_id = %(u)s where t.active order by t.sort, t.name", u=ctx.uid)
        tastes = await db.all("select tag, score * power(0.5, extract(epoch from now() - at) / 2592000) as now_ from feed_tastes where user_id = %(u)s", u=ctx.uid)
        tastes = sorted((t for t in tastes if abs(t["now_"]) >= 0.9), key=lambda t: -abs(t["now_"]))[:40]
        names = await feed_personal.names_of(db, [t["tag"] for t in tastes])
    return {"available": await ctx.on("feed_personal"), **mine, "topics": topics, "sectors": [r["sector_id"] for r in await ctx.db.all("select sector_id from user_sectors where user_id = %(u)s", u=ctx.uid)],
            "learned": [{"tag": t["tag"], "name": names[t["tag"]], "likes": t["now_"] > 0, "strength": 3 if abs(t["now_"]) >= 8 else 2 if abs(t["now_"]) >= 3 else 1} for t in tastes if t["tag"] in names]}


class SettingsIn(In):
    topics: Annotated[list[Annotated[str, Field(max_length=30)]], Field(max_length=60)] | None = None
    sectors: Annotated[list[UUID], Field(max_length=100)] | None = None
    personalise: bool | None = None


@router.put("/feed/settings")
async def choose(body: SettingsIn, ctx: User):
    await ctx.feature("feed")
    if body.topics is not None:
        await ctx.db.run("delete from user_topics where user_id = %(u)s and code <> all(%(t)s)", u=ctx.uid, t=body.topics)
        await ctx.db.run("insert into user_topics (user_id, code) select %(u)s, code from feed_topics where active and code = any(%(t)s) on conflict do nothing", u=ctx.uid, t=body.topics)
    if body.sectors is not None:
        await ctx.db.run("delete from user_sectors where user_id = %(u)s and sector_id <> all(%(s)s)", u=ctx.uid, s=body.sectors)
        await ctx.db.run("insert into user_sectors select %(u)s, id from sectors where id = any(%(s)s) and status = 'active' on conflict do nothing", u=ctx.uid, s=body.sectors)
    if body.personalise is not None:
        await ctx.db.run("update user_profiles set personalise = %(p)s where user_id = %(u)s", u=ctx.uid, p=body.personalise)
        if not body.personalise:
            await feed_personal.forget(ctx.db, ctx.uid, everything=True)
    await feed_personal.changed(ctx.db, ctx.uid)
    return await settings(ctx)


@router.delete("/feed/learned")
async def unlearn(ctx: User, tag: Annotated[str | None, Query(max_length=80)] = None):
    """Forgets one thing, or everything."""
    if tag:
        async with ctx.db.system() as db:
            await db.run("delete from feed_tastes where user_id = %(u)s and tag = %(t)s", u=ctx.uid, t=tag)
    else:
        await feed_personal.forget(ctx.db, ctx.uid)
    await feed_personal.changed(ctx.db, ctx.uid)
    return await settings(ctx)


@router.get("/feed/saved")
async def saved(ctx: User):
    """`gone` counts what was saved and is no longer public, such as a harvest that is sold."""
    marks = await ctx.db.all("select kind, item_id from feed_marks where user_id = %(u)s and mark = 'saved' order by created_at desc limit 200", u=ctx.uid)
    keys = [(m["kind"], m["item_id"]) for m in marks]
    async with ctx.db.system() as db:
        found = await feed.cards(db, keys, await ctx.on("media"))
    return {"items": [{**found[k], "saved": True, "why": [], "more": 0} for k in keys if k in found], "gone": sum(k not in found for k in keys)}


@router.get("/feed/merchants")
async def merchants(ctx: User) -> dict[str, Any]:
    """Whom a person follows, whom they hid, and how many single posts they hid."""
    async with ctx.db.system() as db:
        rows = "select o.id, o.name, case when c.published then c.slug end as page, o.verification_level from organisations o join company_profiles c on c.organisation_id = o.id where o.status = 'active' and o.id in"
        return {"following": await db.all(f"{rows} (select organisation_id from follows where user_id = %(u)s) order by o.name", u=ctx.uid),  # noqa: S608
                "hidden": await db.all(f"{rows} (select item_id from feed_marks where user_id = %(u)s and mark = 'hidden' and kind = 'merchant') order by o.name", u=ctx.uid),  # noqa: S608
                "hidden_posts": await db.val("select count(*) from feed_marks where user_id = %(u)s and mark = 'hidden' and kind <> 'merchant'", u=ctx.uid)}


@router.get("/organisations/{org}/followers")
async def followers(org: UUID, ctx: User):
    """Only how many. A merchant never learns who follows it."""
    await ctx.require(org, "org.read")
    async with ctx.db.system() as db:
        return await db.one("select count(*) as total, count(*) filter (where created_at > now() - interval '7 days') as new_this_week from follows where organisation_id = %(o)s", o=org)


# ---------- Our team ----------
class HeadlineIn(In):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=8, max_length=200)]
    source_name: Short
    url: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^https://[^\s<>\"]+$", max_length=2000)]
    why: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=300)]
    country_code: Country | None = None
    sector_id: UUID | None = None
    happened_on: date


async def _check(ctx: Ctx, body: HeadlineIn, hid: UUID | None = None) -> None:
    if not date.today() - timedelta(days=60) <= body.happened_on <= date.today() + timedelta(days=1):
        raise invalid("happened_on", "News is from the last 60 days.")
    async with ctx.db.system() as db:
        if body.country_code and not await db.val("select 1 from country_config where code = %(c)s", c=body.country_code):
            raise invalid("country_code", "Choose a country.")
        if body.sector_id and not await db.val("select 1 from sectors where id = %(s)s", s=body.sector_id):
            raise invalid("sector_id", "Choose an industry.")
        if await db.val("select 1 from headlines where url = %(l)s and status <> 'ended' and id is distinct from %(i)s", l=body.url, i=hid):
            raise conflict("exists", "This news is already in the list.")


@desk.get("/headlines")
async def headlines(ctx: User, page: Page = 1, size: Size = 50):
    await ctx.require_staff("content.edit", "content.publish")
    async with ctx.db.system() as db:
        return await db.page("""select h.id, h.title, h.source_name, h.url, h.why, h.country_code, h.sector_id, h.happened_on, h.status, h.published_at, h.updated_at, h.created_by = %(u)s as mine, w.display_name as added_by, h.published_at < now() - interval '21 days' as over, count(*) over() as total_
            from headlines h join users w on w.id = h.created_by order by (h.status = 'draft') desc, h.updated_at desc, h.id""", page, size, u=ctx.uid)


@desk.post("/headlines", status_code=201)
async def add_headline(body: HeadlineIn, ctx: User):
    await ctx.require_staff("content.edit", "content.publish")
    await _check(ctx, body)
    async with ctx.db.system() as db:
        row = await db.insert("headlines", created_by=ctx.uid, **body.model_dump())
    await ctx.audit("headline.added", target=("headline", row["id"]))
    return row


@desk.put("/headlines/{hid}")
async def edit_headline(hid: UUID, body: HeadlineIn, ctx: User):
    """A change makes it a draft again, and whoever changed it counts as its author."""
    await ctx.require_staff("content.edit", "content.publish")
    await _check(ctx, body, hid)
    async with ctx.db.system() as db:
        if not await db.update("headlines", {"id": hid}, {**body.model_dump(), "status": "draft", "published_by": None, "published_at": None, "created_by": ctx.uid}, "id"):
            raise not_found("This headline")
    await ctx.audit("headline.edited", target=("headline", hid))
    return {"status": "draft"}


class PublishIn(In):
    live: bool
    read_it: bool = False   # opened the link, read the article, and the headline says the same
    note: Reason


@desk.post("/headlines/{hid}/status")
async def publish_headline(hid: UUID, body: PublishIn, ctx: User):
    await ctx.require_staff("content.publish")
    async with ctx.db.system() as db:
        h = await db.one("select status, created_by, url from headlines where id = %(i)s for update", i=hid)
        if not h:
            raise not_found("This headline")
        if h["status"] != ("draft" if body.live else "live"):
            raise conflict("not_now", "This step is not possible right now.")
        if body.live:
            if not body.read_it:
                raise conflict("checks_missing", "Confirm that you opened the link and read the news there.")
            if h["created_by"] == ctx.uid and await db.val("select enabled from feature_flags where key = 'second_person_review'"):
                raise forbidden("Someone else must check a headline you wrote.")
            await must_be_open(db, h["url"])
            await db.run("update headlines set status = 'live', published_by = %(u)s, published_at = now() where id = %(i)s", u=ctx.uid, i=hid)
        else:
            await db.run("update headlines set status = 'ended' where id = %(i)s", i=hid)
    await ctx.audit("headline.published" if body.live else "headline.ended", target=("headline", hid), reason=body.note)
    return {"ok": True}


class RemoveIn(In):
    kind: Kind
    item_id: UUID
    note: Reason


@desk.get("/removed")
async def removed(ctx: User):
    await ctx.require_staff("content.publish")
    async with ctx.db.system() as db:
        return await db.all("select r.kind, r.item_id, r.title, r.reason, r.removed_at, u.display_name as removed_by from feed_removed r join users u on u.id = r.removed_by order by r.removed_at desc limit 200")


@desk.post("/removed", status_code=201)
async def remove(body: RemoveIn, ctx: User):
    """Takes one post out of everybody's feed. Its own page stays, so use the desk for that kind of post when the page itself is wrong."""
    await ctx.require_staff("content.publish")
    async with ctx.db.system() as db:
        card = (await feed.cards(db, [(body.kind, body.item_id)], False)).get((body.kind, body.item_id))
        if not card:
            raise not_found("This post")
        await db.run("insert into feed_removed (kind, item_id, title, reason, removed_by) values (%(k)s, %(i)s, %(t)s, %(r)s, %(u)s) on conflict do nothing", k=body.kind, i=body.item_id, t=card["title"], r=body.note, u=ctx.uid)
    await ctx.audit("feed.removed", target=(body.kind, body.item_id), reason=body.note)
    return {"ok": True}


@desk.delete("/removed/{kind}/{item}")
async def put_back(kind: Kind, item: UUID, ctx: User, note: Annotated[Reason, Query()]):
    await ctx.require_staff("content.publish")
    async with ctx.db.system() as db:
        if not await db.run("delete from feed_removed where kind = %(k)s and item_id = %(i)s", k=kind, i=item):
            raise not_found("This post")
    await ctx.audit("feed.put_back", target=(kind, item), reason=note)
    return {"ok": True}


# ---------- How the feed chooses ----------
WEIGHTS = Literal["topic", "follow", "fresh", "industry", "learned", "country", "crowd", "region", "closing", "variety", "explore"]
Weights = dict[WEIGHTS, Annotated[float, Field(ge=0, le=100)]]


class RuleIn(In):
    country_code: Country | None = None
    region_id: UUID | None = None
    weights: Weights
    note: Reason


async def _everyone_again(db: Db) -> None:
    """The lists that are ready were made with the old rules."""
    await db.run("update feed_ready set stale = true where not stale")


async def _choices_first(db: Db) -> None:
    """We promise people that the topics they chose count more than what the feed learned. No rule may break that, in any place."""
    if await db.val("""select 1 from feed_rules r left join feed_rules c on c.country_code = r.country_code and c.region_id is null join feed_rules g on g.country_code is null
            where ((g.weights || coalesce(c.weights, '{}') || r.weights)->>'learned')::numeric >= ((g.weights || coalesce(c.weights, '{}') || r.weights)->>'topic')::numeric limit 1"""):
        raise invalid("learned", "Keep this lower than “Chosen topics”, also in countries with their own rules. We promise people that their topics count more.")


@desk.get("/rules")
async def rules(ctx: User):
    await ctx.require_staff("content.publish")
    async with ctx.db.system() as db:
        return {"rules": await db.all("select r.id, r.country_code, r.region_id, g.name as region, r.weights, r.updated_at, u.display_name as updated_by from feed_rules r left join country_regions g on g.id = r.region_id left join users u on u.id = r.updated_by order by r.country_code nulls first, g.name nulls first"),
                "worker": await db.one("select last_run_at, last_run_at > now() - interval '40 seconds' as alive from job_runs where name = 'feed_worker'"),
                "numbers": await db.one("""select (select count(*) from feed_index) as posts, (select count(*) from feed_ready) as lists, (select count(*) from feed_queue) as waiting, (select count(distinct user_id) from user_topics) as chose_topics,
                    (select count(*) from user_profiles p join users u on u.id = p.user_id and u.status = 'active' where not p.personalise) as switched_off, (select count(*) from users where status = 'active') as people"""),
                "topics": await db.all("select t.*, (select count(*) from user_topics u where u.code = t.code) as people, (select count(*) from feed_index i where i.tags @> array['t:' || t.code]) as posts from feed_topics t order by t.sort, t.name")}


@desk.put("/rules")
async def set_rules(body: RuleIn, ctx: User):
    """The rules for everyone need every number. A country or region only needs what is different there."""
    await ctx.require_staff("content.publish")
    general = body.country_code is None
    if general and set(body.weights) != set(WEIGHTS.__args__):  # type: ignore[attr-defined]
        raise invalid("weights", "Fill in every number.")
    if not general and not body.weights:
        raise invalid("weights", "Change at least one number.")
    async with ctx.db.system() as db:
        if body.country_code and not await db.val("select 1 from country_config where code = %(c)s", c=body.country_code):
            raise invalid("country_code", "Choose a country.")
        if body.region_id and not await db.val("select 1 from country_regions where id = %(r)s and country_code = %(c)s", r=body.region_id, c=body.country_code):
            raise invalid("region_id", "Choose a region of this country.")
        old = await db.val("select weights from feed_rules where country_code is not distinct from %(c)s and region_id is not distinct from %(r)s", c=body.country_code, r=body.region_id)
        await db.run("""insert into feed_rules (country_code, region_id, weights, updated_by) values (%(c)s, %(r)s, %(w)s, %(u)s)
            on conflict (country_code, region_id) do update set weights = excluded.weights, updated_by = excluded.updated_by, updated_at = now()""", c=body.country_code, r=body.region_id, w=body.weights, u=ctx.uid)
        await _choices_first(db)
        await _everyone_again(db)
    await ctx.audit("feed.rules_changed", target=("feed_rules", body.region_id or body.country_code or "everyone"), changes={"before": old, "after": body.weights}, reason=body.note)
    return {"ok": True}


@desk.delete("/rules/{rid}")
async def drop_rules(rid: UUID, ctx: User, note: Annotated[Reason, Query()]):
    await ctx.require_staff("content.publish")
    async with ctx.db.system() as db:
        if not await db.run("delete from feed_rules where id = %(i)s and country_code is not null", i=rid):
            raise not_found("These rules")
        await _choices_first(db)
        await _everyone_again(db)
    await ctx.audit("feed.rules_removed", target=("feed_rules", rid), reason=note)
    return {"ok": True}


class TopicIn(In):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=60)]
    hint: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] = ""
    area: Literal["find", "learn", "care"]
    words: Annotated[list[Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, min_length=3, max_length=40)]], Field(max_length=60)]
    active: bool = True
    sort: Annotated[int, Field(ge=0, le=999)] = 100
    note: Reason


@desk.put("/topics/{code}")
async def set_topic(code: Annotated[str, Path(pattern="^[a-z_]{3,30}$")], body: TopicIn, ctx: User):
    """Adds a topic or changes one. The worker then reads every post again. A topic is switched off, never deleted, so that nobody loses what they chose."""
    await ctx.require_staff("content.publish")
    async with ctx.db.system() as db:
        old = await db.one("select name, hint, area, words, active, sort, kinds from feed_topics where code = %(c)s", c=code)
        new = body.model_dump(exclude={"note"}) | {"words": list(dict.fromkeys(body.words))}
        if not new["words"] and not (old and old["kinds"]):
            raise invalid("words", "Add at least one word, or the topic finds nothing.")
        await db.run("""insert into feed_topics (code, name, hint, area, words, active, sort, updated_by, updated_at) values (%(c)s, %(name)s, %(hint)s, %(area)s, %(words)s, %(active)s, %(sort)s, %(u)s, now())
            on conflict (code) do update set name = excluded.name, hint = excluded.hint, area = excluded.area, words = excluded.words, active = excluded.active, sort = excluded.sort, updated_by = excluded.updated_by, updated_at = now()""", c=code, u=ctx.uid, **new)
        await _everyone_again(db)
    await ctx.audit("feed.topic_changed" if old else "feed.topic_added", target=("feed_topic", code), changes={"before": old, "after": new}, reason=body.note)
    return {"ok": True}


class TryIn(In):
    country_code: Country | None = None
    region_id: UUID | None = None
    topics: Annotated[list[str], Field(max_length=60)] = []
    industries: Annotated[list[str], Field(max_length=60)] = []
    weights: Weights | None = None


@desk.post("/tries")
async def try_out(body: TryIn, ctx: User):
    """What a made-up person would see, with every point counted out. Never a real person's feed."""
    await ctx.require_staff("content.publish")
    async with ctx.db.system() as db:
        made = await db.insert("feed_tries", person=Jsonb(body.model_dump(mode="json", exclude={"weights"})), weights=Jsonb(body.weights) if body.weights else None, asked_by=ctx.uid)
    result: dict[str, Any] | None = None
    async with ctx.db.away():
        for _ in range(40):
            await asyncio.sleep(0.1)
            async with transaction() as db:
                if result := await db.val("select result from feed_tries where id = %(i)s", i=made["id"]):
                    break
    if not result or "error" in result:
        raise ApiError(503, "feed_worker_away", "The feed worker does not answer. Check System health, then try again.")
    async with ctx.db.system() as db:
        full = await feed.cards(db, [(feed.kind_of(p["grp"]), UUID(p["id"])) for p in result["picks"]], False)
        names = await feed_personal.names_of(db, [t for p in result["picks"] for r, n, _ in p["parts"] if r in feed_personal.TAG and n for t in [feed_personal.TAG[r] + n]])
    return {"weights": result["weights"], "items": [{"title": c["title"], "kind": c["kind"], "link": c["link"], "country_code": c.get("country_code"), "points": p["points"], "parts": [{"reason": r, "name": names.get(feed_personal.TAG.get(r, "") + n), "points": v} for r, n, v in p["parts"]]}
                                                     for p in result["picks"] if (c := full.get((feed.kind_of(p["grp"]), UUID(p["id"]))))]}
