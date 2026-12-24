"""Industry pages, and the extra company details each industry asks for. An industry is a row in `sectors`: staff add one, or change what its page says, without new code."""
import re
from decimal import Decimal, InvalidOperation
from typing import Annotated, Any, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter
from pydantic import Field, StringConstraints

from ..context import Ctx, Public, User
from ..db import Db
from ..errors import conflict, invalid, not_found
from ..search import CARD as OPP
from .common import AFRICA, In, Short
from .products import CARD as PRODUCT
from .products import pictures
from .trade import Checked, Code

router = APIRouter(tags=["sectors"])
FIELD = "f.id, f.sector_id, f.key, f.label, f.help, f.kind, f.unit, f.options, f.filterable, f.sort, f.register_name, f.register_url"
FACT = "f.id, f.kind, f.country_code, f.title, f.body, f.source_name, f.source_url, f.checked_on, f.check_again_on"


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
    """Everything Afrivexis holds about one industry. A part of an industry also shows what its parent says."""
    await ctx.feature("sector_pages")
    s = await ctx.db.one("""select s.id, s.code, s.name, s.intro, s.featured, s.parent_id, s.area, coalesce(s.caution, p.caution) as caution, s.check_first or coalesce(p.check_first, false) as check_first, p.code as parent_code, p.name as parent
        from sectors s left join sectors p on p.id = s.parent_id where s.code = %(c)s and s.status = 'active'""", c=code)
    if not s:
        raise not_found("This industry")
    from .companies import CARD
    guides, investors = await ctx.on("industry_guides"), await ctx.on("investor_directory")
    args = {"i": s["id"], "p": s["parent_id"], "c": country}
    async with ctx.db.system() as db:
        s["parts"] = await db.all("select s.id, s.code, s.name, (select count(*) from company_sectors x join public_companies p on p.id = x.organisation_id where x.sector_id = s.id) as companies from sectors s where s.parent_id = %(i)s and s.status = 'active' order by s.sort", i=s["id"])
        s["fields"] = await db.all(f"select {FIELD} from sector_fields f where f.active and f.sector_id in (%(i)s, %(p)s) order by f.sort", i=s["id"], p=s["parent_id"])  # noqa: S608
        mine = "exists (select 1 from app.company_sectors x join app.sectors t on t.id = x.sector_id where x.organisation_id = c.id and %(i)s in (t.id, t.parent_id)) and (%(c)s::text is null or c.country_code = %(c)s or %(c)s = any(c.operating_countries))"
        s["companies"] = await db.page(f"select {CARD}, c.sector_details, count(*) over() as total_ from app.public_companies c where {mine} order by c.international, c.verification_level desc, c.updated_at desc", 1, 12, i=s["id"], c=country)  # noqa: S608
        s["products"] = await db.page(f"select {PRODUCT}, count(*) over() as total_ from public_products p where p.sector_id in (select id from sectors where %(i)s in (id, parent_id)) and (%(c)s::text is null or p.country_code = %(c)s or %(c)s = any(p.delivers_to)) order by p.international, p.verification_level desc, p.updated_at desc", 1, 4, i=s["id"], c=country)  # noqa: S608
        # Money is listed apart, because people look for work and for funding in different moments.
        open_now = f"""select {OPP}, count(*) over() as total_ from app.opportunities o join app.data_sources s on s.id = o.source_id where o.status in ('verified_active','unverified_lead','upcoming') and coalesce(o.closes_at, 'infinity'::timestamptz) > now()
            and (%(c)s::text is null or o.country_code = %(c)s) and exists (select 1 from app.opportunity_sectors x join app.sectors t on t.id = x.sector_id where x.opportunity_id = o.id and %(i)s in (t.id, t.parent_id)) and (o.category in ('funding','support_programme')) = %(money)s order by coalesce(o.closes_at, 'infinity'::timestamptz)"""  # noqa: S608
        s["opportunities"] = await db.page(open_now, 1, 6, i=s["id"], c=country, money=False)
        s["funding"] = await db.page(open_now, 1, 4, i=s["id"], c=country, money=True)
        s["requests"] = await db.all("""select r.id, r.ref, r.title, r.country_code, r.closes_at from rfqs r where r.visibility = 'public' and r.status = 'open' and r.closes_at > now() and exists (select 1 from rfq_sectors x join sectors t on t.id = x.sector_id where x.rfq_id = r.id and %(i)s in (t.id, t.parent_id)) order by r.closes_at limit 6""", i=s["id"])
        s["guides"] = await db.all("select kind, slug, title, summary from articles where status = 'published' and sector_id in (%(i)s, %(p)s) and kind in ('guide','sector','report') order by sort limit 6", i=s["id"], p=s["parent_id"])
        s["investors"] = await db.val("""select count(*) from investor_profiles where published and app.org_active(organisation_id) and audience = 'public' and check_expires_on >= current_date and (cardinality(sector_ids) = 0 or sector_ids && array[%(i)s, %(p)s]::uuid[])
            and (%(c)s::text is null or cardinality(country_codes) = 0 or %(c)s = any(country_codes))""", **args) if investors else 0
        s["tools"] = await db.all("select t.label, t.text, t.path from sector_tools t left join feature_flags f on f.key = t.feature where t.sector_id in (%(i)s, %(p)s) and (t.feature is null or f.enabled) order by t.sector_id <> %(i)s, t.sort", i=s["id"], p=s["parent_id"])
        s["tools"] = list({t["path"]: t for t in reversed(s["tools"])}.values())[::-1]   # the industry's own words win over its parent's for the same page
        s["facts"] = await db.all(f"select {FACT}, s.name as sector from sector_facts f join sectors s on s.id = f.sector_id where f.active and f.check_again_on >= current_date and f.sector_id in (select id from sectors where status = 'active' and %(i)s in (id, parent_id) or id = %(p)s) and (%(c)s::text is null or f.country_code is null or f.country_code = %(c)s) order by f.sector_id <> %(i)s, f.sort, f.title", **args) if guides else []  # noqa: S608
        s["needs"] = await db.all("select t.code, t.name, p.code as parent, l.why from sector_links l join sectors t on t.id = l.needs_id and t.status = 'active' left join sectors p on p.id = t.parent_id where l.sector_id = %(i)s order by l.sort", i=s["id"]) if guides else []
        s["needed_by"] = await db.all("select t.code, t.name, p.code as parent, l.why from sector_links l join sectors t on t.id = l.sector_id and t.status = 'active' left join sectors p on p.id = t.parent_id where l.needs_id = %(i)s order by t.name", i=s["id"]) if guides else []
    await pictures(ctx, s["products"]["items"])
    return s


# ---------- Staff ----------
Area = Literal["land", "build", "make", "move", "people", "services"]


class PageIn(In):
    intro: Annotated[str, Field(max_length=600)] | None
    featured: bool
    area: Area = "services"
    caution: Annotated[str, Field(max_length=800)] | None = None
    check_first: bool = False
    check_guide: Annotated[str, Field(max_length=1000)] | None = None


@router.put("/admin/sectors/{sid}/page")
async def edit_page(sid: UUID, body: PageIn, ctx: User):
    await ctx.require_staff("taxonomy.edit")
    if body.check_first and not body.check_guide:
        raise invalid("check_guide", "Write what the person who checks has to look for.")
    now = await ctx.db.one("select check_first, caution, check_guide from sectors where id = %(s)s", s=sid)
    if not now:
        raise not_found("This industry")
    if any(now[k] != getattr(body, k) for k in ("check_first", "caution", "check_guide")):
        await ctx.require_staff("rules.manage")   # warnings and checks are safety, not wording
    await ctx.db.update("sectors", {"id": sid}, body.model_dump(), "id")
    async with ctx.db.system() as db:
        await db.run("update sectors set area = %(a)s where parent_id = %(s)s", a=body.area, s=sid)
        held = await db.val("select app.hold_offers()") if body.check_first else 0
    await ctx.audit("sector.page_edited", target=("sector", sid), changes={"featured": body.featured, "area": body.area, "check_first": body.check_first, "offers_held": held})
    return {"held": held}


@router.get("/admin/industries")
async def industries(ctx: User):
    """Everything staff can change about an industry, also what is hidden or late."""
    await ctx.require_staff("taxonomy.edit", "rules.manage")
    async with ctx.db.system() as db:
        return {"facts": await db.all(f"select {FACT}, f.sector_id, f.sort, f.active, f.check_again_on < current_date as late, f.check_again_on <= current_date + 14 as due from sector_facts f order by f.kind, f.sort, f.title"),  # noqa: S608
                "links": await db.all("select l.sector_id, l.needs_id, l.why, l.sort, t.name as needs from sector_links l join sectors t on t.id = l.needs_id order by l.sort"),
                "tools": await db.all("select id, sector_id, label, text, path, feature, sort from sector_tools order by sort")}


Kind = Literal["need", "trade", "law", "fraud"]


class FactIn(Checked):
    sector_id: UUID
    kind: Kind
    country_code: Code | None = None
    title: Short
    body: Annotated[str, Field(min_length=10, max_length=1200)]
    source_name: Short
    active: bool = True
    sort: Annotated[int, Field(ge=0, le=1000)] = 100


async def _save_fact(ctx: Ctx, body: FactIn, fid: UUID | None) -> dict[str, Any]:
    await ctx.require_staff("rules.manage")
    if body.country_code and body.country_code not in AFRICA:
        raise invalid("country_code", "Choose a country in Africa.")
    row = {**body.model_dump(exclude={"source_url", "check_again_on", "note"}), **body.dates(), "updated_by": ctx.uid}
    async with ctx.db.system() as db:
        if not await db.val("select 1 from sectors where id = %(s)s", s=body.sector_id):
            raise invalid("sector_id", "Choose the industry.")
        if fid is None:
            if await db.val("select count(*) from sector_facts where sector_id = %(s)s", s=body.sector_id) >= 40:
                raise conflict("too_many", "Remove one of the forty facts of this industry before you add another.")
            fid = (await db.insert("sector_facts", code=f"added_{uuid4().hex[:12]}", **row))["id"]
        elif not await db.run(f"update sector_facts set {', '.join(f'{k} = %({k})s' for k in row)}, updated_at = now() where id = %(fid)s", fid=fid, **row):  # noqa: S608
            raise not_found("This fact")
    await ctx.audit("industry.fact", target=("sector_fact", fid), changes={"title": body.title, "active": body.active, "check_again_on": str(body.check_again_on)}, reason=body.note)
    return {"id": fid}


@router.post("/admin/industry-facts", status_code=201)
async def add_fact(body: FactIn, ctx: User):
    return await _save_fact(ctx, body, None)


@router.put("/admin/industry-facts/{fid}")
async def change_fact(fid: UUID, body: FactIn, ctx: User):
    return await _save_fact(ctx, body, fid)


class LinkIn(In):
    why: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=200)]
    sort: Annotated[int, Field(ge=0, le=1000)] = 100


@router.put("/admin/sectors/{sid}/needs/{other}")
async def link(sid: UUID, other: UUID, body: LinkIn, ctx: User):
    await ctx.require_staff("taxonomy.edit")
    if sid == other:
        raise invalid("needs_id", "Choose another industry.")
    async with ctx.db.system() as db:
        if await db.val("select count(*) from sectors where id in (%(a)s, %(b)s)", a=sid, b=other) != 2:
            raise not_found("This industry")
        await db.run("insert into sector_links (sector_id, needs_id, why, sort) values (%(a)s, %(b)s, %(w)s, %(n)s) on conflict (sector_id, needs_id) do update set why = excluded.why, sort = excluded.sort", a=sid, b=other, w=body.why, n=body.sort)
    await ctx.audit("industry.link", target=("sector", sid), changes={"needs": str(other)})
    return {"ok": True}


@router.delete("/admin/sectors/{sid}/needs/{other}")
async def unlink(sid: UUID, other: UUID, ctx: User):
    await ctx.require_staff("taxonomy.edit")
    async with ctx.db.system() as db:
        if not await db.run("delete from sector_links where sector_id = %(a)s and needs_id = %(b)s", a=sid, b=other):
            raise not_found("This link")
    await ctx.audit("industry.unlink", target=("sector", sid), changes={"needs": str(other)})
    return {"ok": True}


class ToolIn(In):
    label: Short
    text: Short
    path: Annotated[str, Field(max_length=200)]
    sort: Annotated[int, Field(ge=0, le=1000)] = 100


async def _save_tool(ctx: Ctx, sid: UUID, body: ToolIn, tid: UUID | None) -> dict[str, Any]:
    """Only a page of Afrivexis itself, so an industry page can never send people to a strange website."""
    await ctx.require_staff("taxonomy.edit")
    if not re.fullmatch(r"/(?!/)[a-z0-9/?&=_.-]*", body.path):
        raise invalid("path", "Give the address of a page on Afrivexis, for example /transport.")
    async with ctx.db.system() as db:
        if not await db.val("select 1 from sectors where id = %(s)s", s=sid):
            raise not_found("This industry")
        if await db.val("select 1 from sector_tools where sector_id = %(s)s and path = %(p)s and id is distinct from %(t)s", s=sid, p=body.path, t=tid):
            raise conflict("exists", "This industry already has a door to that page.")
        if tid is None:
            tid = (await db.insert("sector_tools", sector_id=sid, **body.model_dump()))["id"]
        elif not await db.run("update sector_tools set label = %(label)s, text = %(text)s, path = %(path)s, sort = %(sort)s where id = %(t)s and sector_id = %(s)s", t=tid, s=sid, **body.model_dump()):
            raise not_found("This door")
    await ctx.audit("industry.door", target=("sector", sid), changes={"path": body.path})
    return {"id": tid}


@router.post("/admin/sectors/{sid}/doors", status_code=201)
async def add_tool(sid: UUID, body: ToolIn, ctx: User):
    return await _save_tool(ctx, sid, body, None)


@router.put("/admin/sectors/{sid}/doors/{tid}")
async def change_tool(sid: UUID, tid: UUID, body: ToolIn, ctx: User):
    return await _save_tool(ctx, sid, body, tid)


@router.delete("/admin/sectors/{sid}/doors/{tid}")
async def drop_tool(sid: UUID, tid: UUID, ctx: User):
    await ctx.require_staff("taxonomy.edit")
    async with ctx.db.system() as db:
        if not await db.run("delete from sector_tools where id = %(t)s and sector_id = %(s)s", t=tid, s=sid):
            raise not_found("This door")
    await ctx.audit("industry.door_removed", target=("sector", sid))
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
    register_name: Short | None = None     # where a buyer can look the answer up
    register_url: Annotated[str, Field(pattern="^https?://", max_length=500)] | None = None


def _register(body: FieldIn) -> None:
    if (body.register_name is None) != (body.register_url is None):
        raise invalid("register_url", "Give both the name and the address of the official register, or neither.")


class NewField(FieldIn):
    sector_id: UUID
    key: Annotated[str, Field(pattern="^[a-z][a-z0-9_]{1,40}$")]
    kind: Literal["number", "text", "choice", "many", "yes_no"]


@router.post("/admin/sector-fields", status_code=201)
async def add_field(body: NewField, ctx: User):
    await ctx.require_staff("taxonomy.edit")
    _register(body)
    if body.kind in ("choice", "many") and not body.options:
        raise invalid("options", "Add at least one option.")
    row = await ctx.db.insert("sector_fields", **body.model_dump())
    await ctx.audit("sector.field_added", target=("sector_field", row["id"]), changes={"key": body.key})
    return row


@router.put("/admin/sector-fields/{fid}")
async def edit_field(fid: UUID, body: FieldIn, ctx: User):
    """The key and type never change, so answers already given keep their meaning."""
    await ctx.require_staff("taxonomy.edit")
    _register(body)
    f = await ctx.db.one("select kind from sector_fields where id = %(f)s", f=fid)
    if not f:
        raise not_found("This field")
    if f["kind"] in ("choice", "many") and not body.options:
        raise conflict("options", "Add at least one option.")
    await ctx.db.update("sector_fields", {"id": fid}, body.model_dump(), "id")
    await ctx.audit("sector.field_edited", target=("sector_field", fid), changes={"label": body.label, "active": body.active})
    return {"ok": True}
