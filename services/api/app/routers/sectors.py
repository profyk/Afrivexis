"""Sector pages, and the extra company details each sector asks for. Staff can add fields to any sector."""
from decimal import Decimal, InvalidOperation
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import Field

from ..context import Public, User
from ..db import Db
from ..errors import conflict, invalid, not_found
from ..search import CARD as OPP
from .common import In, Short

router = APIRouter(tags=["sectors"])
FIELD = "f.id, f.sector_id, f.key, f.label, f.help, f.kind, f.unit, f.options, f.filterable, f.sort"


async def clean(db: Db, org: UUID, given: dict[str, Any]) -> dict[str, Any]:
    """Checks each answer against its field. Fields outside the company's sectors are refused."""
    fields = {f["key"]: f for f in await db.all(f"select {FIELD} from sector_fields f where f.active and f.sector_id in (select unnest(array[s.id, s.parent_id]) from company_sectors c join sectors s on s.id = c.sector_id where c.organisation_id = %(o)s)", o=org)}  # noqa: S608
    out: dict[str, Any] = {}
    for k, v in given.items():
        f = fields.get(k)
        if not f:
            raise invalid(f"sector_details.{k}", "Choose the matching sector first.")
        if v is None or v == "" or v == []:
            continue
        ok = {"number": isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= 1e12, "text": isinstance(v, str) and len(v) <= 500, "yes_no": isinstance(v, bool),
              "choice": v in f["options"] if isinstance(v, str) else False, "many": isinstance(v, list) and all(isinstance(x, str) and x in f["options"] for x in v)}[f["kind"]]
        if not ok:
            raise invalid(f"sector_details.{k}", f"This answer does not fit “{f['label']}”.")
        out[k] = v.strip() if isinstance(v, str) else v
    return out


async def filters(db: Db, details: list[str]) -> tuple[str, dict[str, Any]]:
    """Turns `cold_storage:yes`, `fleet_size:10` (at least; or `lead_days:-14` for at most) and `standards:HACCP` into conditions."""
    sql, params = "", {}
    for i, d in enumerate(details[:12]):
        key, _, value = d.partition(":")
        f = await db.one("select kind, options from sector_fields where key = %(k)s and active and filterable", k=key)
        if not f or not value:
            raise invalid("detail", "This filter is not available.")
        params[f"dk{i}"] = key
        if f["kind"] == "number":
            try:
                n = Decimal(value)
            except InvalidOperation as e:
                raise invalid("detail", "Use a number.") from e
            if not n.is_finite():
                raise invalid("detail", "Use a number.")
            params[f"dv{i}"] = abs(n)
            sql += f" and (c.sector_details->>%(dk{i})s)::numeric {'<=' if n < 0 else '>='} %(dv{i})s"
        elif f["kind"] == "yes_no":
            sql += f" and (c.sector_details->>%(dk{i})s)::boolean"
        else:
            params[f"dv{i}"] = value
            sql += f" and {f'c.sector_details->%(dk{i})s ? %(dv{i})s' if f['kind'] == 'many' else f'c.sector_details->>%(dk{i})s = %(dv{i})s'}"
    return sql, params


@router.get("/sectors/{code}")
async def sector(code: str, ctx: Public, country: str | None = None):
    await ctx.feature("sector_pages")
    s = await ctx.db.one("select id, code, name, intro, featured, parent_id from sectors where code = %(c)s and status = 'active'", c=code)
    if not s:
        raise not_found("This sector")
    from .companies import CARD
    async with ctx.db.system() as db:
        s["parts"] = await db.all("select s.id, s.code, s.name, (select count(*) from company_sectors x join public_companies p on p.id = x.organisation_id where x.sector_id = s.id) as companies from sectors s where s.parent_id = %(i)s and s.status = 'active' order by s.sort", i=s["id"])
        s["fields"] = await db.all(f"select {FIELD} from sector_fields f where f.active and f.sector_id in (%(i)s, %(p)s) order by f.sort", i=s["id"], p=s["parent_id"])  # noqa: S608
        mine = "exists (select 1 from app.company_sectors x join app.sectors t on t.id = x.sector_id where x.organisation_id = c.id and %(i)s in (t.id, t.parent_id)) and (%(c)s::text is null or c.country_code = %(c)s or %(c)s = any(c.operating_countries))"
        s["companies"] = await db.page(f"select {CARD}, c.sector_details, count(*) over() as total_ from app.public_companies c where {mine} order by c.verification_level desc, c.updated_at desc", 1, 12, i=s["id"], c=country)  # noqa: S608
        s["opportunities"] = await db.page(f"""select {OPP}, count(*) over() as total_ from app.opportunities o join app.data_sources s on s.id = o.source_id where o.status in ('verified_active','unverified_lead','upcoming') and coalesce(o.closes_at, 'infinity'::timestamptz) > now()
            and (%(c)s::text is null or o.country_code = %(c)s) and exists (select 1 from app.opportunity_sectors x join app.sectors t on t.id = x.sector_id where x.opportunity_id = o.id and %(i)s in (t.id, t.parent_id)) order by coalesce(o.closes_at, 'infinity'::timestamptz)""", 1, 6, i=s["id"], c=country)  # noqa: S608
        s["requests"] = await db.all("""select r.id, r.ref, r.title, r.country_code, r.closes_at from rfqs r where r.visibility = 'public' and r.status = 'open' and r.closes_at > now() and exists (select 1 from rfq_sectors x join sectors t on t.id = x.sector_id where x.rfq_id = r.id and %(i)s in (t.id, t.parent_id)) order by r.closes_at limit 6""", i=s["id"])
        s["guides"] = await db.all("select kind, slug, title, summary from articles where status = 'published' and sector_id = %(i)s and kind in ('guide','sector','report') order by sort limit 6", i=s["id"])
    return s


# ---------- Staff ----------
class PageIn(In):
    intro: Annotated[str, Field(max_length=600)] | None
    featured: bool


@router.put("/admin/sectors/{sid}/page")
async def edit_page(sid: UUID, body: PageIn, ctx: User):
    await ctx.require_staff("taxonomy.edit")
    if not await ctx.db.update("sectors", {"id": sid}, body.model_dump(), "id"):
        raise not_found("This sector")
    await ctx.audit("sector.page_edited", target=("sector", sid), changes={"featured": body.featured})
    return {"ok": True}


@router.get("/admin/sector-fields")
async def fields(ctx: User):
    await ctx.require_staff("taxonomy.edit")
    return await ctx.db.all(f"select {FIELD}, f.active, s.name as sector from sector_fields f join sectors s on s.id = f.sector_id order by s.sort, f.sort")  # noqa: S608


class FieldIn(In):
    label: Short
    help: str | None = None
    unit: str | None = None
    options: Annotated[list[Short], Field(max_length=60)] = []
    filterable: bool = False
    active: bool = True
    sort: int = 0


class NewField(FieldIn):
    sector_id: UUID
    key: Annotated[str, Field(pattern="^[a-z][a-z0-9_]{1,40}$")]
    kind: Literal["number", "text", "choice", "many", "yes_no"]


@router.post("/admin/sector-fields", status_code=201)
async def add_field(body: NewField, ctx: User):
    await ctx.require_staff("taxonomy.edit")
    if body.kind in ("choice", "many") and not body.options:
        raise invalid("options", "Add at least one option.")
    row = await ctx.db.insert("sector_fields", **body.model_dump())
    await ctx.audit("sector.field_added", target=("sector_field", row["id"]), changes={"key": body.key})
    return row


@router.put("/admin/sector-fields/{fid}")
async def edit_field(fid: UUID, body: FieldIn, ctx: User):
    """The key and type never change, so answers already given keep their meaning."""
    await ctx.require_staff("taxonomy.edit")
    f = await ctx.db.one("select kind from sector_fields where id = %(f)s", f=fid)
    if not f:
        raise not_found("This field")
    if f["kind"] in ("choice", "many") and not body.options:
        raise conflict("options", "Add at least one option.")
    await ctx.db.update("sector_fields", {"id": fid}, body.model_dump(), "id")
    await ctx.audit("sector.field_edited", target=("sector_field", fid), changes={"label": body.label, "active": body.active})
    return {"ok": True}
