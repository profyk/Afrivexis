"""Industrial sites, road construction, buildings and finished work that merchants show. A person checks each one first.
Work that was followed as a job here says who confirmed it. Work done elsewhere never does."""
import re
from datetime import date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter
from pydantic import Field, StringConstraints

from .. import checks, pictures
from ..context import Ctx, Public, User
from ..errors import conflict, invalid, not_found
from ..notify import notify_org
from ..scam import caution
from .common import In, Page, Reason, Short, Size
from .media import public_picture, shown
from .stories import MOST, _outsider

router = APIRouter(tags=["showcases"])
KIND = Literal["factory", "warehouse", "road", "building", "bridge", "water", "energy", "mining", "farm", "equipment", "delivery", "other"]
STAGE = Literal["site", "under_way", "completed"]
FIRST = "(select m.{0} from app.media m where m.showcase_id = s.id and m.kind = 'picture' and m.status = 'shown' order by (m.stage = 'finished') desc nulls last, m.sort, m.created_at limit 1)"
CARD = f"""s.id, s.slug, s.title, s.summary, s.kind, s.stage, s.country_code, s.place, s.started_on, s.finished_on, s.status, s.published_at, s.updated_at, o.name as merchant,
    {FIRST.format('path')} as path, {FIRST.format('about')} as picture_about, coalesce(p.status = 'completed' and not p.related, false) as confirmed"""
FROM = "app.showcases s join app.organisations o on o.id = s.organisation_id and o.status = 'active' left join app.projects p on p.id = s.project_id"
MEDIA = "id, showcase_id, project_id, kind, about, path, width, height, size_bytes, small_bytes, provider, video_id, seconds, status, stage"


def _card(s: dict[str, Any], show: bool = True) -> dict[str, Any]:
    path = s.pop("path")
    return s | {"picture": pictures.address(path, small=True) if path and show else None}


@router.get("/showcases")
async def showcases(ctx: Public, kind: KIND | None = None, stage: STAGE | None = None, country: str | None = None, page: Page = 1, size: Size = 24):
    await ctx.feature("showcases")
    async with ctx.db.system() as db:
        found = await db.page(f"""select {CARD}, count(*) over() as total_ from {FROM} where s.status = 'live' and (%(k)s::text is null or s.kind = %(k)s) and (%(g)s::text is null or s.stage = %(g)s) and (%(c)s::text is null or s.country_code = %(c)s)
            order by s.published_at desc, s.id""", page, size, k=kind, g=stage, c=country)  # noqa: S608
    show = await ctx.on("media")
    found["items"] = [_card(s, show) for s in found["items"]]
    return found


@router.get("/showcases/{slug}")
async def showcase(slug: str, ctx: Public):
    await ctx.feature("showcases")
    async with ctx.db.system() as db:
        s = await db.one("""select s.id, s.slug, s.title, s.summary, s.kind, s.stage, s.country_code, s.place, s.started_on, s.finished_on, s.client_name, s.published_at, s.updated_at, s.organisation_id, o.name as merchant, o.kind as merchant_kind, o.verification_level, o.institution_status,
              case when c.published then c.slug end as merchant_page, case when p.status = 'completed' and not p.related then json_build_object('by', p.completed_by, 'on', p.completed_at, 'on_time', not p.was_late) end as confirmed
            from showcases s join organisations o on o.id = s.organisation_id and o.status = 'active' join company_profiles c on c.organisation_id = o.id left join projects p on p.id = s.project_id where s.slug = %(s)s and s.status = 'live'""", s=slug)
        if not s:
            raise not_found("This page")
        s["caution"] = await caution(db, s.pop("organisation_id"))
    s["media"] = await shown(ctx, "showcase", s["id"])
    return s


async def gallery(ctx: Ctx, org: UUID) -> list[dict[str, Any]]:
    """The newest work of one merchant, for its public page."""
    if not await ctx.on("showcases"):
        return []
    show = await ctx.on("media")
    async with ctx.db.system() as db:
        return [_card(s, show) for s in await db.all(f"select {CARD} from {FROM} where s.status = 'live' and s.organisation_id = %(o)s order by s.published_at desc limit 9", o=org)]  # noqa: S608


# ---------- The merchant's own ----------
class ShowIn(In):
    title: Short
    summary: Annotated[str, StringConstraints(strip_whitespace=True, min_length=20, max_length=3000)]
    kind: KIND
    stage: STAGE
    country_code: Annotated[str, Field(pattern="^[A-Z]{2}$")]
    place: Short | None = None
    started_on: date | None = None
    finished_on: date | None = None
    client_name: Short | None = None
    client_agreed: bool = False     # the client said in writing that it may be named
    project_id: UUID | None = None


async def _check(ctx: Ctx, org: UUID, body: ShowIn, sid: UUID | None = None) -> None:
    if body.finished_on and body.started_on and body.finished_on < body.started_on:
        raise invalid("finished_on", "The finish comes after the start.")
    if (body.finished_on and body.finished_on > date.today()) or (body.stage == "completed" and not body.finished_on):
        raise invalid("finished_on", "Completed work needs the day it was finished, today or earlier.")
    if body.client_name and not body.client_agreed:
        raise invalid("client_agreed", "Name a client only when the client agreed in writing.")
    async with ctx.db.system() as db:
        if not await db.val("select 1 from country_config where code = %(c)s", c=body.country_code):
            raise invalid("country_code", "Choose a country.")
        if not body.project_id:
            return
        p = await db.one("select client_name, client_may_be_named, completed_by from projects where id = %(p)s and contractor_org = %(o)s and status = 'completed'", p=body.project_id, o=org)
        if not p:
            raise not_found("A finished job of yours")
        if body.client_name and p["completed_by"] == "client" and not p["client_may_be_named"]:
            raise invalid("client_name", "This client chose not to be named.")
        if await db.val("select 1 from showcases where project_id = %(p)s and id is distinct from %(s)s", p=body.project_id, s=sid):
            raise conflict("exists", "This job is already in your gallery.")


async def _own(ctx: Ctx, sid: UUID) -> dict[str, Any]:
    s = await ctx.db.one("select * from showcases where id = %(s)s", s=sid)
    if not s or not await ctx.can(s["organisation_id"], "company.edit"):
        raise not_found("This page")
    return s


@router.get("/organisations/{org}/showcases")
async def mine(org: UUID, ctx: User):
    await ctx.require(org, "company.edit")
    async with ctx.db.system() as db:
        return await db.all("select id, slug, title, summary, kind, stage, status, review_note, published_at, updated_at, (select count(*) from media m where m.showcase_id = s.id) as pictures from showcases s where organisation_id = %(o)s order by updated_at desc limit 200", o=org)


@router.post("/organisations/{org}/showcases", status_code=201)
async def create(org: UUID, body: ShowIn, ctx: User):
    await ctx.feature("showcases")
    await ctx.require(org, "company.edit")
    await ctx.limit("showcase", 30, 86400)
    await _check(ctx, org, body)
    slug = (re.sub(r"[^a-z0-9]+", "-", body.title.lower()).strip("-")[:70] or "work") + "-" + uuid4().hex[:5]
    async with ctx.db.system() as db:
        row = await db.insert("showcases", "id, slug, status", organisation_id=org, slug=slug, created_by=ctx.uid, **body.model_dump())
    await ctx.audit("showcase.created", org=org, target=("showcase", row["id"]))
    return row


@router.get("/my-showcases/{sid}")
async def one(sid: UUID, ctx: User):
    s = await _own(ctx, sid)
    s.pop("reviewed_by")
    async with ctx.db.system() as db:  # pictures already on the job, to choose from
        s["job_pictures"] = [public_picture(m) for m in await db.all(f"select {MEDIA} from media where project_id = %(p)s and organisation_id = %(o)s and status not in ('processing','broken') order by created_at", p=s["project_id"], o=s["organisation_id"])] if s["project_id"] else []  # noqa: S608
    return s


@router.put("/my-showcases/{sid}")
async def edit(sid: UUID, body: ShowIn, ctx: User):
    """A change to something the public can read, or that a person is checking, makes it a draft again."""
    s = await _own(ctx, sid)
    await _check(ctx, s["organisation_id"], body, sid)
    async with ctx.db.system() as db:
        if s["project_id"] and body.project_id != s["project_id"]:
            await db.run("update media set showcase_id = null, status = case when status = 'broken' then status else 'waiting' end, reviewed_by = null, reviewed_at = null where showcase_id = %(s)s and project_id is not null", s=sid)
        await db.update("showcases", {"id": sid}, {**body.model_dump(), "status": "draft", "reviewed_by": None, "reviewed_at": None}, "id")
    await ctx.audit("showcase.edited", org=s["organisation_id"], target=("showcase", sid))
    return {"id": sid, "status": "draft"}


class PickIn(In):
    media_ids: Annotated[list[UUID], Field(max_length=MOST["showcase"])]


@router.put("/my-showcases/{sid}/pictures")
async def pick(sid: UUID, body: PickIn, ctx: User):
    """Chooses which pictures from the job may also be public. The others stay private."""
    s = await _own(ctx, sid)
    if s["status"] == "in_review":
        raise conflict("in_review", "Our team is reading this now. Take it back first to change the pictures.")
    async with ctx.db.system() as db:
        own = await db.val("select count(*) from media where showcase_id = %(s)s and project_id is null", s=sid)
        if own + len(set(body.media_ids)) > MOST["showcase"]:
            raise conflict("full", f"You can add up to {MOST['showcase']} here.")
        await db.run("update media set showcase_id = null, status = case when status = 'broken' then status else 'waiting' end, reviewed_by = null, reviewed_at = null where showcase_id = %(s)s and project_id is not null and id <> all(%(m)s)", s=sid, m=body.media_ids)
        n = await db.run("update media set showcase_id = %(s)s where project_id = %(p)s and organisation_id = %(o)s and status not in ('processing','broken') and id = any(%(m)s)", s=sid, p=s["project_id"], o=s["organisation_id"], m=body.media_ids)
    await ctx.audit("showcase.pictures", org=s["organisation_id"], target=("showcase", sid), changes={"chosen": n})
    return {"chosen": n}


class Move(In):
    status: Literal["in_review", "draft", "hidden"]


@router.post("/my-showcases/{sid}/status")
async def move(sid: UUID, body: Move, ctx: User):
    s = await _own(ctx, sid)
    if s["status"] not in {"in_review": ("draft", "refused"), "draft": ("in_review", "hidden"), "hidden": ("live",)}[body.status]:
        raise conflict("not_now", "This step is not possible right now.")
    async with ctx.db.system() as db:
        if body.status == "in_review":
            if not await db.val("select 1 from media where showcase_id = %(s)s and status not in ('processing','broken')", s=sid):
                raise conflict("empty", "Add at least one picture first.")
            if await db.val("select 1 from media where showcase_id = %(s)s and status = 'processing'", s=sid):
                raise conflict("not_ready", "Your video is still being prepared. We tell you when it is ready, and then you can send this.")
        await db.run("update showcases set status = %(n)s where id = %(s)s", n=body.status, s=sid)
    await ctx.audit(f"showcase.{body.status}", org=s["organisation_id"], target=("showcase", sid))
    return {"status": body.status}


@router.delete("/my-showcases/{sid}")
async def drop(sid: UUID, ctx: User):
    """Pictures that are proof on a job stay on the job."""
    s = await _own(ctx, sid)
    async with ctx.db.system() as db:
        await db.run("delete from showcases where id = %(s)s", s=sid)
    await ctx.audit("showcase.deleted", org=s["organisation_id"], target=("showcase", sid))
    return {"ok": True}


# ---------- Staff review ----------
@router.get("/desk/showcases")
async def queue(ctx: User, status: Literal["in_review", "live", "refused"] = "in_review"):
    await ctx.require_staff("content.publish")
    async with ctx.db.system() as db:
        rows = await db.all(f"select {CARD}, s.client_name, s.review_note, o.id as organisation_id, o.verification_level, s.project_id is not null as from_job from {FROM} where s.status = %(s)s order by s.updated_at limit 100", s=status)  # noqa: S608
        found = await db.all(f"select {MEDIA}, check_status, warnings from media where showcase_id = any(%(i)s) order by sort, created_at", i=[r["id"] for r in rows])  # noqa: S608
    for r in rows:
        r.pop("path")
        r["media"] = [public_picture(m | {"warnings": checks.explain(m["warnings"])}) for m in found if m["showcase_id"] == r["id"]]
    return rows


class ReviewIn(In):
    approve: bool
    note: Reason
    looked: bool = False         # every picture and video
    no_faces: bool = False       # nobody can be recognised who may not have agreed, and nothing private can be read
    version: datetime


@router.post("/desk/showcases/{sid}")
async def review(sid: UUID, body: ReviewIn, ctx: User):
    await ctx.require_staff("content.publish")
    if body.approve and not (body.looked and body.no_faces):
        raise conflict("checks_missing", "Confirm that you looked at every picture, and that nothing private can be seen.")
    async with ctx.db.system() as db:
        s = await db.one("select * from showcases where id = %(s)s and status in ('in_review','live') for update", s=sid)
        if not s:
            raise not_found("This page")
        await _outsider(ctx, db, s["organisation_id"])
        if body.approve and s["updated_at"] != body.version:
            raise conflict("changed", "The merchant changed this after you opened it. Load it again.")
        if body.approve:
            await db.run("update showcases set status = 'live', review_note = %(n)s, reviewed_by = %(u)s, reviewed_at = now(), published_at = coalesce(published_at, now()) where id = %(s)s", n=body.note, u=ctx.uid, s=sid)
            await db.run("update media set status = 'shown', reviewed_by = %(u)s, reviewed_at = now() where showcase_id = %(s)s and status = 'waiting'", u=ctx.uid, s=sid)
        else:
            await db.run("update showcases set status = 'refused', review_note = %(n)s, reviewed_by = %(u)s, reviewed_at = now() where id = %(s)s", n=body.note, u=ctx.uid, s=sid)
    await ctx.audit("showcase.approved" if body.approve else "showcase.refused", org=s["organisation_id"], target=("showcase", sid), reason=body.note)
    await notify_org(ctx.db, s["organisation_id"], "company.edit", "work", f"{'Your work is in the gallery' if body.approve else 'About your gallery page'}: {s['title']}", "" if body.approve else body.note, f"/work/{s['slug']}" if body.approve else f"/orgs/{s['organisation_id']}/showcases/{sid}")
    return {"ok": True}
