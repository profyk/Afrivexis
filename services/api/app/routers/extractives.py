"""Mining, and oil and gas. An advert is public only while a person has confirmed every paper the law asks for on that work, and has looked at the advert itself.
Frauds with fuel, gold and mining rights are common here, so forbidden.py also refuses some offers outright."""
from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import Field, StringConstraints

from ..context import Ctx, Public, User
from ..db import Db
from ..errors import conflict, invalid, not_found
from ..forbidden import refuse
from ..notify import notify_org
from ..papers import EXTRACTIVES, PaperIn, PaperReview
from ..scam import caution, note, warnings
from ..search import COUNTED
from .common import In, Page, Reason, Short, Size
from .stories import _outsider

router = APIRouter(tags=["mining, oil and gas"])
desk = APIRouter(prefix="/desk/extractives", tags=["mining, oil and gas"])
MINERALS = ("coal", "chrome", "manganese", "iron_ore", "limestone", "sand_stone", "dimension_stone", "clay", "salt", "gypsum", "phosphate", "fluorspar", "other_mineral")
# What each kind of work may offer. An empty list means that the words of the advert say it.
OFFERS: dict[str, tuple[str, ...]] = {
    "own_minerals": MINERALS, "traded_minerals": MINERALS,
    "mining_services": ("exploration_drilling", "surveying", "contract_mining", "crushing_screening", "washing_processing", "laboratory", "maintenance", "rehabilitation", "safety_training", "site_services"),
    "blasting": (), "mine_equipment": ("machines", "spare_parts", "protective_wear", "pumps_pipes", "electrical", "tools_consumables"), "precious_work": ("refining", "jewellery_making", "diamond_cutting", "assaying"),
    "fuel_bulk": ("petrol", "diesel", "paraffin", "fuel_oil"), "fuel_station": ("petrol", "diesel", "paraffin", "lpg"), "lpg": ("lpg",), "gas_installing": (), "fuel_storage": ("petrol", "diesel", "paraffin", "fuel_oil", "lpg", "crude"),
    "oil_gas_services": ("tank_building", "tank_cleaning", "depot_maintenance", "pipeline_work", "inspection_testing", "clean_up", "offshore_support", "laboratory", "safety_training"),
}
GOODS = ("own_minerals", "traded_minerals", "fuel_bulk", "lpg")   # sold by weight or volume, so the buyer needs to know how it gets there
Activity = Literal["own_minerals", "traded_minerals", "mining_services", "blasting", "mine_equipment", "precious_work", "fuel_bulk", "fuel_station", "lpg", "gas_installing", "fuel_storage", "oil_gas_services"]
MOST = 100
CARD = """a.id, a.activity, a.field, a.title, left(a.description, 240) as excerpt, a.offers, a.place, a.region_id, a.grade, a.monthly_volume::float8 as monthly_volume, a.volume_unit, a.delivery, a.price_from::float8 as price_from, a.currency, a.price_unit, a.company, a.slug, a.verification_level"""


# ---------- What the public sees ----------
@router.get("/extractives")
async def search(ctx: Public, q: str | None = None, field: Literal["mining", "oil_gas"] | None = None, activity: Activity | None = None, offers: Annotated[str | None, Query(max_length=40)] = None, region_id: UUID | None = None, page: Page = 1, size: Size = 20):
    await ctx.feature("extractives")
    cond = """(%(q)s::text is null or a.search @@ websearch_to_tsquery('english', %(q)s)) and (%(f)s::text is null or a.field = %(f)s) and (%(a)s::text is null or a.activity = %(a)s)
          and (%(g)s::text is null or %(g)s = any(a.offers)) and (%(r)s::uuid is null or a.region_id = %(r)s)"""
    args = {"q": q.strip()[:200] if q and q.strip() else None, "f": field, "a": activity, "g": offers, "r": region_id}
    async with ctx.db.system() as db:  # reads only the public view
        total = await db.val(f"select count(*) from (select 1 from public_extractives a where {cond} limit {COUNTED + 1}) x", **args)  # noqa: S608
        items = await db.all(f"select {CARD} from public_extractives a where {cond} order by a.verification_level desc, a.updated_at desc, a.id limit %(limit_)s offset %(offset_)s", **args, limit_=size, offset_=(page - 1) * size)  # noqa: S608
    return {"items": items, "total": min(total, COUNTED), "more": total > COUNTED, "page": page, "size": size}


@router.get("/extractives/rules")
async def rules(ctx: Public, country_code: Annotated[str, Query(pattern="^[A-Z]{2}$")] = "ZA"):
    """The papers for each kind of work with the rule behind them, how to become a supplier, and the common frauds. A text past its check date is left out until a person reads it again."""
    await ctx.feature("extractives")
    async with ctx.db.system() as db:
        needs = await db.all("select code, rule_code, activities, title, may_not_apply from extractives_requirements where active and country_code = %(c)s order by sort", c=country_code)
        texts = await db.all("select code, topic, title, body, source_url, checked_on, check_again_on from trade_rules where topic in ('extractives', 'extractives_help', 'extractives_fraud') and active and check_again_on >= current_date and (country_code is null or country_code = %(c)s) order by sort", c=country_code)
    of = {t: [r for r in texts if r["topic"] == t] for t in ("extractives", "extractives_help", "extractives_fraud")}
    return {"country_code": country_code, "papers": needs, "rules": of["extractives"], "supply": of["extractives_help"], "frauds": of["extractives_fraud"]}


@router.get("/extractives/{aid}")
async def one(aid: UUID, ctx: Public):
    await ctx.feature("extractives")
    async with ctx.db.system() as db:
        a = await db.one("select a.*, a.monthly_volume::float8 as monthly_volume, a.price_from::float8 as price_from, a.reviewed_at::date as looked_at_on, g.name as region from public_extractives a left join country_regions g on g.id = a.region_id where a.id = %(a)s", a=aid)
        if not a:
            raise not_found("This advert")
        a.pop("search")
        a["papers"] = await EXTRACTIVES.confirmed(db, a["organisation_id"], "%(work)s = any(r.activities)", work=a["activity"])
        a["caution"] = await caution(db, a["organisation_id"])
        a["warnings"] = await warnings(db, a["title"], a["description"])
    return a


async def extractor(ctx: Ctx, db: Db, org: UUID, types: list[str]) -> dict[str, Any] | None:
    """What a company page says. A mining, oil or gas company without confirmed papers says so."""
    if not await ctx.on("extractives"):
        return None
    adverts = await db.all(f"select {CARD} from public_extractives a where a.organisation_id = %(o)s order by a.title limit 20", o=org)  # noqa: S608
    return {"adverts": adverts, "papers": await EXTRACTIVES.confirmed(db, org)} if adverts or {"mining", "oil_gas"} & set(types) else None


# ---------- The company's own pages ----------
async def _here(ctx: Ctx, org: UUID, perm: str) -> str:
    """The country whose rules hold."""
    await ctx.feature("extractives")
    await ctx.require(org, perm)
    o = await ctx.db.one("select country_code, international from organisations where id = %(o)s", o=org)
    assert o
    if o["international"]:
        raise conflict("abroad", "Sellers outside Africa show products only.")
    return o["country_code"]


@router.get("/organisations/{org}/extractives")
async def mine(org: UUID, ctx: User):
    country = await _here(ctx, org, "org.read")
    docs, edit = await ctx.can(org, "docs.read"), await ctx.can(org, "company.edit")
    async with ctx.db.system() as db:
        adverts = await db.all("""select a.*, a.monthly_volume::float8 as monthly_volume, a.price_from::float8 as price_from, app.may_extract(a.organisation_id, a.activity) as open,
            array(select app.extractives_missing(a.organisation_id, a.activity)) as missing from extractives_adverts a where a.organisation_id = %(o)s order by a.created_at""", o=org) if edit else []
        used = {r["activity"] for r in await db.all("select distinct activity from extractives_adverts where organisation_id = %(o)s", o=org)}
        published = await db.val("select published from company_profiles where organisation_id = %(o)s", o=org)
        needs = await EXTRACTIVES.needs(db, org, country, docs)
    for n in needs:
        n["used"] = bool(used & set(n["activities"]))
    for a in adverts:
        a.pop("search")
    return {"country_code": country, "published": published, "needs": needs, "adverts": adverts, "can_send": await ctx.can(org, "docs.manage"), "can_edit": edit}


@router.put("/organisations/{org}/extractives/papers/{code}")
async def send_paper(org: UUID, code: str, body: PaperIn, ctx: User):
    return await EXTRACTIVES.send(ctx, org, await _here(ctx, org, "docs.manage"), code, body)


class AdvertIn(In):
    activity: Activity
    title: Short
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=20, max_length=5000)]
    offers: Annotated[list[str], Field(max_length=15)] = []
    place: Short
    region_id: UUID | None = None
    grade: Short | None = None
    tested_by: Short | None = None
    monthly_volume: Annotated[Decimal, Field(gt=0, le=10**12, decimal_places=2)] | None = None
    volume_unit: Literal["tonnes", "litres", "cubic_metres", "kilograms"] | None = None
    minimum_order: Short | None = None
    delivery: Literal["collect", "delivered", "both"] | None = None
    price_from: Annotated[Decimal, Field(gt=0, le=10**12)] | None = None
    currency: Annotated[str, Field(pattern="^[A-Z]{3}$")] | None = None
    price_unit: Annotated[str, Field(max_length=60)] | None = None
    is_public: bool = True
    promise: bool = False


async def _checked(ctx: Ctx, org: UUID, body: AdvertIn, new: bool) -> dict[str, Any]:
    home = await _here(ctx, org, "company.edit")
    allowed = OFFERS[body.activity]
    offers = [x for x in dict.fromkeys(body.offers) if x in allowed] or list(allowed if len(allowed) == 1 else ())   # what was ticked for another kind of work falls away
    if allowed and not offers:
        raise invalid("offers", "Choose at least one.")
    refuse("title", body.title)
    refuse("description", body.description, body.grade)
    if body.activity in GOODS and not body.delivery:
        raise invalid("delivery", "Say whether the buyer collects or you deliver.")
    if body.monthly_volume is not None and not body.volume_unit:
        raise invalid("volume_unit", "Choose the unit of the amount.")
    if body.price_from is not None and not body.currency:
        raise invalid("currency", "Choose the currency of the price.")
    if body.region_id and not await ctx.db.val("select 1 from country_regions where id = %(r)s and country_code = %(c)s", r=body.region_id, c=home):
        raise invalid("region_id", "Choose a province in your own country.")
    if body.is_public and not body.promise:
        raise invalid("promise", "Agree to the rules before you show this.")
    if new and await ctx.db.val("select count(*) from extractives_adverts where organisation_id = %(o)s", o=org) >= MOST:
        raise conflict("too_many", f"You have reached the limit of {MOST} adverts.")
    now = {"promised_at": datetime.now(UTC), "promised_by": ctx.uid} if body.promise else {"promised_at": None, "promised_by": None}
    return body.model_dump(exclude={"promise", "offers"}) | {"offers": offers} | now


async def _saved(ctx: Ctx, org: UUID, aid: UUID, body: AdvertIn, action: str) -> dict[str, Any]:
    await note(ctx.db, "company", org, [body.title, body.description], org=org)
    await ctx.audit(action, org=org, target=("extractives", aid), changes={"public": body.is_public, "promise": body.promise, "activity": body.activity})
    async with ctx.db.system() as db:
        return {"id": aid, "live": bool(await db.val("select 1 from public_extractives where id = %(a)s", a=aid))}


@router.post("/organisations/{org}/extractives/adverts", status_code=201)
async def add(org: UUID, body: AdvertIn, ctx: User):
    row = await ctx.db.insert("extractives_adverts", organisation_id=org, created_by=ctx.uid, **await _checked(ctx, org, body, True))
    return await _saved(ctx, org, row["id"], body, "extractives.added")


@router.put("/organisations/{org}/extractives/adverts/{aid}")
async def change(org: UUID, aid: UUID, body: AdvertIn, ctx: User):
    if not await ctx.db.update("extractives_adverts", {"id": aid, "organisation_id": org}, await _checked(ctx, org, body, False), "id"):
        raise not_found("This advert")
    return await _saved(ctx, org, aid, body, "extractives.changed")


@router.delete("/organisations/{org}/extractives/adverts/{aid}")
async def drop(org: UUID, aid: UUID, ctx: User):
    await _here(ctx, org, "company.edit")
    if not await ctx.db.run("delete from extractives_adverts where id = %(a)s and organisation_id = %(o)s", a=aid, o=org):
        raise not_found("This advert")
    await ctx.audit("extractives.removed", org=org, target=("extractives", aid))
    return {"ok": True}


# ---------- Staff look at each advert ----------
@desk.get("/adverts")
async def adverts(ctx: User, status: Literal["waiting", "approved", "refused"] = "waiting"):
    await ctx.require_staff("verify.decide")
    async with ctx.db.system() as db:
        rows = await db.all("""select a.id, a.organisation_id, o.name as company, o.registration_number, o.verification_level, a.activity, a.title, a.description, a.offers, a.place, g.name as region, a.grade, a.tested_by, a.monthly_volume::float8 as monthly_volume, a.volume_unit, a.minimum_order, a.delivery,
              a.price_from::float8 as price_from, a.currency, a.price_unit, a.review_status, a.review_note, a.reviewed_at, a.updated_at, array(select r.title from extractives_requirements r where r.code in (select app.extractives_missing(a.organisation_id, a.activity)) order by r.sort) as missing,
              (select json_agg(json_build_object('title', r.title, 'details', p.details, 'note', p.note) order by r.sort) from extractives_papers p join extractives_requirements r on r.code = p.requirement_code and a.activity = any(r.activities) where p.organisation_id = a.organisation_id and p.status = 'confirmed' and p.confirmed_until >= current_date) as papers
            from extractives_adverts a join organisations o on o.id = a.organisation_id and o.status = 'active' left join country_regions g on g.id = a.region_id
            where a.review_status = %(s)s and a.is_public and app.staff_in('verify.decide', o.country_code) order by case when a.review_status = 'waiting' then a.updated_at end, a.reviewed_at desc limit 200""", s=status)
        for a in rows:
            a["warnings"] = await warnings(db, a["title"], a["description"])
    return rows


class AdvertReview(In):
    approve: bool
    note: Reason                # the company reads this
    version: datetime           # the advert the reviewer looked at


@desk.post("/adverts/{aid}")
async def decide(aid: UUID, body: AdvertReview, ctx: User):
    await ctx.require_staff("verify.decide")
    async with ctx.db.system() as db:
        a = await db.one("select * from extractives_adverts where id = %(a)s and is_public and review_status in ('waiting', 'approved') and app.staff_in('verify.decide', app.org_country(organisation_id)) for update", a=aid)
        if not a or (body.approve and a["review_status"] != "waiting"):
            raise not_found("This advert")
        await _outsider(ctx, db, a["organisation_id"])
        if a["updated_at"] != body.version:
            raise conflict("changed", "The company changed this after you opened it. Load it again.")
        if body.approve and await db.val("select count(*) from app.extractives_missing(%(o)s, %(w)s)", o=a["organisation_id"], w=a["activity"]):
            raise conflict("papers_first", "Confirm the papers for this work first.")
        await db.run("update extractives_adverts set review_status = %(s)s, review_note = %(n)s, reviewed_by = %(u)s, reviewed_at = now() where id = %(a)s", s="approved" if body.approve else "refused", n=body.note, u=ctx.uid, a=aid)
    await ctx.audit("extractives.advert_approved" if body.approve else "extractives.advert_refused", org=a["organisation_id"], target=("extractives", aid), reason=body.note)
    await notify_org(ctx.db, a["organisation_id"], "company.edit", "verification", f"{'Buyers can see your advert' if body.approve else 'Please change your advert'}: {a['title']}", body.note, f"/orgs/{a['organisation_id']}/extractives")
    return {"ok": True}


# ---------- Staff check the papers ----------
@desk.get("")
async def queue(ctx: User, status: Literal["waiting", "confirmed", "refused"] = "waiting"):
    return await EXTRACTIVES.queue(ctx, status)


@desk.post("/{pid}")
async def review(pid: UUID, body: PaperReview, ctx: User):
    return await EXTRACTIVES.review(ctx, pid, body)
