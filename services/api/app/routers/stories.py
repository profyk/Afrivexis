"""Tutorials, news and updates from merchants, and pictures and videos on everything they post. A person checks each one before the public sees it."""
import re
from datetime import datetime
from typing import Annotated, Any, Literal
from urllib.parse import parse_qs, urlsplit
from uuid import UUID, uuid4

from fastapi import APIRouter, Form, UploadFile
from pydantic import Field, StringConstraints

from .. import checks, mux, pictures
from ..config import settings
from ..context import Ctx, Public, User
from ..errors import ApiError, conflict, forbidden, invalid, not_found
from ..notify import notify_org
from ..scam import caution
from ..sources import must_be_open
from .common import In, Long, Page, Reason, Short, Size, Url, entitlement
from .media import PERMISSION, PLACE, at, place_of, public_picture, shown

router = APIRouter(tags=["stories"])
KIND = Literal["tutorial", "news", "update"]
TOPIC = Literal["money", "saving", "debt", "banking", "insurance", "business", "digital", "safety"]
About = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=300)]
CARD = """s.id, s.slug, s.kind, s.title, s.summary, s.topic, s.minutes, s.promotes, s.status, s.published_at, s.updated_at, o.name as merchant,
    (select m.path from app.media m where m.story_id = s.id and m.kind = 'picture' and m.status = 'shown' order by m.sort, m.created_at limit 1) as path,
    (select m.about from app.media m where m.story_id = s.id and m.kind = 'picture' and m.status = 'shown' order by m.sort, m.created_at limit 1) as picture_about,
    exists (select 1 from app.media m where m.story_id = s.id and m.kind = 'video' and m.status = 'shown') as has_video"""
OPEN = ["planned", "in_progress"]
MOST = {"company": 30, "offering": 8, "opportunity": 8, "story": 20, "project": 60, "showcase": 24, "produce": 8}
STAGE = Literal["before", "during", "finished"]


# ---------- Reading ----------
@router.get("/stories")
async def stories(ctx: Public, kind: KIND | None = None, topic: TOPIC | None = None, page: Page = 1, size: Size = 20):
    await ctx.feature("stories")
    async with ctx.db.system() as db:
        found = await db.page(f"""select {CARD}, count(*) over() as total_ from app.stories s join app.organisations o on o.id = s.organisation_id and o.status = 'active'
            where s.status = 'live' and (%(k)s::text is null or s.kind = %(k)s) and (%(t)s::text is null or s.topic = %(t)s) order by s.published_at desc, s.id""", page, size, k=kind, t=topic)  # noqa: S608
    for s in found["items"]:
        path = s.pop("path")
        s["picture"] = pictures.address(path, small=True) if path and await ctx.on("media") else None
    return found


@router.get("/stories/{slug}")
async def story(slug: str, ctx: Public):
    await ctx.feature("stories")
    async with ctx.db.system() as db:
        s = await db.one("""select s.id, s.slug, s.kind, s.title, s.summary, s.body, s.topic, s.minutes, s.promotes, s.source_url, s.published_at, s.updated_at, s.organisation_id, o.name as merchant, o.kind as merchant_kind, o.verification_level, o.institution_status,
            case when c.published then c.slug end as merchant_page from stories s join organisations o on o.id = s.organisation_id and o.status = 'active' join company_profiles c on c.organisation_id = o.id where s.slug = %(s)s and s.status = 'live'""", s=slug)
        if not s:
            raise not_found("This page")
        s["caution"] = await caution(db, s.pop("organisation_id"))
    s["media"] = await shown(ctx, "story", s["id"])
    return s


# ---------- Writing ----------
class StoryIn(In):
    kind: KIND
    title: Short
    summary: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=400)]
    body: Long = ""
    topic: TOPIC = "business"
    minutes: Annotated[int, Field(ge=1, le=600)] | None = None
    promotes: bool = False
    source_url: Url | None = None


def _check(body: StoryIn) -> None:
    if body.kind == "tutorial" and body.promotes:
        raise invalid("promotes", "A tutorial teaches and does not sell. Post it as a business update instead.")
    if body.kind == "news" and not body.source_url:
        raise invalid("source_url", "Say where the news comes from, so people can check it. News about your own business is a business update.")


async def _own(ctx: Ctx, sid: UUID) -> dict[str, Any]:
    s = await ctx.db.one("select * from stories where id = %(s)s", s=sid)
    if not s or not await ctx.can(s["organisation_id"], "company.edit"):
        raise not_found("This page")
    return s


@router.get("/organisations/{org}/stories")
async def mine(org: UUID, ctx: User):
    await ctx.require(org, "company.edit")
    async with ctx.db.system() as db:
        return await db.all("select id, slug, kind, title, summary, status, review_note, published_at, updated_at from stories where organisation_id = %(o)s order by updated_at desc limit 200", o=org)


@router.post("/organisations/{org}/stories", status_code=201)
async def create(org: UUID, body: StoryIn, ctx: User):
    await ctx.feature("stories")
    await ctx.require(org, "company.edit")
    if await ctx.db.val("select international from organisations where id = %(o)s", o=org):
        raise forbidden("Sellers outside Africa show products only. Tutorials and news come from African members.")
    await ctx.limit("story", 20, 86400)
    _check(body)
    slug = (re.sub(r"[^a-z0-9]+", "-", body.title.lower()).strip("-")[:70] or "story") + "-" + uuid4().hex[:5]
    async with ctx.db.system() as db:
        row = await db.insert("stories", "id, slug, status", organisation_id=org, slug=slug, created_by=ctx.uid, **body.model_dump())
    await ctx.audit("story.created", org=org, target=("story", row["id"]))
    return row


@router.get("/my-stories/{sid}")
async def one(sid: UUID, ctx: User):
    s = await _own(ctx, sid)
    s.pop("reviewed_by")
    return s


@router.put("/my-stories/{sid}")
async def edit(sid: UUID, body: StoryIn, ctx: User):
    """A change to something the public can read, or that a person is checking, makes it a draft again."""
    s = await _own(ctx, sid)
    _check(body)
    async with ctx.db.system() as db:
        await db.update("stories", {"id": sid}, {**body.model_dump(), "status": "draft", "reviewed_by": None, "reviewed_at": None}, "id")
    await ctx.audit("story.edited", org=s["organisation_id"], target=("story", sid))
    return {"id": sid, "status": "draft"}


class Move(In):
    status: Literal["in_review", "draft", "hidden"]


@router.post("/my-stories/{sid}/status")
async def move(sid: UUID, body: Move, ctx: User):
    s = await _own(ctx, sid)
    if s["status"] not in {"in_review": ("draft", "refused"), "draft": ("in_review", "hidden"), "hidden": ("live",)}[body.status]:
        raise conflict("not_now", "This step is not possible right now.")
    async with ctx.db.system() as db:
        if body.status == "in_review" and not s["body"].strip() and not await db.val("select 1 from media where story_id = %(s)s and kind = 'video' and status <> 'broken'", s=sid):
            raise conflict("empty", "Write something or add a video first.")
        if body.status == "in_review" and await db.val("select 1 from media where story_id = %(s)s and status = 'processing'", s=sid):
            raise conflict("not_ready", "Your video is still being prepared. We tell you when it is ready, and then you can send this.")
        await db.run("update stories set status = %(n)s where id = %(s)s", n=body.status, s=sid)
    await ctx.audit(f"story.{body.status}", org=s["organisation_id"], target=("story", sid))
    return {"status": body.status}


@router.delete("/my-stories/{sid}")
async def drop(sid: UUID, ctx: User):
    s = await _own(ctx, sid)
    async with ctx.db.system() as db:
        await db.run("delete from stories where id = %(s)s", s=sid)
    await ctx.audit("story.deleted", org=s["organisation_id"], target=("story", sid))
    return {"ok": True}


# ---------- Pictures and videos ----------
def video(link: str) -> tuple[str, str]:
    """Only the video's own number is kept, so a link can never open anything else."""
    u = urlsplit(link)
    host, parts = (u.hostname or "").removeprefix("www.").removeprefix("m."), [p for p in u.path.split("/") if p]
    key = ""
    if host == "youtu.be" and parts:
        key = parts[0]
    elif host in ("youtube.com", "youtube-nocookie.com"):
        key = parts[1] if len(parts) > 1 and parts[0] in ("shorts", "embed", "live") else parse_qs(u.query).get("v", [""])[0]
    if re.fullmatch(r"[\w-]{11}", key):
        return "youtube", key
    if host in ("vimeo.com", "player.vimeo.com"):
        found = re.fullmatch(r"(?:video/)?(\d{5,12})(?:/([0-9a-f]{6,20}))?", "/".join(parts))
        if found:
            secret = found[2] or parse_qs(u.query).get("h", [""])[0]
            return "vimeo", found[1] + (f"?h={secret}" if re.fullmatch(r"[0-9a-f]{6,20}", secret) else "")
    raise invalid("url", "Paste the link of one YouTube or Vimeo video.")


async def _room(ctx: Ctx, org: UUID, place: PLACE, target: UUID, stage: str | None = None) -> dict[str, Any]:
    """Checks that this place belongs to the merchant, that the person may change it, and that there is room for one more."""
    await ctx.feature("media")
    where = await place_of(ctx, org, place, target)
    async with ctx.db.system() as db:
        if place == "story" and await db.val("select 1 from stories where id = %(s)s and status = 'in_review'", s=target):
            raise conflict("in_review", "Our team is reading this now. Take it back first to add something.")
        if place == "showcase" and await db.val("select 1 from showcases where id = %(s)s and status = 'in_review'", s=target):
            raise conflict("in_review", "Our team is reading this now. Take it back first to add something.")
        if place == "project" and not await db.val("select 1 from projects where id = %(p)s and status = any(%(s)s)", p=target, s=OPEN):
            raise conflict("not_now", "Pictures can be added once the dates are agreed, and until the finished work is sent.")
        if (await db.val(f"select count(*) from media where organisation_id = %(o)s and {at(where)}", o=org, **where)) >= MOST[place]:  # noqa: S608
            raise conflict("full", f"You can add up to {MOST[place]} here. Remove one first.")
        if await db.val("select count(*) from media where organisation_id = %(o)s", o=org) >= 300:
            raise conflict("full", "This account has 300 pictures and videos. Remove some first.")
    return where | ({"stage": stage} if place in ("project", "showcase") else {})


async def _allowance(ctx: Ctx, org: UUID, key: Literal["video_uploads", "video_links"]) -> tuple[int, int]:
    """How many videos the plan has room for, and how many there are.
    A person's own plan also covers their business. It then counts the videos they added anywhere, so one plan is not worth more with more accounts."""
    most, own = await entitlement(ctx.db, key, org=org), await entitlement(ctx.db, key, user=ctx.uid)
    providers = ["mux"] if key == "video_uploads" else ["youtube", "vimeo"]
    async with ctx.db.system() as db:
        used = await db.val(f"select count(*) from media where provider = any(%(p)s) and (project_id is null or provider = 'mux') and {'created_by = %(u)s' if own > most else 'organisation_id = %(o)s'}", p=providers, o=org, u=ctx.uid)  # noqa: S608
    return max(most, own), used


async def _links(ctx: Ctx, org: UUID, place: PLACE) -> dict[str, int | None]:
    """Links have no limit of their own until paid plans are on sale. Proof on a job never counts: nobody pays to show that they finished."""
    allowed, used = await _allowance(ctx, org, "video_links")
    return {"allowed": allowed if place != "project" and await ctx.on("billing") else None, "used": used}


@router.get("/organisations/{org}/media")
async def own_media(org: UUID, ctx: User, place: PLACE = "company", target: UUID | None = None):
    where = await place_of(ctx, org, place, target or org)
    async with ctx.db.system() as db:
        rows = await db.all(f"select id, kind, about, path, width, height, size_bytes, small_bytes, provider, video_id, seconds, status, warnings, stage, plays, enquiries, project_id is not null as on_job from media where organisation_id = %(o)s and {at(where)} order by sort, created_at", o=org, **where)  # noqa: S608
    allowed, used = await _allowance(ctx, org, "video_uploads")
    for r in rows:  # the merchant learns why a link is broken, not what else our team looks at
        r["broken"] = checks.BROKEN.get(next(iter(r["warnings"]), "")) if r["status"] == "broken" else None
        del r["warnings"]
    return {"items": [public_picture(r) for r in rows], "most": MOST[place], "uploads": {"allowed": allowed, "used": used}, "links": await _links(ctx, org, place)}


RIGHTS = "Confirm that you may use this, and that the people in it agree."


@router.post("/organisations/{org}/media/picture", status_code=201)
async def add_picture(org: UUID, ctx: User, file: UploadFile, about: Annotated[About, Form()], rights: Annotated[bool, Form()] = False, place: Annotated[PLACE, Form()] = "company", target: Annotated[UUID | None, Form()] = None, stage: Annotated[STAGE | None, Form()] = None):
    if not rights:
        raise invalid("rights", RIGHTS)
    where = await _room(ctx, org, place, target or org, stage)
    await ctx.limit("picture", 60, 3600)
    data = await file.read(settings().max_upload_mb * 1024 * 1024 + 1)
    if len(data) > settings().max_upload_mb * 1024 * 1024:
        raise invalid("file", f"Pictures can be up to {settings().max_upload_mb} MB.")
    async with ctx.db.away():
        saved, poor = await pictures.save(data, org)
    async with ctx.db.system() as db:
        row = await db.insert("media", organisation_id=org, kind="picture", about=about, created_by=ctx.uid, **where, **saved)
        await checks.store(db, {"id": row["id"], "organisation_id": org, "about": about, "look": saved["look"], "provider": None, "video_id": None}, more=poor)
    await ctx.audit("media.added", org=org, target=("media", row["id"]), changes={"place": place})
    return {**row, "poor": poor}


class VideoIn(In):
    url: Url
    about: About
    rights: bool = False
    place: PLACE = "company"
    target: UUID | None = None
    stage: STAGE | None = None


@router.post("/organisations/{org}/media/video", status_code=201)
async def add_video(org: UUID, body: VideoIn, ctx: User):
    if not body.rights:
        raise invalid("rights", RIGHTS)
    provider, key = video(body.url)
    where = await _room(ctx, org, body.place, body.target or org, body.stage)
    links = await _links(ctx, org, body.place)
    if links["allowed"] is not None and links["used"] >= links["allowed"]:
        raise ApiError(402, "plan_limit", f"Your plan has room for {links['allowed']} video link{'' if links['allowed'] == 1 else 's'}. Remove one first, or choose a larger plan.")
    await ctx.limit("video", 60, 3600)
    try:
        async with ctx.db.away():
            why, words = await checks.ask_site(provider, key, seconds=6)
    except checks.TryLater:  # the worker asks again
        why, words = None, None
    if why:
        raise invalid("url", checks.BROKEN[why])
    async with ctx.db.system() as db:
        row = await db.insert("media", organisation_id=org, kind="video", about=body.about, provider=provider, video_id=key, created_by=ctx.uid, **where)
        if words is not None:
            await checks.store(db, {"id": row["id"], "organisation_id": org, "about": body.about, "look": None, "provider": provider, "video_id": key}, words)
    await ctx.audit("media.added", org=org, target=("media", row["id"]), changes={"place": body.place})
    return row


class UploadIn(In):
    about: About
    rights: bool = False
    place: PLACE = "company"
    target: UUID | None = None
    stage: STAGE | None = None


async def _mux_room(ctx: Ctx, org: UUID) -> None:
    allowed, used = await _allowance(ctx, org, "video_uploads")
    if used >= allowed:
        raise conflict("full", f"Your plan has room for {allowed} uploaded videos. Remove one first, or add a YouTube or Vimeo link.")
    async with ctx.db.system() as db:
        if await db.val("select count(*) from media where provider = 'mux'") >= settings().mux_max_videos:
            raise conflict("full", "There is no room for more uploaded videos right now. Add a YouTube or Vimeo link.")


@router.post("/organisations/{org}/media/upload", status_code=201)
async def upload_video(org: UUID, body: UploadIn, ctx: User):
    """Makes room for one video and answers with the address where the browser sends the file."""
    s = settings()
    if not s.videos_enabled:
        raise ApiError(503, "videos_off", "Videos cannot be uploaded yet. Add a YouTube or Vimeo link.")
    if not body.rights:
        raise invalid("rights", RIGHTS)
    where = await _room(ctx, org, body.place, body.target or org, body.stage)
    if not (await _allowance(ctx, org, "video_uploads"))[0]:
        raise ApiError(402, "plan_limit", "Uploading your own videos comes with a paid plan. Pictures and YouTube or Vimeo links are free.")
    await ctx.limit("upload", 10, 86400)
    origin = ctx.request.headers.get("origin", "")
    mid = uuid4()
    await _mux_room(ctx, org)
    async with ctx.db.away():
        upload, url = await mux.new_upload(mid, origin if origin in s.cors_origins.split(",") else s.web_url)
    async with ctx.db.system() as db:
        await db.run("select pg_advisory_xact_lock(hashtext('mux_room'))")  # two people cannot take the last place
        await _mux_room(ctx, org)  # an upload address that is refused here is never used, and closes by itself after a day
        await db.insert("media", id=mid, organisation_id=org, kind="video", about=body.about, provider="mux", upload_id=upload, status="processing", created_by=ctx.uid, **where)
    await ctx.audit("media.added", org=org, target=("media", mid), changes={"place": body.place, "uploaded": True})
    return {"id": mid, "url": url}


@router.delete("/organisations/{org}/media/{mid}")
async def drop_media(org: UUID, mid: UUID, ctx: User):
    async with ctx.db.system() as db:
        m = await db.one("select m.opportunity_id, m.project_id, p.status from media m left join projects p on p.id = m.project_id where m.id = %(m)s and m.organisation_id = %(o)s", m=mid, o=org)
    if not m or not await ctx.can(org, PERMISSION["opportunity"] if m["opportunity_id"] else PERMISSION["project"] if m["project_id"] else "company.edit"):
        raise not_found("This picture or video")
    if m["project_id"] and m["status"] not in OPEN:
        raise conflict("proof", "This picture is proof on a job, so it stays there. You can leave it out of the gallery.")
    async with ctx.db.system() as db:
        await db.run("delete from media where id = %(m)s", m=mid)
    await ctx.audit("media.deleted", org=org, target=("media", mid))
    return {"ok": True}


@router.post("/organisations/{org}/media/{mid}/again")
async def check_again(org: UUID, mid: UUID, ctx: User):
    """For a broken video link that the merchant repaired. It then waits for our team once more."""
    async with ctx.db.system() as db:
        m = await db.one("select opportunity_id, project_id, provider, video_id from media where id = %(m)s and organisation_id = %(o)s and status = 'broken'", m=mid, o=org)
    if not m or not await ctx.can(org, "opps.submit" if m["opportunity_id"] else "projects.manage" if m["project_id"] else "company.edit"):
        raise not_found("This video")
    await ctx.limit("video", 60, 3600)
    try:
        async with ctx.db.away():
            why, _ = await checks.ask_site(m["provider"], m["video_id"], seconds=6)
    except checks.TryLater as e:
        raise ApiError(503, "video_site_silent", "The video’s site does not answer right now. Please try again later.") from e
    if why:
        raise conflict("still_broken", checks.BROKEN[why])
    async with ctx.db.system() as db:
        await db.run("update media set status = 'waiting', check_status = 'due', check_tries = 0, check_next = now(), warnings = '{}' where id = %(m)s and status = 'broken'", m=mid)
    await ctx.audit("media.checked_again", org=org, target=("media", mid))
    return {"ok": True}


@router.post("/media/{mid}/played")
async def played(mid: UUID, ctx: Public):
    """Adds one to the merchant's total. We do not keep who watched, and one visitor counts once an hour for each video."""
    await ctx.limit("played", 120, 3600)
    try:
        await ctx.limit(f"played:{mid}", 1, 3600)
    except ApiError:
        return {"ok": True}
    async with ctx.db.system() as db:
        await db.run("update media set plays = plays + 1 where id = %(m)s and kind = 'video' and status = 'shown'", m=mid)
    return {"ok": True}


# ---------- Staff review ----------
async def _outsider(ctx: Ctx, db: Any, org: UUID) -> None:
    if await db.val("select 1 from organisation_members where organisation_id = %(o)s and user_id = %(u)s and status = 'active'", o=org, u=ctx.uid):
        raise forbidden("Someone outside the organisation must review this.")


# A page that is not live yet is checked as a whole. Pictures that are only on a private job are nobody's business but the two sides'.
WAITING = "m.status = 'waiting' and (s.id is null or s.status = 'live') and (w.id is null or w.status = 'live') and (m.project_id is null or w.id is not null)"


@router.get("/desk/stories")
async def queue(ctx: User, status: Literal["in_review", "live", "refused"] = "in_review"):
    await ctx.require_staff("content.publish")
    async with ctx.db.system() as db:
        rows = await db.all(f"select {CARD}, s.body, s.source_url, s.review_note, o.id as organisation_id, o.verification_level from app.stories s join app.organisations o on o.id = s.organisation_id where s.status = %(s)s order by s.updated_at limit 100", s=status)  # noqa: S608
        found = await db.all("select id, story_id, kind, about, path, width, height, size_bytes, small_bytes, provider, video_id, seconds, status, check_status, warnings from media where story_id = any(%(i)s) order by sort, created_at", i=[r["id"] for r in rows])
        media = [] if status != "in_review" else await db.all(f"""select m.id, m.kind, m.about, m.path, m.width, m.height, m.size_bytes, m.small_bytes, m.provider, m.video_id, m.seconds, m.status, m.check_status, m.warnings, m.created_at, o.id as organisation_id, o.name as merchant,
              coalesce(s.title, p.title, f.name, g.name, w.title, 'Merchant page') as shown_on from media m join organisations o on o.id = m.organisation_id left join stories s on s.id = m.story_id left join opportunities p on p.id = m.opportunity_id left join company_offerings f on f.id = m.offering_id left join farm_produce g on g.id = m.produce_id left join showcases w on w.id = m.showcase_id
              where {WAITING} order by cardinality(m.warnings) > 0 desc, m.created_at limit 100""")  # noqa: S608
    for r in rows:
        r.pop("path")
        r["media"] = [public_picture(m) for m in found if m["story_id"] == r["id"]]
    for m in [*found, *media]:
        m["warnings"] = checks.explain(m["warnings"])
    return {"stories": rows, "media": [public_picture(m) for m in media]}


class ReviewIn(In):
    approve: bool
    note: Reason
    looked: bool = False       # read the text, looked at every picture and watched every video
    version: datetime          # the last change the reviewer saw
    honest_label: bool = False  # tutorials and news do not sell, and an update that sells says so


@router.post("/desk/stories/{sid}")
async def review(sid: UUID, body: ReviewIn, ctx: User):
    await ctx.require_staff("content.publish")
    if body.approve and not (body.looked and body.honest_label):
        raise conflict("checks_missing", "Confirm that you looked at everything, and that it says so when it sells something.")
    async with ctx.db.system() as db:
        s = await db.one("select * from stories where id = %(s)s and status in ('in_review','live') for update", s=sid)
        if not s:
            raise not_found("This page")
        await _outsider(ctx, db, s["organisation_id"])
        if body.approve and s["updated_at"] != body.version:
            raise conflict("changed", "The merchant changed this after you opened it. Load it again.")
        if body.approve:
            await must_be_open(db, s["source_url"])
            await db.run("update stories set status = 'live', review_note = %(n)s, reviewed_by = %(u)s, reviewed_at = now(), published_at = coalesce(published_at, now()) where id = %(s)s", n=body.note, u=ctx.uid, s=sid)
            await db.run("update media set status = 'shown', reviewed_by = %(u)s, reviewed_at = now() where story_id = %(s)s and status = 'waiting'", u=ctx.uid, s=sid)
        else:
            await db.run("update stories set status = 'refused', review_note = %(n)s, reviewed_by = %(u)s, reviewed_at = now() where id = %(s)s", n=body.note, u=ctx.uid, s=sid)
    await ctx.audit("story.approved" if body.approve else "story.refused", org=s["organisation_id"], target=("story", sid), reason=body.note)
    await notify_org(ctx.db, s["organisation_id"], "company.edit", "work", f"{'Your post is live' if body.approve else 'About your post'}: {s['title']}", "" if body.approve else body.note, f"/news/{s['slug']}" if body.approve else f"/orgs/{s['organisation_id']}/stories/{sid}")
    return {"ok": True}


class LookIn(In):
    approve: bool
    note: Reason | None = None


@router.post("/desk/media/{mid}")
async def look(mid: UUID, body: LookIn, ctx: User):
    """Shows one picture or video, or deletes it with its files. Staff can also delete one that is already shown."""
    await ctx.require_staff("content.publish")
    if not body.approve and not body.note:
        raise invalid("note", "Tell the merchant why.")
    async with ctx.db.system() as db:
        m = await db.one("select organisation_id, about, kind, look::text as look, provider, video_id, status, project_id from media where id = %(m)s and status <> 'processing' and (project_id is null or showcase_id is not null) for update", m=mid)
        if not m:
            raise not_found("This picture or video")
        await _outsider(ctx, db, m["organisation_id"])
        if body.approve:
            if m["status"] == "broken":
                raise conflict("broken", "This video does not play. The merchant must repair its link first.")
            await db.run("update media set status = 'shown', reviewed_by = %(u)s, reviewed_at = now() where id = %(m)s", u=ctx.uid, m=mid)
        elif m["project_id"]:  # out of the gallery, but still proof on the job
            await checks.remember(db, m)
            await db.run("update media set showcase_id = null, status = case when status = 'broken' then status else 'waiting' end, reviewed_by = null, reviewed_at = null where id = %(m)s", m=mid)
        else:
            await checks.remember(db, m)
            await db.run("delete from media where id = %(m)s", m=mid)
    await ctx.audit("media.approved" if body.approve else "media.refused", org=m["organisation_id"], target=("media", mid), reason=body.note)
    if not body.approve:
        await notify_org(ctx.db, m["organisation_id"], "company.edit", "work", f"We removed this {m['kind']}: {m['about']}", body.note or "", "/portal/posts")
    return {"ok": True}
