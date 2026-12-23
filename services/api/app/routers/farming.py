"""Farmers sell what they grow and raise. Crops, eggs, live poultry and honey are public at once, on the farmer's own promise. Cattle, sheep, goats, pigs, meat, dairy and prepared food are public only while a person has confirmed the papers the law asks for.
Afrivexis shows the town and never the farm itself, and takes no part in the payment."""
import re
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import Field, StringConstraints

from ..context import Ctx, Public, User
from ..db import Db
from ..errors import conflict, invalid, not_found
from ..papers import FARMING, PaperIn, PaperReview
from ..scam import caution, note, warnings
from ..search import COUNTED
from .common import AFRICA, In, Page, Short, Size
from .media import public_picture, shown
from .trade import route

router = APIRouter(tags=["farming"])
desk = APIRouter(prefix="/desk/farming", tags=["farming"])
Kind = Literal["vegetables", "fruit", "grain", "nuts", "eggs", "poultry", "livestock", "meat", "dairy", "honey", "plants", "fibre", "feed", "processed"]
Unit = Literal["kg", "tonne", "bag", "crate", "box", "bunch", "tray", "dozen", "head", "litre", "bale", "each"]
Country = Annotated[str, Field(pattern="^[A-Z]{2}$")]
Amount = Annotated[Decimal, Field(gt=0, le=10**9, decimal_places=2)]
MOST = 100
# Words that only a registered system may stand behind, see the rule farm_za_claims.
CLAIM = re.compile(r"\b(?:organic(?:ally)?|free[- ]?range|grass[- ]?fed|pasture[- ]?(?:fed|raised|reared)|(?:hormone|antibiotic|gmo|pesticide|chemical)[- ]free|karoo lamb)\b", re.I)
CARD = """f.id, f.kind, f.name, left(f.description, 240) as excerpt, f.quality, f.quantity::float8 as quantity, f.unit, f.pack, f.how_often, f.available_from, f.available_until, f.town, f.region_id, (select name from country_regions where id = f.region_id) as region, f.country_code, f.handover, f.cold_store, f.several_farms, f.exports_to,
    f.price_from::float8 as price_from, f.currency, f.price_unit, f.company, f.slug, f.verification_level"""
RULES = "select code, audience, title, body, source_url, checked_on, produce from trade_rules where topic = %(topic)s and active and check_again_on >= current_date and (country_code is null or country_code = %(c)s) and (%(k)s::text is null or produce = '{}' or %(k)s = any(produce)) order by sort"


# ---------- What the public sees ----------
async def _pictures(ctx: Ctx, items: list[dict[str, Any]]) -> None:
    """The first approved picture of each harvest."""
    found: dict[UUID, dict[str, Any]] = {}
    if items and await ctx.on("media"):
        async with ctx.db.system() as db:
            found = {r["produce_id"]: r for r in await db.all("select distinct on (produce_id) produce_id, about, path from media where produce_id = any(%(i)s) and kind = 'picture' and status = 'shown' order by produce_id, sort, created_at", i=[x["id"] for x in items])}
    for x in items:
        x["picture"] = public_picture(found[x["id"]]) if x["id"] in found else None


@router.get("/farming")
async def search(ctx: Public, q: str | None = None, kind: Kind | None = None, region_id: UUID | None = None, town: str | None = None, on: Annotated[date | None, Query(description="Only what can be collected or delivered on this day.")] = None, handover: Literal["collect", "deliver"] | None = None, exports_to: Country | None = None, page: Page = 1, size: Size = 20):
    """What is ready first comes first. A check of the company is shown, but does not push a small farmer down."""
    await ctx.feature("farming")
    cond = """(%(q)s::text is null or f.search @@ websearch_to_tsquery('english', %(q)s)) and (%(k)s::text is null or f.kind = %(k)s) and (%(r)s::uuid is null or f.region_id = %(r)s) and (%(t)s::text is null or strpos(lower(f.town), lower(%(t)s)) > 0)
          and (%(d)s::date is null or %(d)s between f.available_from and f.available_until) and (%(h)s::text is null or f.handover in (%(h)s, 'both')) and (%(e)s::text is null or %(e)s = any(f.exports_to))"""
    args = {"q": q.strip()[:200] if q and q.strip() else None, "k": kind, "r": region_id, "t": town.strip()[:100] if town and town.strip() else None, "d": on, "h": handover, "e": exports_to}
    async with ctx.db.system() as db:  # reads only the public view
        total = await db.val(f"select count(*) from (select 1 from public_produce f where {cond} limit {COUNTED + 1}) x", **args)  # noqa: S608
        items = await db.all(f"select {CARD} from public_produce f where {cond} order by greatest(f.available_from, current_date), f.updated_at desc, f.id limit %(limit_)s offset %(offset_)s", **args, limit_=size, offset_=(page - 1) * size)  # noqa: S608
    await _pictures(ctx, items)
    return {"items": items, "total": min(total, COUNTED), "more": total > COUNTED, "page": page, "size": size}


@router.get("/farming/rules")
async def rules(ctx: Public, country_code: Country = "ZA", kind: Kind | None = None):
    """The rules for selling farm products, the papers we confirm, and where a farmer finds help. A rule past its check date is left out until a person reads it again."""
    await ctx.feature("farming")
    async with ctx.db.system() as db:
        papers = await db.all("select code, rule_code, produce, title, may_not_apply from farm_requirements where active and country_code = %(c)s and (%(k)s::text is null or %(k)s = any(produce)) order by sort", c=country_code, k=kind)
        texts = await db.all(RULES, topic="farming", c=country_code, k=kind)
        help_ = await db.all(RULES, topic="farm_help", c=country_code, k=kind)
    return {"country_code": country_code, "papers": papers, "rules": texts, "help": help_}


@router.get("/farming/{fid}")
async def one(fid: UUID, ctx: Public):
    await ctx.feature("farming")
    async with ctx.db.system() as db:
        f = await db.one(f"select {CARD}, f.organisation_id, f.description, f.claim_proof, f.healthy_at::date as healthy_on, f.updated_at from public_produce f where f.id = %(f)s", f=fid)  # noqa: S608
        if not f:
            raise not_found("This harvest")
        f["papers"] = await FARMING.confirmed(db, f["organisation_id"], "%(k)s = any(r.produce)", k=f["kind"])
        f["rules"] = [r for r in await db.all(RULES, topic="farming", c=f["country_code"], k=f["kind"]) if r["audience"] != "seller" and (r["code"] != "farm_za_claims" or f["claim_proof"])]
        f["trade"] = await route(db, f["country_code"], f["exports_to"]) if f["exports_to"] and await ctx.on("trade_rules") else None
        f["caution"] = await caution(db, f["organisation_id"])
        f["warnings"] = await warnings(db, f["name"], f["description"])
    f["media"] = await shown(ctx, "produce", fid)
    return f


async def farm(ctx: Ctx, db: Db, org: UUID) -> dict[str, Any] | None:
    """What a company page says about its harvests."""
    if not await ctx.on("farming"):
        return None
    items = await db.all(f"select {CARD} from public_produce f where f.organisation_id = %(o)s order by f.available_from, f.name limit 20", o=org)  # noqa: S608
    if not items:
        return None
    await _pictures(ctx, items)
    return {"produce": items, "papers": await FARMING.confirmed(db, org)}


# ---------- The farmer's own pages ----------
async def _farmer(ctx: Ctx, org: UUID, perm: str) -> str:
    """The country whose rules hold."""
    await ctx.feature("farming")
    await ctx.require(org, perm)
    o = await ctx.db.one("select country_code, international from organisations where id = %(o)s", o=org)
    assert o
    if o["international"]:
        raise conflict("abroad", "Sellers outside Africa show products only.")
    return o["country_code"]


@router.get("/organisations/{org}/farming")
async def mine(org: UUID, ctx: User):
    country = await _farmer(ctx, org, "org.read")
    docs, edit = await ctx.can(org, "docs.read"), await ctx.can(org, "company.edit")
    async with ctx.db.system() as db:
        needs = await FARMING.needs(db, org, country, docs)
        produce = await db.all("""select f.*, f.quantity::float8 as quantity, f.price_from::float8 as price_from, app.may_farm(f.organisation_id, f.kind) as open, array(select app.farm_missing(f.organisation_id, f.kind)) as missing, f.available_until < current_date as past,
            f.kind = 'livestock' and coalesce(f.healthy_at, 'epoch') < now() - interval '30 days' as ask_health, exists (select 1 from public_produce p where p.id = f.id) as live from farm_produce f where f.organisation_id = %(o)s order by f.sold_out or f.available_until < current_date, f.available_from, f.created_at""", o=org) if edit else []
        page = await db.one("select published, tagline, description, exists (select 1 from company_sectors s where s.organisation_id = c.organisation_id) as in_a_sector from company_profiles c where organisation_id = %(o)s", o=org) or {"published": False}
        # People who are looking for farm products right now. Only requests that everybody may read.
        buyers = await db.all("""select * from (
              select 'rfq' as kind, r.id, r.title, r.delivery_location as place, r.closes_at from rfqs r join organisations o on o.id = r.organisation_id and o.status = 'active' where r.visibility = 'public' and r.status = 'open' and r.closes_at > now() and r.organisation_id <> %(o)s and r.country_code = %(c)s
                and exists (select 1 from rfq_sectors x join sectors s on s.id = x.sector_id left join sectors p on p.id = s.parent_id where x.rfq_id = r.id and 'agriculture' in (s.code, p.code))
              union all select 'opportunity', o.id, o.title, null, o.closes_at from opportunities o where o.type = 'buyer_request' and o.status in ('verified_active','unverified_lead') and coalesce(o.closes_at, 'infinity') > now() and o.country_code = %(c)s
                and exists (select 1 from opportunity_sectors x join sectors s on s.id = x.sector_id left join sectors p on p.id = s.parent_id where x.opportunity_id = o.id and 'agriculture' in (s.code, p.code))) b order by closes_at nulls last limit 6""", o=org, c=country)
        help_ = await db.all(RULES, topic="farm_help", c=country, k=None)
    for f in produce:
        f.pop("search")
    kinds = {f["kind"] for f in produce}
    for n in needs:
        n["used"] = bool(kinds & set(n["produce"]))
    return {"country_code": country, "published": page["published"], "page": page if edit else None, "needs": needs, "produce": produce, "buyers": buyers, "help": help_, "can_send": await ctx.can(org, "docs.manage"), "can_edit": edit}


@router.put("/organisations/{org}/farming/papers/{code}")
async def send_paper(org: UUID, code: str, body: PaperIn, ctx: User):
    return await FARMING.send(ctx, org, await _farmer(ctx, org, "docs.manage"), code, body)


class ProduceIn(In):
    kind: Kind
    name: Short
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=5000)] | None = None
    quality: Literal["class_1", "class_2", "class_3", "lowest", "unclassified", "mixed"] | None = None
    quantity: Amount
    unit: Unit
    pack: Short | None = None
    how_often: Literal["once", "weekly", "monthly"]
    available_from: date
    available_until: date
    town: Short
    region_id: UUID | None = None
    handover: Literal["collect", "deliver", "both"]
    cold_store: bool = False
    several_farms: bool = False
    exports_to: Annotated[list[Country], Field(max_length=54)] = []
    claim_proof: Short | None = None
    price_from: Annotated[Decimal, Field(gt=0, le=10**12)] | None = None
    currency: Annotated[str, Field(pattern="^[A-Z]{3}$")] | None = None
    price_unit: Annotated[str, Field(max_length=60)] | None = None
    is_public: bool = True
    promise: bool = False     # the rules every farmer agrees to before an advert is shown
    healthy: bool = False     # the animals are healthy, and no quarantine or movement stop holds for the farm


async def _checked(ctx: Ctx, org: UUID, body: ProduceIn, fid: UUID | None) -> dict[str, Any]:
    home = await _farmer(ctx, org, "company.edit")
    today = date.today()
    if body.available_until < max(today, body.available_from):
        raise invalid("available_until", "Choose a last day that is not before the first day, and has not passed.")
    if body.available_until > today + timedelta(days=366):
        raise invalid("available_until", "Choose a day within the next year. You can add the next season later.")
    if any(c not in AFRICA for c in body.exports_to):
        raise invalid("exports_to", "Choose countries in Africa.")
    if body.region_id and not await ctx.db.val("select 1 from country_regions where id = %(r)s and country_code = %(c)s", r=body.region_id, c=home):
        raise invalid("region_id", "Choose a province from the list.")
    if body.price_from is not None and not body.currency:
        raise invalid("currency", "Choose the currency of the price.")
    said = CLAIM.search(" ".join(t for t in (body.name, body.description, body.pack) if t))
    if said and not body.claim_proof:
        raise invalid("claim_proof", f"You wrote “{said[0]}”. Name the system that stands behind this claim, or take the word out.")
    if body.is_public and not body.promise:
        raise invalid("promise", "Agree to the rules for farmers before you show this.")
    if body.is_public and body.kind == "livestock" and not body.healthy:
        raise invalid("healthy", "Say that the animals are healthy and free to move before you show this.")
    if fid is None and await ctx.db.val("select count(*) from farm_produce where organisation_id = %(o)s", o=org) >= MOST:
        raise conflict("too_many", f"You have reached the limit of {MOST} harvests. Remove an old one first.")
    now = datetime.now(UTC)
    return body.model_dump(exclude={"promise", "healthy", "exports_to"}) | {"exports_to": sorted(set(body.exports_to) - {home}), "country_code": home, "sold_out": False, "promised_at": now if body.promise else None, "promised_by": ctx.uid if body.promise else None,
                                                                          "healthy_at": now if body.healthy and body.kind == "livestock" else None}


async def _saved(ctx: Ctx, org: UUID, fid: UUID, body: ProduceIn, action: str) -> dict[str, Any]:
    await note(ctx.db, "company", org, [body.name, body.description], org=org)
    await ctx.audit(action, org=org, target=("produce", fid), changes={"public": body.is_public, "promise": body.promise, "healthy": body.healthy})
    return {"id": fid, "live": await _live(ctx, fid)}


async def _live(ctx: Ctx, fid: UUID) -> bool:
    async with ctx.db.system() as db:
        return bool(await db.val("select 1 from public_produce where id = %(f)s", f=fid))


@router.post("/organisations/{org}/farming/produce", status_code=201)
async def add(org: UUID, body: ProduceIn, ctx: User):
    row = await ctx.db.insert("farm_produce", organisation_id=org, created_by=ctx.uid, **await _checked(ctx, org, body, None))
    return await _saved(ctx, org, row["id"], body, "farming.added")


@router.put("/organisations/{org}/farming/produce/{fid}")
async def change(org: UUID, fid: UUID, body: ProduceIn, ctx: User):
    if not await ctx.db.update("farm_produce", {"id": fid, "organisation_id": org}, await _checked(ctx, org, body, fid), "id"):
        raise not_found("This harvest")
    return await _saved(ctx, org, fid, body, "farming.changed")


class LeftIn(In):
    """One tap from the field: what is left, sold out, or the animals are still healthy."""
    quantity: Amount | None = None
    sold_out: bool | None = None
    healthy: Literal[True] | None = None


@router.patch("/organisations/{org}/farming/produce/{fid}")
async def left(org: UUID, fid: UUID, body: LeftIn, ctx: User):
    await _farmer(ctx, org, "company.edit")
    f = await ctx.db.one("select kind from farm_produce where id = %(f)s and organisation_id = %(o)s", f=fid, o=org)
    if not f:
        raise not_found("This harvest")
    if body.healthy and f["kind"] != "livestock":
        raise invalid("healthy", "Only cattle, sheep, goats and pigs need this.")
    values: dict[str, Any] = {k: v for k, v in (("quantity", body.quantity), ("sold_out", body.sold_out)) if v is not None}
    if body.healthy:
        values["healthy_at"] = datetime.now(UTC)
    if values:
        await ctx.db.update("farm_produce", {"id": fid, "organisation_id": org}, values, "id")
        await ctx.audit("farming.left", org=org, target=("produce", fid), changes=body.model_dump(mode="json", exclude_none=True))
    return {"id": fid, "live": await _live(ctx, fid)}


@router.delete("/organisations/{org}/farming/produce/{fid}")
async def drop(org: UUID, fid: UUID, ctx: User):
    await _farmer(ctx, org, "company.edit")
    if not await ctx.db.run("delete from farm_produce where id = %(f)s and organisation_id = %(o)s", f=fid, o=org):
        raise not_found("This harvest")
    await ctx.audit("farming.removed", org=org, target=("produce", fid))
    return {"ok": True}


# ---------- Staff check the papers ----------
@desk.get("")
async def queue(ctx: User, status: Literal["waiting", "confirmed", "refused"] = "waiting"):
    return await FARMING.queue(ctx, status)


@desk.post("/{pid}")
async def review(pid: UUID, body: PaperReview, ctx: User):
    return await FARMING.review(ctx, pid, body)
