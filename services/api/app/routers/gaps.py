"""Gaps that entrepreneurs can fill. Every figure has a source and a day to look again, and is left out after that day. Facts and first steps, never a promise of profit."""
from datetime import date, timedelta
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import Field

from ..context import Ctx, Public, User
from ..db import Db
from ..errors import conflict, forbidden, invalid, not_found
from .common import AFRICA, In, Reason, Short

router = APIRouter(prefix="/gaps", tags=["gaps"])
desk = APIRouter(prefix="/desk/gaps", tags=["gaps"])
CARD = "g.id, g.slug, g.kind, g.title, g.summary, g.country_code, s.id as sector_id, s.code as sector_code, s.name as sector, coalesce(p.code, s.code) as industry_code, coalesce(p.name, s.name) as industry"
FROM = "gaps g join sectors s on s.id = g.sector_id left join sectors p on p.id = s.parent_id"
FACT = "kind, side, label, amount::float8 as amount, unit, year, estimate, detail, source_name, source_url, checked_on"
# A gap stays public only while at least one of its figures is current. Without a figure it would be an opinion.
LIVE = "g.status = 'published' and s.status = 'active' and exists (select 1 from gap_facts f where f.gap_id = g.id and f.kind = 'figure' and f.check_again_on >= current_date)"


async def listed(db: Db, sector: str | None = None, country: str | None = None) -> list[dict[str, Any]]:
    """The gaps in one industry, its parts included, or in all of them. Each comes with its first two figures."""
    rows = await db.all(f"select {CARD} from {FROM} where {LIVE} and (%(s)s::text is null or %(s)s in (s.code, p.code)) and (%(c)s::text is null or g.country_code is null or g.country_code = %(c)s) order by g.sort, g.title", s=sector, c=country)  # noqa: S608
    facts = await db.all(f"select gap_id, {FACT} from gap_facts where kind = 'figure' and check_again_on >= current_date and gap_id = any(%(i)s) order by sort", i=[r["id"] for r in rows])  # noqa: S608
    for r in rows:
        r["figures"] = [{k: v for k, v in f.items() if k != "gap_id"} for f in facts if f["gap_id"] == r["id"]][:2]
    return rows


# ---------- What everyone sees ----------
@router.get("")
async def gaps(ctx: Public, sector: str | None = None, country: str | None = None):
    await ctx.feature("gaps")
    async with ctx.db.system() as db:
        return await listed(db, sector, country)


@router.get("/{slug}")
async def gap(slug: str, ctx: Public):
    """One gap, and what Afrivexis already has for someone who wants to fill it."""
    await ctx.feature("gaps")
    async with ctx.db.system() as db:
        g = await db.one(f"select {CARD}, g.make, g.jobs, g.steps, g.watch_out, g.updated_at from {FROM} where g.slug = %(s)s and {LIVE}", s=slug)  # noqa: S608
        if not g:
            raise not_found("This gap")
        facts = await db.all(f"select {FACT} from gap_facts where gap_id = %(g)s and check_again_on >= current_date order by sort", g=g["id"])  # noqa: S608
        here = "(t.id = %(s)s or t.parent_id = %(s)s)"
        g["found"] = await db.one(f"""select
              (select count(distinct c.id) from public_companies c join company_sectors x on x.organisation_id = c.id join sectors t on t.id = x.sector_id where {here}) as companies,
              (select count(distinct o.id) from opportunities o join opportunity_sectors x on x.opportunity_id = o.id join sectors t on t.id = x.sector_id where {here} and o.category = 'procurement'
                 and o.status in ('verified_active','unverified_lead') and coalesce(o.closes_at, 'infinity'::timestamptz) > now()) as tenders,
              (select count(*) from opportunities o where o.category = 'funding' and o.status in ('verified_active','unverified_lead') and coalesce(o.closes_at, 'infinity'::timestamptz) > now()) as funding""", s=g["sector_id"])  # noqa: S608
    for k in ("figure", "rule", "help"):
        g[f"{k}s"] = [f for f in facts if f["kind"] == k]
    return g


@router.post("/{slug}/idea", status_code=201)
async def keep_as_idea(slug: str, ctx: User):
    """Puts the gap in the person's own list of ideas, where they work it out further. Asking twice gives back the same idea."""
    await ctx.feature("gaps")
    async with ctx.db.system() as db:
        g = await db.one(f"select g.title, g.summary, g.steps from {FROM} where g.slug = %(s)s and {LIVE}", s=slug)  # noqa: S608
    if not g:
        raise not_found("This gap")
    if old := await ctx.db.val("select id from business_ideas where user_id = %(u)s and name = %(n)s", u=ctx.uid, n=g["title"]):
        return {"id": old}
    if await ctx.db.val("select count(*) from business_ideas where user_id = %(u)s", u=ctx.uid) >= 20:
        raise conflict("too_many", "You can keep up to 20 ideas. Remove one first.")
    row = await ctx.db.insert("business_ideas", user_id=ctx.uid, name=g["title"], problem=g["summary"], next_test=g["steps"][0] if g["steps"] else None)
    return {"id": row["id"]}


# ---------- Staff ----------
Line = Annotated[str, Field(min_length=3, max_length=300)]
Lines = Annotated[list[Line], Field(min_length=1, max_length=12)]


class GapIn(In):
    slug: Annotated[str, Field(pattern="^[a-z0-9]+(-[a-z0-9]+)*$", max_length=80)]
    sector_id: UUID
    country_code: Annotated[str, Field(pattern="^[A-Z]{2}$")] | None = None
    kind: Literal["import", "raw", "need"]
    title: Short
    summary: Annotated[str, Field(min_length=20, max_length=500)]
    make: Lines
    jobs: Lines
    steps: Lines
    watch_out: Annotated[str, Field(min_length=20, max_length=600)]
    sort: Annotated[int, Field(ge=0, le=9999)] = 100


class FactIn(In):
    """The person opened the source and compared it."""
    kind: Literal["figure", "rule", "help"]
    side: Literal["buys", "sells", "raw", "made"] | None = None
    label: Short
    amount: Annotated[float, Field(ge=0, le=1e15)] | None = None
    unit: Literal["usd", "zar", "tonnes", "people", "homes", "percent"] | None = None
    year: Annotated[int, Field(ge=2000, le=2100)] | None = None
    estimate: bool = False
    detail: Annotated[str, Field(max_length=800)] | None = None
    source_name: Short
    source_url: Annotated[str, Field(pattern="^https://", max_length=1000)]
    check_again_on: date
    sort: Annotated[int, Field(ge=0, le=9999)] = 100
    note: Reason

    def row(self) -> dict[str, Any]:
        today = date.today()
        if not today < self.check_again_on <= today + timedelta(days=366):
            raise invalid("check_again_on", "Choose a day within the next year.")
        if self.kind == "figure":
            if self.amount is None:
                raise invalid("amount", "Add the number from the source.")
            if not self.unit:
                raise invalid("unit", "Say what the number counts.")
            if self.unit == "percent" and self.amount > 100:
                raise invalid("amount", "A share can't be more than 100.")
            if self.year and self.year > today.year:
                raise invalid("year", "This year has not come yet.")
        elif not self.detail:
            raise invalid("detail", "Explain it in plain words.")
        row = self.model_dump(exclude={"note"})
        if self.kind != "figure":
            row |= {"side": None, "amount": None, "unit": None, "year": None, "estimate": False}
        return row | {"checked_on": today}


async def _may_change(ctx: Ctx, status: str) -> None:
    if status == "published" and not await ctx.staff_can("content.publish"):
        raise forbidden("This gap is on the website. Ask someone who publishes pages to change its text.")


@desk.get("")
async def everything(ctx: User):
    await ctx.require_staff("gaps.edit")
    async with ctx.db.system() as db:
        rows = await db.all("select g.*, s.name as sector from gaps g join sectors s on s.id = g.sector_id order by g.status = 'archived', g.sort, g.title")
        facts = await db.all("select *, amount::float8 as amount, check_again_on < current_date as late, check_again_on <= current_date + 14 as due from gap_facts order by sort, label")
    return [{**r, "facts": [f for f in facts if f["gap_id"] == r["id"]]} for r in rows]


async def _save(ctx: Ctx, body: GapIn, gid: UUID | None) -> dict[str, Any]:
    await ctx.require_staff("gaps.edit")
    if body.country_code and body.country_code not in AFRICA:
        raise invalid("country_code", "Choose a country in Africa.")
    async with ctx.db.system() as db:
        if body.country_code and not await db.val("select 1 from country_config where code = %(c)s", c=body.country_code):
            raise invalid("country_code", "Add this country under Countries first.")
        if not await db.val("select 1 from sectors where id = %(s)s and status = 'active'", s=body.sector_id):
            raise invalid("sector_id", "Choose a sector.")
        if await db.val("select 1 from gaps where slug = %(s)s and id is distinct from %(g)s", s=body.slug, g=gid):
            raise invalid("slug", "Another gap already has this web address.")
        row = {**body.model_dump(), "updated_by": ctx.uid}
        if gid is None:
            gid = (await db.insert("gaps", **row))["id"]
        else:
            old = await db.val("select status from gaps where id = %(g)s", g=gid)
            if not old:
                raise not_found("This gap")
            await _may_change(ctx, old)
            await db.update("gaps", {"id": gid}, row, "id")
    await ctx.audit("gap.saved", target=("gap", gid), changes={"title": body.title})
    return {"id": gid}


@desk.post("", status_code=201)
async def add(body: GapIn, ctx: User):
    """A new gap starts as a draft."""
    return await _save(ctx, body, None)


@desk.put("/{gid}")
async def change(gid: UUID, body: GapIn, ctx: User):
    return await _save(ctx, body, gid)


class StatusIn(In):
    status: Literal["draft", "published", "archived"]


@desk.put("/{gid}/status")
async def show(gid: UUID, body: StatusIn, ctx: User):
    await ctx.require_staff("gaps.edit")
    await ctx.require_staff("content.publish")
    async with ctx.db.system() as db:
        if body.status == "published" and not await db.val("select 1 from gap_facts where gap_id = %(g)s and kind = 'figure' and check_again_on >= current_date", g=gid):
            raise conflict("figure_missing", "Add at least one figure with a current source first.")
        if not await db.update("gaps", {"id": gid}, {"status": body.status}, "id"):
            raise not_found("This gap")
    await ctx.audit(f"gap.{body.status}", target=("gap", gid))
    return {"ok": True}


@desk.post("/{gid}/facts", status_code=201)
async def add_fact(gid: UUID, body: FactIn, ctx: User):
    await ctx.require_staff("gaps.edit")
    row = body.row()
    async with ctx.db.system() as db:
        if not await db.val("select 1 from gaps where id = %(g)s", g=gid):
            raise not_found("This gap")
        if await db.val("select count(*) from gap_facts where gap_id = %(g)s", g=gid) >= 30:
            raise conflict("too_many", "Remove a fact before you add another.")
        fid = (await db.insert("gap_facts", gap_id=gid, updated_by=ctx.uid, **row))["id"]
    await ctx.audit("gap.fact_added", target=("gap", gid), changes={"label": body.label}, reason=body.note)
    return {"id": fid}


@desk.put("/facts/{fid}")
async def check_fact(fid: UUID, body: FactIn, ctx: User):
    await ctx.require_staff("gaps.edit")
    row = body.row()
    async with ctx.db.system() as db:
        done = await db.one(f"update gap_facts set {', '.join(f'{k} = %({k})s' for k in row)}, updated_by = %(u)s, updated_at = now() where id = %(f)s returning gap_id", f=fid, u=ctx.uid, **row)  # noqa: S608
    if not done:
        raise not_found("This fact")
    await ctx.audit("gap.fact_checked", target=("gap", done["gap_id"]), changes={"label": body.label, "amount": body.amount, "check_again_on": str(body.check_again_on)}, reason=body.note)
    return {"ok": True}


@desk.delete("/facts/{fid}")
async def drop_fact(fid: UUID, note: Reason, ctx: User):
    await ctx.require_staff("gaps.edit")
    async with ctx.db.system() as db:
        old = await db.one("delete from gap_facts where id = %(f)s returning gap_id, label", f=fid)
    if not old:
        raise not_found("This fact")
    await ctx.audit("gap.fact_removed", target=("gap", old["gap_id"]), changes={"label": old["label"]}, reason=note)
    return {"ok": True}
