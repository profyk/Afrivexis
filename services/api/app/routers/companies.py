"""Company pages, the directory, private files and verification."""
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Form, Query, UploadFile
from psycopg.types.json import Jsonb
from pydantic import Field

from .. import feed_personal, files
from ..config import settings
from ..context import Ctx, Public, User
from ..errors import ApiError, conflict, forbidden, invalid, not_found
from ..jobs import refresh_level
from ..medicine import refuse_medicine
from ..notify import notify_org
from ..papers import EVERY
from ..projects import record
from ..scam import caution, note, warnings
from ..search import COUNTED
from .common import In, Long, Page, Reason, Short, Size, Text, Url, region_ok
from .extractives import extractor
from .farming import farm
from .media import shown
from .needs import shown_needs
from .products import check_product
from .sectors import clean, filters
from .showcases import gallery
from .transport import carrier

router = APIRouter(tags=["companies"])
LEVELS = [
    {"level": 0, "name": "Unverified", "means": "The page exists. Nobody at Afrivexis has checked its claims."},
    {"level": 1, "name": "Contact confirmed", "means": "An email address or phone number was confirmed."},
    {"level": 2, "name": "Registration checked", "means": "Identity and company registration details were checked against a stated source."},
    {"level": 3, "name": "Credentials checked", "means": "Named licences, certificates or documents were checked."},
    {"level": 4, "name": "Enhanced review", "means": "Independent references or further checks were completed under a written process."},
]
DISCLAIMER = "Verification shows that named checks were done on a stated date. It does not guarantee honesty, solvency, product quality, delivery, legal compliance or future performance."
CARD = "c.id, c.slug, c.name, c.kind, c.institution_type, c.institution_status, c.buys, c.supplies, c.country_code, c.city, c.region_id, c.tagline, c.company_types, c.verification_level, c.verified_on, c.international, c.ownership_labels, (select coalesce(array_agg(s.name order by s.name), '{}') from app.company_sectors x join app.sectors s on s.id = x.sector_id where x.organisation_id = c.id) as sectors"


@router.get("/companies")
async def search(ctx: Public, q: str | None = None, country: str | None = None, region_id: UUID | None = None, sector_id: UUID | None = None, company_type: str | None = None, certification: str | None = None,
                 export_market: str | None = None, min_level: int = 0, role: Literal["buys", "supplies"] | None = None, size_range: str | None = None, label: str | None = None, origin: Literal["africa", "international"] | None = None, detail: Annotated[list[str] | None, Query()] = None, page: Page = 1, size: Size = 20):
    await ctx.feature("companies")
    extra, params = await filters(ctx.db, detail or [])
    async with ctx.db.system() as db:  # reads only the public view and public child rows
        cond = f"""(%(q)s::text is null or c.id in (select organisation_id from app.company_profiles where search @@ websearch_to_tsquery('english', %(q)s) union select id from app.organisations where name ilike '%%' || %(q)s || '%%'))
              and (%(country)s::text is null or c.country_code = %(country)s or %(country)s = any(c.operating_countries)) and (%(region)s::uuid is null or c.region_id = %(region)s)
              and (%(sector)s::uuid is null or exists (select 1 from app.company_sectors x join app.sectors s on s.id = x.sector_id where x.organisation_id = c.id and %(sector)s in (s.id, s.parent_id)))
              and (%(ct)s::text is null or %(ct)s = any(c.company_types)) and (%(em)s::text is null or %(em)s = any(c.export_markets)) and c.verification_level >= %(lvl)s and (%(origin)s::text is null or c.international = (%(origin)s = 'international'))
              and (%(role)s::text is null or (%(role)s = 'buys' and c.buys) or (%(role)s = 'supplies' and c.supplies)) and (%(sz)s::text is null or c.size_range = %(sz)s) and (%(lb)s::text is null or %(lb)s = any(c.ownership_labels))
              and (%(cert)s::text is null or exists (select 1 from app.company_certifications x where x.organisation_id = c.id and x.is_public and x.name ilike '%%' || %(cert)s || '%%' and (x.valid_until is null or x.valid_until >= current_date))) {extra}"""  # noqa: S608
        params |= {"q": q.strip()[:200] if q and q.strip() else None, "country": country, "region": region_id, "sector": sector_id, "ct": company_type, "em": export_market, "lvl": min_level, "role": role, "sz": size_range, "lb": label, "cert": certification, "origin": origin}
        total = await db.val(f"select count(*) from (select 1 from app.public_companies c where {cond} limit {COUNTED + 1}) x", **params)  # noqa: S608
        start = (page - 1) * size
        items = [] if start >= min(total, COUNTED) else await db.all(f"select {CARD}, c.sector_details from app.public_companies c where {cond} order by c.international, c.verification_level desc, c.name, c.id limit %(limit_)s offset %(offset_)s", limit_=size, offset_=start, **params)  # noqa: S608
    return {"items": items, "total": min(total, COUNTED), "more": total > COUNTED, "page": page, "size": size}


@router.get("/verification/levels")
async def levels():
    return {"levels": LEVELS, "disclaimer": DISCLAIMER}


async def _public_checks(db: Any, org: UUID) -> list[dict[str, Any]]:
    return await db.all(
        """select c.level, v.check_type, v.what_was_checked, v.method, v.result, v.checked_at::date as checked_on, c.expires_on from app.verification_checks v join app.verification_cases c on c.id = v.case_id
           where c.organisation_id = %(o)s and c.status = 'approved' and v.result = 'confirmed' order by c.level, v.checked_at""", o=org)


@router.get("/companies/{slug}")
async def company(slug: str, ctx: Public):
    await ctx.feature("companies")
    async with ctx.db.system() as db:
        c = await db.one("select * from app.public_companies where slug = %(s)s or id::text = %(s)s", s=slug)
        if not c:
            raise not_found("This company")
        o = c["id"]
        c["sectors"] = await db.all("select s.id, s.name from company_sectors x join sectors s on s.id = x.sector_id where x.organisation_id = %(o)s order by s.name", o=o)
        c["sector_cautions"] = await db.all("select distinct coalesce(p.name, s.name) as name, coalesce(s.caution, p.caution) as text from company_sectors x join sectors s on s.id = x.sector_id left join sectors p on p.id = s.parent_id where x.organisation_id = %(o)s and coalesce(s.caution, p.caution) is not null", o=o)
        c["offerings"] = await db.all("select id, kind, name, category, description, condition, price_from::float8 as price_from, currency, price_unit from company_offerings where organisation_id = %(o)s and is_public and (review_status = 'approved' or (review_status = 'not_needed' and not %(abroad)s)) order by kind, name", o=o, abroad=c["international"])
        c["certifications"] = await db.all("select name, issuer, valid_until, checked_on, valid_until < current_date as expired from company_certifications where organisation_id = %(o)s and is_public order by name", o=o)
        c["references"] = await db.all("select project, client_name, year, description from company_references where organisation_id = %(o)s and is_public and client_permission order by year desc nulls last", o=o)
        c["media"] = await shown(ctx, "company", o)
        for f in c["offerings"]:
            f["media"] = []
        by = {f["id"]: f["media"] for f in c["offerings"]}
        for m in await shown(ctx, "products", o):
            if m["offering_id"] in by:
                by[m["offering_id"]].append(m)
        c["stories"] = await db.all("select slug, kind, title, summary, promotes, published_at from stories where organisation_id = %(o)s and status = 'live' order by published_at desc limit 6", o=o) if await ctx.on("stories") else []
        c["record"] = await record(db, o) if await ctx.on("projects") else None
        c["checks"] = await _public_checks(db, o)
        c["transport"] = await carrier(ctx, db, o, "logistics" in c["company_types"])
        c["extractives"] = await extractor(ctx, db, o, c["company_types"])
        c["farming"] = await farm(ctx, db, o)
        c["level"] = LEVELS[c["verification_level"]]
        c["disclaimer"] = DISCLAIMER
        c["caution"] = await caution(db, o)
        c["warnings"] = await warnings(db, c["tagline"], c["description"])
        if ctx.maybe_user:
            c["following"] = bool(await db.val("select 1 from follows where user_id = %(u)s and organisation_id = %(o)s", u=ctx.uid, o=o))
    c["showcases"] = await gallery(ctx, o)
    c["needs"] = await shown_needs(ctx, o)
    return c


@router.put("/companies/{org}/follow")
async def follow(org: UUID, ctx: User):
    async with ctx.db.system() as db:
        if not await db.val("select 1 from public_companies where id = %(o)s", o=org):
            raise not_found("This company")
    if await ctx.db.run("insert into follows values (%(u)s, %(o)s) on conflict do nothing", u=ctx.uid, o=org):
        await feed_personal.did(ctx.db, ctx.uid, "merchant", org, "followed")
    return {"ok": True}


@router.delete("/companies/{org}/follow")
async def unfollow(org: UUID, ctx: User):
    if await ctx.db.run("delete from follows where user_id = %(u)s and organisation_id = %(o)s", u=ctx.uid, o=org):
        await feed_personal.did(ctx.db, ctx.uid, "merchant", org, "unfollowed")
    return {"ok": True}


# ---------- Editing your own page ----------
FIELDS = Literal["website", "size_range", "registration_number", "public_email", "public_phone", "address", "ownership_labels"]
TYPES = Literal["manufacturer", "wholesaler", "distributor", "retailer", "importer", "exporter", "producer", "cooperative", "contractor", "professional_services", "logistics", "technology", "consultant", "support_organisation", "investor", "training_provider", "mining", "oil_gas"]


class CompanyIn(In):
    tagline: str | None = None
    description: Long | None = None
    company_types: list[TYPES] | None = None
    website: Url | None = None
    public_email: str | None = None
    public_phone: str | None = None
    address: str | None = None
    city: str | None = None
    region_id: UUID | None = None
    size_range: Literal["1", "2-9", "10-49", "50-249", "250+"] | None = None
    founded_year: int | None = None
    capacity: str | None = None
    minimum_order: str | None = None
    export_experience: str | None = None
    languages: list[Short] | None = None
    operating_countries: list[Short] | None = None
    export_markets: list[Short] | None = None
    ownership_labels: list[Literal["women_owned", "youth_owned", "township", "rural", "cooperative", "disability_owned"]] | None = None
    visibility: dict[FIELDS, bool] | None = None
    sectors: list[UUID] | None = None
    sector_details: dict[str, Any] | None = None


def completeness(c: dict[str, Any]) -> dict[str, Any]:
    wants = [("tagline", "Add a one-line summary"), ("description", "Describe your business"), ("sectors", "Choose your sectors"), ("offerings", "Add a product or service"), ("company_types", "Say what kind of company you are"), ("city", "Add your city"), ("capacity", "Say how much you can supply"), ("certifications", "Add certificates you hold")]
    missing = [t for k, t in wants if not c.get(k)]
    return {"percent": round(100 * (len(wants) - len(missing)) / len(wants)), "next": missing}


@router.get("/organisations/{org}/company")
async def own(org: UUID, ctx: User):
    await ctx.require(org, "org.read")
    db = ctx.db
    c = await db.one("select c.*, o.name, o.kind, o.country_code, o.international, o.verification_level, o.verification_expires_on from company_profiles c join organisations o on o.id = c.organisation_id where c.organisation_id = %(o)s", o=org)
    assert c
    c["sectors"] = [r["sector_id"] for r in await db.all("select sector_id from company_sectors where organisation_id = %(o)s", o=org)]
    c["offerings"] = await db.all("select id, kind, name, category, description, is_public, sector_id, condition, made_in, origin_proof, price_from::float8 as price_from, currency, price_unit, minimum_order, lead_time_days, delivers_to, delivery_terms, hs_code, warranty, after_sales, lawful, review_status, review_note from company_offerings where organisation_id = %(o)s order by kind, name", o=org)
    c["certifications"] = await db.all("select id, name, issuer, number, valid_until, is_public, checked_on, file_id from company_certifications where organisation_id = %(o)s order by name", o=org)
    c["references"] = await db.all("select id, project, client_name, year, description, client_permission, is_public from company_references where organisation_id = %(o)s order by year desc nulls last", o=org)
    c["completeness"] = completeness(c)
    return c


@router.patch("/organisations/{org}/company")
async def edit(org: UUID, body: CompanyIn, ctx: User):
    await ctx.require(org, "company.edit")
    vals = body.given("sectors", "sector_details")
    for k in ("company_types", "languages", "operating_countries", "export_markets", "ownership_labels", "visibility"):
        if k in vals and vals[k] is None:
            vals.pop(k)
    old = await ctx.db.one("select c.*, o.country_code from company_profiles c join organisations o on o.id = c.organisation_id where c.organisation_id = %(o)s", o=org)
    assert old
    await region_ok(ctx.db, old["country_code"], body.region_id)
    if "visibility" in vals:
        vals["visibility"] = {**old["visibility"], **vals["visibility"]}
    if vals:
        await ctx.db.update("company_profiles", {"organisation_id": org}, vals, "slug")
    if body.sectors is not None:
        await ctx.db.run("delete from company_sectors where organisation_id = %(o)s", o=org)
        await ctx.db.run("insert into company_sectors select %(o)s, id from sectors where id = any(%(s)s)", o=org, s=body.sectors)
    if body.sector_details is not None:
        await ctx.db.update("company_profiles", {"organisation_id": org}, {"sector_details": Jsonb(await clean(ctx.db, org, body.sector_details))}, "slug")
    await note(ctx.db, "company", org, [body.tagline, body.description], org=org)
    await ctx.audit("company.edited", org=org, changes={"fields": sorted(body.model_fields_set)})
    return await own(org, ctx)


class PublishIn(In):
    published: bool


@router.post("/organisations/{org}/company/publish")
async def publish(org: UUID, body: PublishIn, ctx: User):
    await ctx.require(org, "company.edit")
    c = await own(org, ctx)
    if body.published and not (c["tagline"] and c["description"] and c["sectors"]):
        raise conflict("not_ready", "Add a summary, a description and at least one sector before publishing.")
    if body.published and c["international"]:
        async with ctx.db.system() as db:
            if not await db.val("select app.may_sell_here(%(o)s)", o=org):
                raise conflict("not_ready", "Your page opens after your company check is approved and your plan has started. You can prepare everything now.")
    await ctx.db.update("company_profiles", {"organisation_id": org}, {"published": body.published}, "slug")
    await ctx.audit("company.published" if body.published else "company.hidden", org=org)
    if body.published and c["verification_level"] == 0 and (c["public_email"] or "").lower() == ctx.user["email"].lower():
        # The person confirmed this same address when they signed up, so level 1 is recorded with that evidence.
        async with ctx.db.system() as db:
            case = await db.insert("verification_cases", organisation_id=org, level=1, status="approved", requested_by=ctx.uid, reason_code="evidence_sufficient", decided_at=datetime.now(UTC), expires_on=date.today() + timedelta(days=365))
            await db.insert("verification_checks", case_id=case["id"], check_type="email", what_was_checked="Company contact email", method="Confirmed by a link sent to the address", result="confirmed")
            await refresh_level(db, org)
    return {"published": body.published, "slug": c["slug"]}


class OfferingIn(In):
    kind: Literal["product", "service", "capability"] = "product"
    name: Short
    category: Annotated[str, Field(max_length=200)] | None = None
    description: Annotated[str, Field(max_length=5000)] | None = None
    is_public: bool = True
    sector_id: UUID | None = None
    condition: Literal["new", "refurbished", "used"] | None = None
    made_in: Annotated[str, Field(pattern="^[A-Z]{2}$")] | None = None
    price_from: Annotated[Decimal, Field(gt=0, le=10**12)] | None = None
    currency: Annotated[str, Field(pattern="^[A-Z]{3}$")] | None = None
    price_unit: Annotated[str, Field(max_length=60)] | None = None
    minimum_order: Annotated[str, Field(max_length=200)] | None = None
    lead_time_days: Annotated[int, Field(ge=0, le=3650)] | None = None
    delivers_to: Annotated[list[str], Field(max_length=54)] = []
    delivery_terms: Literal["EXW", "FCA", "FAS", "FOB", "CFR", "CIF", "CPT", "CIP", "DAP", "DPU", "DDP"] | None = None
    hs_code: Annotated[str, Field(pattern="^[0-9]{6,10}$")] | None = None
    warranty: Annotated[str, Field(max_length=500)] | None = None
    after_sales: Annotated[str, Field(max_length=1000)] | None = None
    lawful: bool = False
    origin_proof: Annotated[list[str], Field(max_length=10)] = []


class CertIn(In):
    name: Short
    issuer: str | None = None
    number: str | None = None
    valid_until: date | None = None
    is_public: bool = True
    file_id: UUID | None = None


class ReferenceIn(In):
    project: Short
    client_name: str | None = None
    year: int | None = None
    description: str | None = None
    client_permission: bool = False
    is_public: bool = False


def _child(path: str, table: str, model: type[In]) -> None:
    async def add(org: UUID, body: In, ctx: User):
        await ctx.require(org, "company.edit")
        if getattr(body, "is_public", False) and not getattr(body, "client_permission", True):
            raise invalid("client_permission", "Confirm the client agreed before showing a reference.")
        await _own_file(ctx, org, getattr(body, "file_id", None))
        if (await ctx.db.val(f"select count(*) from {table} where organisation_id = %(o)s", o=org)) >= 200:  # noqa: S608
            raise conflict("too_many", "You have reached the limit of 200 entries.")
        if isinstance(body, OfferingIn):
            refuse_medicine(body.name, body.category, body.description)
            await check_product(ctx, org, body)
        return await ctx.db.insert(table, organisation_id=org, **body.model_dump())

    async def change(org: UUID, iid: UUID, body: In, ctx: User):
        await ctx.require(org, "company.edit")
        if getattr(body, "is_public", False) and not getattr(body, "client_permission", True):
            raise invalid("client_permission", "Confirm the client agreed before showing a reference.")
        await _own_file(ctx, org, getattr(body, "file_id", None))
        if isinstance(body, OfferingIn):
            refuse_medicine(body.name, body.category, body.description)
            await check_product(ctx, org, body, iid)
        if table == "company_certifications":  # an edited certificate loses its earlier check
            async with ctx.db.system() as db:
                await db.run("update company_certifications set checked_on = null where id = %(i)s and organisation_id = %(o)s", i=iid, o=org)
        if not await ctx.db.update(table, {"id": iid, "organisation_id": org}, body.model_dump(), "id"):
            raise not_found("This entry")
        return {"ok": True}

    async def drop(org: UUID, iid: UUID, ctx: User):
        await ctx.require(org, "company.edit")
        if not await ctx.db.run(f"delete from {table} where id = %(i)s and organisation_id = %(o)s", i=iid, o=org):  # noqa: S608
            raise not_found("This entry")
        return {"ok": True}

    add.__annotations__["body"] = change.__annotations__["body"] = model
    router.add_api_route(f"/organisations/{{org}}/{path}", add, methods=["POST"], status_code=201, name=f"add_{path}")
    router.add_api_route(f"/organisations/{{org}}/{path}/{{iid}}", change, methods=["PUT"], name=f"change_{path}")
    router.add_api_route(f"/organisations/{{org}}/{path}/{{iid}}", drop, methods=["DELETE"], name=f"drop_{path}")


async def _own_file(ctx: Ctx, org: UUID, fid: UUID | None) -> None:
    if fid and not await ctx.db.val("select 1 from files where id = %(f)s and organisation_id = %(o)s", f=fid, o=org):
        raise not_found("This file")


_child("offerings", "company_offerings", OfferingIn)
_child("certifications", "company_certifications", CertIn)
_child("references", "company_references", ReferenceIn)


# ---------- Files ----------
PURPOSE_PERM = {"logo": "company.edit", "company_document": "docs.manage", "verification": "docs.manage", "quotation": "quote.manage", "rfq": "rfq.manage", "pitch_deck": "investment.manage"}


@router.post("/organisations/{org}/files", status_code=201)
async def upload(org: UUID, ctx: User, file: UploadFile, purpose: Literal["logo", "company_document", "verification", "quotation", "rfq", "pitch_deck"] = Form()):
    await ctx.require(org, PURPOSE_PERM[purpose])
    if not settings().uploads_enabled:
        raise ApiError(503, "uploads_off", "File uploads are not switched on yet.")
    await ctx.limit("upload", 60, 3600)
    data = await file.read(settings().max_upload_mb * 1024 * 1024 + 1)
    name, mime = files.check_type(file.filename or "file", data, images_only=purpose == "logo")
    if purpose == "pitch_deck" and mime != "application/pdf":
        raise invalid("file", "Save your pitch deck as a PDF first. Then it looks the same for everyone.")
    async with ctx.db.away():
        await files.scan(data)
        path, sha = await files.store(data, mime, f"org/{org}/{purpose}")
    async with ctx.db.system() as db:
        row = await db.insert("files", "id, filename, mime, size_bytes, created_at", organisation_id=org, uploaded_by=ctx.uid, purpose=purpose, path=path, filename=name, mime=mime, size_bytes=len(data), sha256=sha, scanned_at=datetime.now(UTC), is_public=purpose == "logo")
        if purpose == "logo":
            await db.run("update company_profiles set logo_file_id = %(f)s where organisation_id = %(o)s", f=row["id"], o=org)
    await ctx.audit("file.uploaded", org=org, target=("file", row["id"]), changes={"purpose": purpose})
    return row


@router.get("/organisations/{org}/files")
async def list_files(org: UUID, ctx: User):
    await ctx.require(org, "docs.read")
    return await ctx.db.all("select id, purpose, filename, mime, size_bytes, created_at from files where organisation_id = %(o)s order by created_at desc", o=org)


@router.get("/files/{fid}")
async def open_file(fid: UUID, ctx: Public):
    """Row-level security decides who sees the row; the link lasts one minute."""
    f = await ctx.db.one("select * from files where id = %(f)s", f=fid)
    if not f:
        raise not_found("This file")
    if not f["is_public"]:
        await ctx.audit("file.opened", org=f["organisation_id"], target=("file", fid))
    async with ctx.db.away():
        return {"url": await files.link(f, 3600 if f["is_public"] else 60)}


@router.delete("/organisations/{org}/files/{fid}")
async def drop_file(org: UUID, fid: UUID, ctx: User):
    await ctx.require(org, "docs.manage")
    async with ctx.db.system() as db:
        if await db.val("select 1 from quotation_files q join quotations x on x.id = q.quotation_id where q.file_id = %(f)s and x.status <> 'draft'", f=fid):
            raise conflict("in_use", "This file is part of a quotation you sent.")
        if await db.val("select 1 from verification_files v join verification_cases c on c.id = v.case_id where v.file_id = %(f)s and c.status in ('submitted','in_review','info_requested')", f=fid):
            raise conflict("in_use", "This file is part of an open verification request.")
        for p in EVERY:
            if await db.val(f"select 1 from {p.table} where file_id = %(f)s and status = 'waiting'", f=fid):  # noqa: S608
                raise conflict("in_use", f"This file belongs to a {p.name} paper we are checking.")
        row = await db.one("delete from files where id = %(f)s and organisation_id = %(o)s returning path", f=fid, o=org)
    if not row:
        raise not_found("This file")
    await files.remove([row["path"]])
    await ctx.audit("file.deleted", org=org, target=("file", fid))
    return {"ok": True}


# ---------- Verification: the organisation's side ----------
class VerifyIn(In):
    level: Literal[1, 2, 3, 4]
    statement: Text
    file_ids: list[UUID] = []
    appeal_of: UUID | None = None


@router.get("/organisations/{org}/verification")
async def cases(org: UUID, ctx: User):
    await ctx.require(org, "org.read")
    async with ctx.db.system() as db:
        checks = await _public_checks(db, org)
    can = await ctx.can(org, "docs.manage")
    return {"levels": LEVELS, "disclaimer": DISCLAIMER, "checks": checks, "can_request": can,
            "cases": await ctx.db.all("select id, level, status, statement, response, reason_code, decision_note, decided_at, expires_on, appeal_of, created_at from verification_cases where organisation_id = %(o)s order by created_at desc", o=org) if can else []}


@router.post("/organisations/{org}/verification", status_code=201)
async def request(org: UUID, body: VerifyIn, ctx: User):
    await ctx.require(org, "docs.manage")
    for f in body.file_ids:
        await _own_file(ctx, org, f)
    async with ctx.db.system() as db:
        kind = await db.val("select kind from organisations where id = %(o)s", o=org)
        if body.level > 2 and await db.val("select o.international and o.verification_level < 2 from organisations o where o.id = %(o)s", o=org):
            raise conflict("level_2_first", "Ask for level 2 first. It checks the company itself.")
        if kind in ("individual", "informal") and body.level == 2:
            raise conflict("informal", "Level 2 checks a company registration. Without a registration you can ask for level 1 or 3.")
        if await db.val("select 1 from verification_cases where organisation_id = %(o)s and status in ('submitted','in_review','info_requested')", o=org):
            raise conflict("already_open", "You already have an open request.")
        if body.appeal_of and not await db.val("select 1 from verification_cases where id = %(a)s and organisation_id = %(o)s and status = 'rejected'", a=body.appeal_of, o=org):
            raise not_found("The decision you are appealing")
        row = await db.insert("verification_cases", organisation_id=org, level=body.level, statement=body.statement, requested_by=ctx.uid, appeal_of=body.appeal_of)
        for f in set(body.file_ids):
            await db.run("insert into verification_files values (%(c)s, %(f)s)", c=row["id"], f=f)
    await ctx.audit("verification.requested", org=org, target=("verification", row["id"]), changes={"level": body.level})
    return row


class RespondIn(In):
    response: Text
    file_ids: list[UUID] = []


@router.post("/organisations/{org}/verification/{cid}/respond")
async def respond(org: UUID, cid: UUID, body: RespondIn, ctx: User):
    await ctx.require(org, "docs.manage")
    for f in body.file_ids:
        await _own_file(ctx, org, f)
    async with ctx.db.system() as db:
        if not await db.run("update verification_cases set status = 'in_review', response = %(r)s where id = %(c)s and organisation_id = %(o)s and status = 'info_requested'", r=body.response, c=cid, o=org):
            raise conflict("not_waiting", "This request is not waiting for more information.")
        for f in set(body.file_ids):
            await db.run("insert into verification_files values (%(c)s, %(f)s) on conflict do nothing", c=cid, f=f)
    await ctx.audit("verification.responded", org=org, target=("verification", cid))
    return {"ok": True}


# ---------- Verification: the reviewer's side ----------
staff = APIRouter(prefix="/research/verification", tags=["research desk"])


@staff.get("")
async def queue(ctx: User, status: str | None = None):
    await ctx.require_staff("verify.decide")
    async with ctx.db.system() as db:  # reviewers see the names of organisations that asked, not every organisation
        return await db.all(
            """select c.id, c.level, c.status, c.created_at, c.appeal_of is not null as is_appeal, c.assigned_to, c.assigned_to = %(u)s as mine, p.display_name as assignee, o.id as organisation_id, o.name, o.kind, o.country_code, o.registration_number
           from verification_cases c join lateral (select id, name, kind, country_code, registration_number from organisations where id = c.organisation_id) o on true left join people p on p.id = c.assigned_to
           where app.staff_in('verify.decide', o.country_code) and ((%(s)s::text is null and c.status in ('submitted','in_review','info_requested')) or c.status = %(s)s) order by c.created_at""", u=ctx.uid, s=status)


@staff.post("/{cid}/take")
async def take(cid: UUID, ctx: User):
    await ctx.require_staff("verify.decide")
    c = await ctx.db.one("select * from verification_cases where id = %(c)s", c=cid)
    if not c:
        raise not_found("This request")
    async with ctx.db.system() as db:
        if await db.val("select 1 from organisation_members where organisation_id = %(o)s and user_id = %(u)s", o=c["organisation_id"], u=ctx.uid):
            raise forbidden("You are linked to this organisation, so someone else must review it.")
        if c["appeal_of"] and await db.val("select 1 from verification_cases where id = %(a)s and decided_by = %(u)s", a=c["appeal_of"], u=ctx.uid):
            raise forbidden("A different reviewer must handle an appeal of your decision.")
        await db.run("update verification_cases set assigned_to = %(u)s, status = case when status = 'submitted' then 'in_review' else status end where id = %(c)s", u=ctx.uid, c=cid)
    await ctx.audit("verification.assigned", org=c["organisation_id"], target=("verification", cid))
    return {"ok": True}


@staff.get("/{cid}")
async def one(cid: UUID, ctx: User):
    await ctx.require_staff("verify.decide")
    async with ctx.db.system() as db:
        c = await db.one("select c.*, o.name, o.kind, o.country_code, o.international, o.registration_number, o.official_url from verification_cases c join organisations o on o.id = c.organisation_id where c.id = %(c)s and app.staff_in('verify.decide', o.country_code)", c=cid)
    if not c:
        raise not_found("This request")
    c["checks"] = await ctx.db.all("select * from verification_checks where case_id = %(c)s order by checked_at", c=cid)
    mine = c["assigned_to"] == ctx.uid
    c["files"] = await ctx.db.all("select f.id, f.filename, f.mime, f.created_at from verification_files v join files f on f.id = v.file_id where v.case_id = %(c)s", c=cid) if mine else []
    c["mine"] = mine
    return c


class CheckIn(In):
    check_type: Literal["email", "phone", "identity", "company_register", "tax", "licence", "certificate", "reference", "address", "sanctions", "other"]
    what_was_checked: Short
    method: Short
    result: Literal["confirmed", "not_confirmed"]
    evidence_note: Reason
    certification_id: UUID | None = None


async def _mine(ctx: Ctx, cid: UUID) -> dict[str, Any]:
    await ctx.require_staff("verify.decide")
    c = await ctx.db.one("select * from verification_cases where id = %(c)s", c=cid)
    if not c or c["assigned_to"] != ctx.uid:
        raise not_found("A case assigned to you")
    if c["status"] not in ("in_review", "info_requested"):
        raise conflict("decided", "This case is already decided.")
    return c


@staff.post("/{cid}/checks", status_code=201)
async def add_check(cid: UUID, body: CheckIn, ctx: User):
    c = await _mine(ctx, cid)
    async with ctx.db.system() as db:
        row = await db.insert("verification_checks", case_id=cid, checked_by=ctx.uid, **body.model_dump(exclude={"certification_id"}))
        if body.certification_id and body.result == "confirmed":
            await db.run("update company_certifications set checked_on = current_date where id = %(i)s and organisation_id = %(o)s", i=body.certification_id, o=c["organisation_id"])
    await ctx.audit("verification.check", org=c["organisation_id"], target=("verification", cid), changes={"check": body.what_was_checked, "result": body.result})
    return row


NEEDED = {1: {"email", "phone"}, 2: {"identity", "company_register"}, 3: {"licence", "certificate"}, 4: {"reference"}}
ABROAD = {"company_register", "identity", "address", "sanctions"}  # a seller outside Africa needs every one of these for level 2


class DecideIn(In):
    decision: Literal["approved", "rejected", "info_requested"]
    reason_code: Literal["evidence_sufficient", "document_unclear", "details_mismatch", "not_found_in_register", "expired_document", "insufficient_evidence", "suspected_fraud", "other"]
    note: Reason
    valid_days: int = 365


@staff.post("/{cid}/decide")
async def decide(cid: UUID, body: DecideIn, ctx: User):
    c = await _mine(ctx, cid)
    org = c["organisation_id"]
    async with ctx.db.system() as db:
        if body.decision == "approved":
            kinds = {r["check_type"] for r in await db.all("select check_type from verification_checks where case_id = %(c)s and result = 'confirmed'", c=cid)}
            if not kinds & NEEDED[c["level"]]:
                raise conflict("checks_missing", f"Record at least one confirmed check of this kind first: {', '.join(sorted(NEEDED[c['level']]))}.")
            abroad = await db.val("select international from organisations where id = %(o)s", o=org)
            if abroad and c["level"] == 2 and (left := ABROAD - kinds):
                raise conflict("checks_missing", f"A seller outside Africa needs all of these confirmed first. Still missing: {', '.join(x.replace('_', ' ') for x in sorted(left))}.")
            if abroad and body.valid_days > 365:
                raise invalid("valid_days", "A seller outside Africa is checked again every year. Choose 365 days or fewer.")
            if not 1 <= body.valid_days <= 730:
                raise invalid("valid_days", "Choose between 1 and 730 days.")
        done = body.decision != "info_requested"
        await db.run("update verification_cases set status = %(s)s, reason_code = %(r)s, decision_note = %(n)s, decided_by = %(u)s, decided_at = %(t)s, expires_on = %(e)s where id = %(c)s",
                     s=body.decision, r=body.reason_code, n=body.note, u=ctx.uid if done else None, t=datetime.now(UTC) if done else None, e=date.today() + timedelta(days=body.valid_days) if body.decision == "approved" else None, c=cid)
        await refresh_level(db, org)
    await ctx.audit(f"verification.{body.decision}", org=org, target=("verification", cid), changes={"level": c["level"], "reason": body.reason_code}, reason=body.note)
    text = {"approved": f"Level {c['level']} verification approved", "rejected": "Your verification request was not approved", "info_requested": "We need more information to verify you"}[body.decision]
    await notify_org(ctx.db, org, "docs.manage", "verification", text, body.note, f"/orgs/{org}/verification")
    return {"ok": True}
