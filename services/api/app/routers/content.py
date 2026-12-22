"""Lessons, guides, reports, country and sector pages, help and legal pages."""
from datetime import UTC, date, datetime
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter

from ..context import Ctx, Public, User
from ..errors import ApiError, conflict, forbidden, not_found
from ..publishing import announce_legal, publish_article
from .common import In, Long, Page, Reason, Short, Size, Url, entitlement

router = APIRouter(prefix="/content", tags=["content"])
Kind = Literal["help", "legal", "lesson", "guide", "report", "country", "sector", "page"]
Access = Literal["public", "member", "professional", "enterprise"]


async def may_read(ctx: Ctx, access: str) -> bool:
    if access == "public" or ctx.staff:
        return True
    if not ctx.maybe_user:
        return False
    if access == "member":
        return True
    key = "reports_professional" if access == "professional" else "reports_enterprise"
    if await entitlement(ctx.db, key, user=ctx.uid):
        return True
    async with ctx.db.system() as db:
        return bool(await db.val("select 1 from organisation_members m join subscriptions s on s.organisation_id = m.organisation_id and s.status = 'active' and (s.ends_at is null or s.ends_at > now()) join plan_entitlements e on e.plan_code = s.plan_code and e.key = %(k)s where m.user_id = %(u)s and m.status = 'active'", k=key, u=ctx.uid))


@router.get("")
async def articles(ctx: Public, kind: Kind, country: str | None = None, sector_id: UUID | None = None, topic: str | None = None, q: str | None = None, page: Page = 1, size: Size = 50):
    data = await ctx.db.page(
        """select a.id, a.kind, a.slug, a.title, a.summary, a.country_code, a.sector_id, a.topic, a.audience, a.access, a.authority, a.data_period, a.confidence, a.minutes, a.published_at, a.last_reviewed_on, a.needs_legal_review, count(*) over() as total_
           from articles a where a.status = 'published' and a.kind = %(k)s and (%(c)s::text is null or a.country_code = %(c)s) and (%(s)s::uuid is null or a.sector_id = %(s)s) and (%(t)s::text is null or a.topic = %(t)s)
             and (%(q)s::text is null or a.search @@ websearch_to_tsquery('english', %(q)s)) order by a.sort, a.title""", page, size, k=kind, c=country, s=sector_id, t=topic, q=q)
    if ctx.maybe_user and kind == "lesson":
        done = {r["article_id"] for r in await ctx.db.all("select article_id from learning_progress where user_id = %(u)s", u=ctx.uid)}
        for a in data["items"]:
            a["completed"] = a["id"] in done
    return data


@router.get("/{kind}/{slug}")
async def article(kind: Kind, slug: str, ctx: Public, version: str | None = None):
    a = await ctx.db.one("select * from articles where kind = %(k)s and slug = %(s)s and ((%(v)s::text is null and status = 'published') or (version = %(v)s and status in ('published','archived','scheduled')))", k=kind, s=slug, v=version)
    if not a:
        raise not_found("This page")
    a["sources"] = await ctx.db.all("select title, publisher, url, accessed_on from article_sources where article_id = %(a)s order by sort", a=a["id"])
    a["author"] = await ctx.db.val("select display_name from people where id = %(i)s", i=a["author_id"]) or "Afrivexis"
    a["reviewer"] = await ctx.db.val("select display_name from people where id = %(i)s", i=a["reviewer_id"])
    a["completed"] = bool(await ctx.db.val("select 1 from learning_progress where user_id = %(u)s and article_id = %(a)s", u=ctx.uid, a=a["id"])) if ctx.maybe_user else False
    if kind == "legal":
        a["versions"] = await ctx.db.all("select version, status, effective_on, change_summary from articles where kind = 'legal' and slug = %(s)s and status in ('published','archived','scheduled') and reviewer_id is not null order by effective_on desc nulls last, created_at desc", s=slug)
    a["locked"] = not await may_read(ctx, a["access"])
    if a["locked"]:
        a["body"] = ""
    for k in ("search", "author_id", "reviewer_id"):
        a.pop(k)
    return a


@router.put("/lessons/{aid}/done")
async def finish(aid: UUID, ctx: User):
    if not await ctx.db.run("insert into learning_progress (user_id, article_id) select %(u)s, id from articles where id = %(a)s and kind = 'lesson' and status = 'published' on conflict do nothing", u=ctx.uid, a=aid):
        if not await ctx.db.val("select 1 from learning_progress where user_id = %(u)s and article_id = %(a)s", u=ctx.uid, a=aid):
            raise not_found("This lesson")
    return {"ok": True}


# ---------- Editing ----------
class SourceIn(In):
    title: Short
    publisher: str | None = None
    url: Url
    accessed_on: date | None = None


class ArticleIn(In):
    kind: Kind
    slug: Short
    title: Short
    summary: str = ""
    body: Long = ""
    country_code: str | None = None
    sector_id: UUID | None = None
    topic: str | None = None
    audience: str | None = None
    access: Access = "public"
    version: Short = "1"
    needs_legal_review: bool = False
    authority: str | None = None
    data_period: str | None = None
    methodology: Long | None = None
    assumptions: Long | None = None
    limitations: Long | None = None
    confidence: Literal["high", "medium", "low"] | None = None
    minutes: int | None = None
    sort: int = 0
    effective_on: date | None = None
    change_summary: str | None = None
    material_change: bool = False
    seo_title: str | None = None
    seo_description: str | None = None
    sources: list[SourceIn] = []


desk = APIRouter(prefix="/desk/content", tags=["content desk"])


@desk.get("")
async def all_articles(ctx: User, kind: Kind | None = None, status: str | None = None, page: Page = 1, size: Size = 50):
    await ctx.require_staff("content.edit")
    return await ctx.db.page("select a.id, a.kind, a.slug, a.title, a.status, a.version, a.country_code, a.needs_legal_review, a.last_reviewed_on, a.updated_at, a.author_id = %(u)s as mine, count(*) over() as total_ from articles a where (%(k)s::text is null or kind = %(k)s) and (%(s)s::text is null or status = %(s)s) order by (status = 'in_review') desc, updated_at desc", page, size, u=ctx.uid, k=kind, s=status)


@desk.get("/{aid}")
async def full(aid: UUID, ctx: User):
    await ctx.require_staff("content.edit")
    a = await ctx.db.one("select * from articles where id = %(a)s", a=aid)
    if not a:
        raise not_found("This page")
    a.pop("search")
    a["mine"] = a["author_id"] == ctx.uid
    a["sources"] = await ctx.db.all("select title, publisher, url, accessed_on from article_sources where article_id = %(a)s order by sort", a=aid)
    return a


async def _sources(ctx: Ctx, aid: UUID, rows: list[SourceIn]) -> None:
    await ctx.db.run("delete from article_sources where article_id = %(a)s", a=aid)
    for i, s in enumerate(rows):
        await ctx.db.insert("article_sources", article_id=aid, sort=i, **s.model_dump())


@desk.post("", status_code=201)
async def create(body: ArticleIn, ctx: User):
    await ctx.require_staff("content.edit")
    if await ctx.db.val("select 1 from articles where kind = %(k)s and slug = %(s)s and version = %(v)s", k=body.kind, s=body.slug, v=body.version):
        raise conflict("exists", "This page and version already exist. Use a new version.")
    row = await ctx.db.insert("articles", **body.model_dump(exclude={"sources"}), author_id=ctx.uid)
    await _sources(ctx, row["id"], body.sources)
    await ctx.audit("content.created", target=("article", row["id"]))
    return row


@desk.put("/{aid}")
async def edit(aid: UUID, body: ArticleIn, ctx: User):
    await ctx.require_staff("content.edit")
    old = await ctx.db.one("select kind, status from articles where id = %(a)s", a=aid)
    if not old:
        raise not_found("This page")
    if old["status"] in ("published", "archived"):
        raise conflict("published", "Make a new version to change a published page.")
    await ctx.db.update("articles", {"id": aid}, {**body.model_dump(exclude={"sources"}), "status": "draft", "author_id": ctx.uid}, "id")
    await _sources(ctx, aid, body.sources)
    await ctx.audit("content.edited", target=("article", aid))
    return {"ok": True}


class NewVersion(In):
    version: Short


@desk.post("/{aid}/version", status_code=201)
async def version(aid: UUID, body: NewVersion, ctx: User):
    await ctx.require_staff("content.edit")
    a: dict[str, Any] | None = await ctx.db.one("select * from articles where id = %(a)s", a=aid)
    if not a:
        raise not_found("This page")
    if await ctx.db.val("select 1 from articles where kind = %(k)s and slug = %(s)s and version = %(v)s", k=a["kind"], s=a["slug"], v=body.version):
        raise conflict("exists", "This version already exists.")
    for k in ("id", "search", "created_at", "updated_at", "published_at", "reviewer_id", "last_reviewed_on", "publish_at", "change_summary", "material_change", "effective_on"):
        a.pop(k)
    row = await ctx.db.insert("articles", **{**a, "version": body.version, "status": "draft", "author_id": ctx.uid})
    await ctx.db.run("insert into article_sources (article_id, title, publisher, url, accessed_on, sort) select %(n)s, title, publisher, url, accessed_on, sort from article_sources where article_id = %(a)s", n=row["id"], a=aid)
    return row


class MoveIn(In):
    status: Literal["in_review", "published", "archived", "draft"]
    note: Reason
    publish_at: datetime | None = None


@desk.post("/{aid}/status")
async def move(aid: UUID, body: MoveIn, ctx: User):
    await ctx.require_staff("content.edit")
    a = await ctx.db.one("select * from articles where id = %(a)s", a=aid)
    if not a:
        raise not_found("This page")
    vals: dict[str, Any]
    if body.status == "published":
        await ctx.require_staff("legal.publish" if a["kind"] == "legal" else "content.publish")
        if a["author_id"] == ctx.uid:
            raise forbidden("Someone else must review a page you wrote.")
        if a["kind"] in ("guide", "report") and not await ctx.db.val("select 1 from article_sources where article_id = %(a)s", a=aid):
            raise conflict("sources_missing", "Add at least one source.")
        need = {"report": ["methodology", "limitations", "data_period", "confidence"], "guide": ["authority", "limitations"]}.get(a["kind"], [])
        if gaps := [n for n in need if not a[n]]:
            raise ApiError(409, "details_missing", "Fill in: " + ", ".join(g.replace("_", " ") for g in gaps) + ".")
        if a["kind"] == "legal" and a["slug"] in ("terms", "privacy") and not a["change_summary"] and await ctx.db.val("select 1 from articles where kind = 'legal' and slug = %(s)s and status = 'published'", s=a["slug"]):
            raise ApiError(409, "details_missing", "Say in plain words what changed, so people can decide.")
        later = bool(body.publish_at and body.publish_at > datetime.now(UTC))
        vals = {"status": "scheduled" if later else "in_review", "publish_at": body.publish_at if later else None, "reviewer_id": ctx.uid, "last_reviewed_on": date.today()}
        if later and a["kind"] == "legal":
            vals["effective_on"] = body.publish_at.date()  # type: ignore[union-attr]
        await ctx.db.update("articles", {"id": aid}, vals, "id")
        if a["kind"] == "legal" and a["slug"] in ("terms", "privacy") and a["material_change"]:
            await announce_legal(ctx.db, a, body.publish_at.date() if later else date.today())  # type: ignore[union-attr]
        if not later:
            await publish_article(ctx.db, a)
        await ctx.audit("content.scheduled" if later else "content.published", target=("article", aid), changes={"kind": a["kind"], "slug": a["slug"], "version": a["version"], "at": body.publish_at}, reason=body.note)
        return {"status": "scheduled" if later else "published"}
    if a["status"] == "published" and body.status != "archived":
        raise conflict("published", "Make a new version to change a published page.")
    if a["status"] == "published" and a["kind"] == "legal":
        raise conflict("legal_live", "A live legal document can only be replaced by a newer version.")
    await ctx.db.update("articles", {"id": aid}, {"status": body.status, "publish_at": None}, "id")
    await ctx.audit(f"content.{body.status}", target=("article", aid), changes={"kind": a["kind"], "slug": a["slug"], "version": a["version"]}, reason=body.note)
    return {"ok": True}
