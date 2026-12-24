"""The news feed, what people save and hide in it, and the headlines our team adds."""
from datetime import date, timedelta
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import Field, StringConstraints

from .. import feed
from ..context import Ctx, Public, User
from ..errors import conflict, forbidden, invalid, not_found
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
    """Newest first, mixed. `next` is the cursor of the following page. Someone signed in never sees what they hid."""
    await ctx.feature("feed")
    who = await feed.person(ctx.db, ctx.uid) if ctx.maybe_user or view != "all" else None
    out = await feed.page(ctx.db, await _open_groups(ctx, show), size=size, cursor=cursor, who=who, view=view, country=country, show_pictures=await ctx.on("media"))
    out["sponsor"] = next(iter(await sponsored("feed", ctx)), None) if not cursor and view != "following" else None
    out["you"] = {"country_code": who.country, "sectors": bool(who.sectors), "follows": who.follows} if who else None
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
    return {"ok": True}


@router.delete("/feed/marks/{mark}/{kind}/{item}")
async def unmark(mark: Literal["saved", "hidden"], kind: Kind | Literal["merchant"], item: UUID, ctx: User):
    await ctx.db.run("delete from feed_marks where user_id = %(u)s and mark = %(m)s and kind = %(k)s and item_id = %(i)s", u=ctx.uid, m=mark, k=kind, i=item)
    return {"ok": True}


@router.delete("/feed/hidden")
async def show_all_again(ctx: User):
    """Brings back single posts. Merchants stay hidden until the person chooses each one."""
    await ctx.db.run("delete from feed_marks where user_id = %(u)s and mark = 'hidden' and kind <> 'merchant'", u=ctx.uid)
    return {"ok": True}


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
        h = await db.one("select status, created_by from headlines where id = %(i)s for update", i=hid)
        if not h:
            raise not_found("This headline")
        if h["status"] != ("draft" if body.live else "live"):
            raise conflict("not_now", "This step is not possible right now.")
        if body.live:
            if not body.read_it:
                raise conflict("checks_missing", "Confirm that you opened the link and read the news there.")
            if h["created_by"] == ctx.uid and await db.val("select enabled from feature_flags where key = 'second_person_review'"):
                raise forbidden("Someone else must check a headline you wrote.")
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
