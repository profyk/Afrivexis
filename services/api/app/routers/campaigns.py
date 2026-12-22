"""Education campaigns by banks and other sponsors. Teaching and product offers never mix, and a sponsor sees a person only if they agree."""
import re
from datetime import date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter
from pydantic import Field

from ..context import Ctx, Public, User
from ..errors import conflict, forbidden, invalid, not_found
from ..notify import notify_org
from .common import In, Long, Page, Reason, Short, Size, Text, Url

router = APIRouter(tags=["campaigns"])
CARD = "c.id, c.slug, c.title, c.summary, c.audience, c.topic, c.country_code, c.starts_on, c.ends_on, c.status, o.name as sponsor, o.institution_type as sponsor_type, (select count(*) from app.campaign_parts p where p.campaign_id = c.id) as parts"


@router.get("/campaigns")
async def campaigns(ctx: Public, topic: str | None = None, country: str | None = None, page: Page = 1, size: Size = 20):
    await ctx.feature("campaigns")
    async with ctx.db.system() as db:
        return await db.page(f"select {CARD}, count(*) over() as total_ from app.campaigns c join app.organisations o on o.id = c.organisation_id and o.status = 'active' where c.status = 'live' and current_date between c.starts_on and c.ends_on and (%(t)s::text is null or c.topic = %(t)s) and (%(c)s::text is null or c.country_code = %(c)s) order by c.starts_on desc", page, size, t=topic, c=country)  # noqa: S608


@router.get("/campaigns/{slug}")
async def campaign(slug: str, ctx: Public):
    await ctx.feature("campaigns")
    c = await ctx.db.one("select * from campaigns where slug = %(s)s", s=slug)
    if not c:
        raise not_found("This campaign")
    async with ctx.db.system() as db:
        c |= await db.one("select o.name as sponsor, o.institution_type as sponsor_type, p.slug as sponsor_page, p.published as sponsor_public from organisations o join company_profiles p on p.organisation_id = o.id where o.id = %(o)s", o=c["organisation_id"]) or {}
        c["parts"] = await db.all("select id, kind, title, body, url, starts_at, minutes from campaign_parts where campaign_id = %(c)s order by sort", c=c["id"])
    c["me"] = await ctx.db.one("select parts_done, completed_at, shared_contact_at from campaign_people where campaign_id = %(c)s and user_id = %(u)s", c=c["id"], u=ctx.uid) if ctx.maybe_user else None
    for k in ("created_by", "reviewed_by", "review_note"):
        c.pop(k)
    return c


class ProgressIn(In):
    part_id: UUID | None = None
    done: bool = True
    share_contact: bool | None = None  # a separate, clear choice; can be taken back


@router.put("/campaigns/{slug}/me")
async def take_part(slug: str, body: ProgressIn, ctx: User):
    c = await ctx.db.one("select id from campaigns where slug = %(s)s and status = 'live'", s=slug)
    if not c:
        raise not_found("This campaign")
    async with ctx.db.system() as db:
        parts = {r["id"] for r in await db.all("select id from campaign_parts where campaign_id = %(c)s", c=c["id"])}
        if body.part_id and body.part_id not in parts:
            raise not_found("This part")
        await db.run("insert into campaign_people (campaign_id, user_id) values (%(c)s, %(u)s) on conflict do nothing", c=c["id"], u=ctx.uid)
        me = await db.one("select * from campaign_people where campaign_id = %(c)s and user_id = %(u)s for update", c=c["id"], u=ctx.uid)
        assert me
        finished = set(me["parts_done"]) & parts
        if body.part_id:
            finished = finished | {body.part_id} if body.done else finished - {body.part_id}
        await db.run("""update campaign_people set parts_done = %(p)s, completed_at = case when %(a)s then coalesce(completed_at, now()) end,
            shared_contact_at = case when %(s)s::boolean is null then shared_contact_at when %(s)s then coalesce(shared_contact_at, now()) end where campaign_id = %(c)s and user_id = %(u)s""", p=list(finished), a=finished == parts, s=body.share_contact, c=c["id"], u=ctx.uid)
    if body.share_contact is not None:
        await ctx.audit("campaign.contact_shared" if body.share_contact else "campaign.contact_withdrawn", target=("campaign", c["id"]))
    return await ctx.db.one("select parts_done, completed_at, shared_contact_at from campaign_people where campaign_id = %(c)s and user_id = %(u)s", c=c["id"], u=ctx.uid)


@router.delete("/campaigns/{slug}/me")
async def leave(slug: str, ctx: User):
    async with ctx.db.system() as db:
        await db.run("delete from campaign_people where user_id = %(u)s and campaign_id = (select id from campaigns where slug = %(s)s)", u=ctx.uid, s=slug)
    return {"ok": True}


# ---------- The sponsor ----------
class PartIn(In):
    kind: Literal["lesson", "video", "event"]
    title: Short
    body: Long = ""
    url: Url | None = None
    starts_at: datetime | None = None
    minutes: Annotated[int, Field(ge=1, le=600)] | None = None


class CampaignIn(In):
    title: Short
    summary: Text
    audience: Short | None = None
    topic: Literal["money", "saving", "debt", "banking", "insurance", "business", "digital", "safety"]
    country_code: str = "ZA"
    starts_on: date
    ends_on: date
    offer_text: Reason | None = None
    offer_url: Url | None = None
    licence_details: Short | None = None
    parts: Annotated[list[PartIn], Field(max_length=40)] = []


async def _own(ctx: Ctx, cid: UUID) -> dict[str, Any]:
    c = await ctx.db.one("select * from campaigns where id = %(c)s", c=cid)
    if not c or not await ctx.can(c["organisation_id"], "programme.manage"):
        raise not_found("This campaign")
    return c


def _check(body: CampaignIn) -> None:
    if body.ends_on < body.starts_on:
        raise invalid("ends_on", "The end must be after the start.")
    if (body.offer_text or body.offer_url) and not (body.offer_text and body.offer_url and body.licence_details):
        raise invalid("licence_details", "An offer needs its text, its link and the provider’s licence details.")
    for i, p in enumerate(body.parts):
        if (p.kind == "lesson" and not p.body.strip()) or (p.kind == "video" and not p.url) or (p.kind == "event" and not p.starts_at):
            raise invalid(f"parts.{i}", "A lesson needs text, a video needs a link and an event needs a date.")
        if p.url and not p.url.startswith("https://"):
            raise invalid(f"parts.{i}.url", "Use a link that starts with https://.")
        if p.starts_at and p.starts_at.tzinfo is None:
            raise invalid(f"parts.{i}.starts_at", "Include the time zone.")


async def _save(ctx: Ctx, body: CampaignIn, cid: UUID | None, org: UUID | None) -> dict[str, Any]:
    _check(body)
    vals = body.model_dump(exclude={"parts"})
    async with ctx.db.system() as db:
        if cid:
            await db.update("campaigns", {"id": cid}, {**vals, "status": "draft", "reviewed_by": None, "reviewed_at": None}, "id")
            await db.run("delete from campaign_parts where campaign_id = %(c)s", c=cid)
        else:
            slug = (re.sub(r"[^a-z0-9]+", "-", body.title.lower()).strip("-")[:60] or "campaign") + "-" + uuid4().hex[:5]
            cid = (await db.insert("campaigns", organisation_id=org, slug=slug, created_by=ctx.uid, **vals))["id"]
        for i, p in enumerate(body.parts):
            await db.insert("campaign_parts", campaign_id=cid, sort=i, **p.model_dump())
    return {"id": cid}


@router.get("/organisations/{org}/campaigns")
async def mine(org: UUID, ctx: User):
    await ctx.require(org, "programme.manage")
    async with ctx.db.system() as db:
        rows = await db.all(f"select {CARD}, c.review_note, c.updated_at from app.campaigns c join app.organisations o on o.id = c.organisation_id where c.organisation_id = %(o)s order by c.updated_at desc", o=org)  # noqa: S608
    return rows


@router.post("/organisations/{org}/campaigns", status_code=201)
async def create(org: UUID, body: CampaignIn, ctx: User):
    await ctx.feature("campaigns")
    await ctx.require(org, "programme.manage")
    row = await _save(ctx, body, None, org)
    await ctx.audit("campaign.created", org=org, target=("campaign", row["id"]))
    return row


@router.get("/my-campaigns/{cid}")
async def one(cid: UUID, ctx: User):
    """The full campaign with its figures. Groups under five are hidden, and names appear only for people who agreed."""
    c = await _own(ctx, cid)
    async with ctx.db.system() as db:
        c["parts"] = await db.all("select id, kind, title, body, url, starts_at, minutes, (select count(*) from campaign_people x where x.campaign_id = p.campaign_id and p.id = any(x.parts_done)) as finished from campaign_parts p where campaign_id = %(c)s order by sort", c=cid)
        f = await db.one("select count(*) as joined, count(completed_at) as completed from campaign_people where campaign_id = %(c)s", c=cid) or {}
        c["shared"] = await db.all("select u.display_name, u.email, x.shared_contact_at from campaign_people x join users u on u.id = x.user_id and u.status = 'active' where x.campaign_id = %(c)s and x.shared_contact_at is not null order by x.shared_contact_at desc limit 500", c=cid)
    if c["shared"]:
        await ctx.audit("campaign.contacts_viewed", org=c["organisation_id"], target=("campaign", cid), changes={"count": len(c["shared"])})

    def shown(n: int) -> int | None:
        return None if 0 < n < 5 else n
    c["figures"] = {k: shown(v) for k, v in f.items()}
    for p in c["parts"]:
        p["finished"] = shown(p["finished"])
    return c


@router.put("/my-campaigns/{cid}")
async def edit(cid: UUID, body: CampaignIn, ctx: User):
    c = await _own(ctx, cid)
    if c["status"] in ("live", "in_review"):
        raise conflict("stop_first", "Stop the campaign or take it back from review before you change it. It is reviewed again before it returns.")
    await _save(ctx, body, cid, None)
    await ctx.audit("campaign.edited", org=c["organisation_id"], target=("campaign", cid))
    return {"ok": True}


class Move(In):
    status: Literal["in_review", "draft", "stopped"]


@router.post("/my-campaigns/{cid}/status")
async def move(cid: UUID, body: Move, ctx: User):
    c = await _own(ctx, cid)
    allowed = {"in_review": ("draft", "refused", "stopped"), "draft": ("in_review",), "stopped": ("live",)}
    if c["status"] not in allowed[body.status]:
        raise conflict("not_now", "This step is not possible right now.")
    async with ctx.db.system() as db:
        if body.status == "in_review":
            if not await db.val("select 1 from organisations where id = %(o)s and kind = 'institution' and institution_status = 'approved'", o=c["organisation_id"]):
                raise conflict("not_confirmed", "Afrivexis must confirm your institution before a campaign can run.")
            if not await db.val("select 1 from campaign_parts where campaign_id = %(c)s", c=cid):
                raise conflict("empty", "Add at least one lesson, video or event.")
        await db.run("update campaigns set status = %(s)s where id = %(c)s", s=body.status, c=cid)
    await ctx.audit(f"campaign.{body.status}", org=c["organisation_id"], target=("campaign", cid))
    return {"ok": True}


# ---------- Staff review ----------
@router.get("/desk/campaigns")
async def queue(ctx: User, status: Literal["in_review", "live", "refused", "stopped"] = "in_review"):
    await ctx.require_staff("content.publish")
    async with ctx.db.system() as db:
        return await db.all(f"select {CARD}, c.offer_text, c.offer_url, c.licence_details, c.review_note, (select json_agg(p order by p.sort) from app.campaign_parts p where p.campaign_id = c.id) as contents from app.campaigns c join app.organisations o on o.id = c.organisation_id where c.status = %(s)s order by c.updated_at", s=status)  # noqa: S608


class ReviewIn(In):
    approve: bool
    note: Reason
    teaching_is_neutral: bool = False
    links_opened: bool = False


@router.post("/desk/campaigns/{cid}")
async def review(cid: UUID, body: ReviewIn, ctx: User):
    await ctx.require_staff("content.publish")
    if body.approve and not (body.teaching_is_neutral and body.links_opened):
        raise conflict("checks_missing", "Confirm that the lessons do not sell a product and that you opened every link.")
    async with ctx.db.system() as db:
        c = await db.one("select * from campaigns where id = %(c)s and status in ('in_review','live') for update", c=cid)
        if not c:
            raise not_found("This campaign")
        if await db.val("select 1 from organisation_members where organisation_id = %(o)s and user_id = %(u)s and status = 'active'", o=c["organisation_id"], u=ctx.uid):
            raise forbidden("Someone outside the organisation must review this.")
        await db.run("update campaigns set status = %(s)s, review_note = %(n)s, reviewed_by = %(u)s, reviewed_at = now() where id = %(c)s", s="live" if body.approve else "refused", n=body.note, u=ctx.uid, c=cid)
    await ctx.audit("campaign.approved" if body.approve else "campaign.refused", org=c["organisation_id"], target=("campaign", cid), reason=body.note)
    await notify_org(ctx.db, c["organisation_id"], "programme.manage", "events", f"{'Approved' if body.approve else 'Needs changes'}: {c['title']}", body.note, f"/orgs/{c['organisation_id']}/campaigns")
    return {"ok": True}
