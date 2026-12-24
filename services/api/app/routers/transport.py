"""Companies that move, store or clear goods: by road, rail, air and sea, in ports and at airports. An advert is public only while a person has confirmed every paper the law asks for on that kind of work.
Naming a union or an agreement tells people which rules hold. It never says that a union supports a company."""
from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import Field, StringConstraints

from ..context import Ctx, Public, User
from ..db import Db
from ..errors import conflict, invalid, not_found
from ..forbidden import refuse_unless_carried
from ..papers import TRANSPORT, PaperIn, PaperReview
from ..scam import caution, note, warnings
from ..search import COUNTED
from .common import AFRICA, In, Page, Short, Size

router = APIRouter(tags=["transport"])
desk = APIRouter(prefix="/desk/transport", tags=["transport"])
Mode = Literal["road", "rail", "air", "sea", "forwarding", "clearing", "storage", "port", "airport", "repair"]
ROUTES = ("road", "rail", "air", "sea")            # these go from one place to another, the others work at one place
WORLD = ("air", "sea", "forwarding", "clearing")   # these also serve countries outside Africa
LOADED = (*ROUTES, "storage")                      # these say which goods they take
Goods = Literal["general", "refrigerated", "bulk", "containers", "vehicles", "livestock", "oversize", "people"]
Country = Annotated[str, Field(pattern="^[A-Z]{2}$")]
MOST = 100
CARD = """t.id, t.mode, t.title, left(t.description, 240) as excerpt, t.from_place, t.from_country, t.to_place, t.to_country, t.through, t.cross_border, t.frequency, t.both_ways, t.goods, t.dangerous_goods, t.max_load_tonnes::float8 as max_load_tonnes, t.carried_by, t.tracking, t.insured,
    t.price_from::float8 as price_from, t.currency, t.price_unit, t.company, t.slug, t.verification_level"""


# ---------- What the public sees ----------
@router.get("/transport")
async def search(ctx: Public, q: str | None = None, mode: Mode | None = None, from_: Annotated[str | None, Query(alias="from")] = None, to: str | None = None, country: str | None = None, goods: Goods | None = None, dangerous: bool = False, tonnes: Annotated[Decimal | None, Query(gt=0, le=100000)] = None, page: Page = 1, size: Size = 20):
    """`from` and `to` are names of places. A carrier that also takes loads back is found in both directions."""
    await ctx.feature("transport")
    ways = "({0}_place ilike %(f)s and {1}_place ilike %(t)s)"
    cond = f"""(%(q)s::text is null or t.search @@ websearch_to_tsquery('english', %(q)s)) and (%(m)s::text is null or t.mode = %(m)s) and ({ways.format('t.from', 't.to')} or (t.both_ways and {ways.format('t.to', 't.from')}))
          and (%(c)s::text is null or %(c)s in (t.from_country, t.to_country) or %(c)s = any(t.through)) and (%(g)s::text is null or %(g)s = any(t.goods)) and (not %(d)s or t.dangerous_goods) and (%(w)s::numeric is null or t.max_load_tonnes >= %(w)s)"""
    args = {"q": q.strip()[:200] if q and q.strip() else None, "m": mode, "f": _like(from_), "t": _like(to), "c": country, "g": goods, "d": dangerous, "w": tonnes}
    async with ctx.db.system() as db:  # reads only the public view
        total = await db.val(f"select count(*) from (select 1 from public_transport t where {cond} limit {COUNTED + 1}) x", **args)  # noqa: S608
        items = await db.all(f"select {CARD} from public_transport t where {cond} order by t.verification_level desc, t.updated_at desc, t.id limit %(limit_)s offset %(offset_)s", **args, limit_=size, offset_=(page - 1) * size)  # noqa: S608
    return {"items": items, "total": min(total, COUNTED), "more": total > COUNTED, "page": page, "size": size}


def _like(place: str | None) -> str:
    text = (place or "").strip()[:100].replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{text}%"


@router.get("/transport/rules")
async def rules(ctx: Public, country_code: Country = "ZA"):
    """The papers a carrier needs, each with the rule behind it, and the other rules worth knowing. A rule past its check date is left out until a person reads it again."""
    await ctx.feature("transport")
    async with ctx.db.system() as db:
        papers = await db.all("select code, rule_code, mode, applies, title, may_not_apply from transport_requirements where active and country_code = %(c)s order by sort", c=country_code)
        texts = await db.all("select code, title, body, source_url, checked_on, check_again_on from trade_rules where topic = 'transport' and active and check_again_on >= current_date and (country_code is null or country_code = %(c)s) order by sort", c=country_code)
    return {"country_code": country_code, "papers": papers, "rules": texts}


@router.get("/transport/{tid}")
async def one(tid: UUID, ctx: Public):
    await ctx.feature("transport")
    async with ctx.db.system() as db:
        t = await db.one("select t.*, t.max_load_tonnes::float8 as max_load_tonnes, t.price_from::float8 as price_from from public_transport t where t.id = %(t)s", t=tid)
        if not t:
            raise not_found("This transport service")
        t.pop("search")
        t["papers"] = await _confirmed(db, t["organisation_id"], t)
        t["caution"] = await caution(db, t["organisation_id"])
        t["warnings"] = await warnings(db, t["title"], t["description"])
    return t


async def _confirmed(db: Db, org: UUID, t: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    if t is None:
        return await TRANSPORT.confirmed(db, org)
    needed = "r.mode in (%(m)s, 'any') and (r.applies = 'always' or (r.applies = 'domestic' and not %(b)s) or (r.applies = 'cross_border' and %(b)s) or (r.applies = 'dangerous_goods' and %(d)s))"
    return await TRANSPORT.confirmed(db, org, needed, m=t["mode"], b=t["cross_border"], d=t["dangerous_goods"])


async def carrier(ctx: Ctx, db: Db, org: UUID, logistics: bool) -> dict[str, Any] | None:
    """What a company page says about transport. A transport company without confirmed papers says so."""
    if not await ctx.on("transport"):
        return None
    services = await db.all(f"select {CARD} from public_transport t where t.organisation_id = %(o)s order by t.title limit 20", o=org)  # noqa: S608
    return {"services": services, "papers": await _confirmed(db, org)} if services or logistics else None


# ---------- The carrier's own pages ----------
async def _carrier(ctx: Ctx, org: UUID, perm: str) -> str:
    """The country whose rules hold."""
    await ctx.feature("transport")
    await ctx.require(org, perm)
    o = await ctx.db.one("select country_code, international from organisations where id = %(o)s", o=org)
    assert o
    if o["international"]:
        raise conflict("abroad", "Sellers outside Africa show products only.")
    return o["country_code"]


@router.get("/organisations/{org}/transport")
async def mine(org: UUID, ctx: User):
    country = await _carrier(ctx, org, "org.read")
    docs, edit = await ctx.can(org, "docs.read"), await ctx.can(org, "company.edit")
    async with ctx.db.system() as db:
        needs = await TRANSPORT.needs(db, org, country, docs)
        services = await db.all("""select t.*, t.max_load_tonnes::float8 as max_load_tonnes, t.price_from::float8 as price_from, app.may_carry(t.organisation_id, t.mode, t.cross_border, t.dangerous_goods) as open,
            array(select app.transport_missing(t.organisation_id, t.mode, t.cross_border, t.dangerous_goods)) as missing from transport_services t where t.organisation_id = %(o)s order by t.created_at""", o=org) if edit else []
        published = await db.val("select published from company_profiles where organisation_id = %(o)s", o=org)
    for s in services:
        s.pop("search")
    for n in needs:
        n["applies"] = n.pop("needed_for")
        n["used"] = any(n["mode"] in (s["mode"], "any") and (n["applies"] == "always" or (not s["cross_border"] if n["applies"] == "domestic" else s[n["applies"]])) for s in services)
    return {"country_code": country, "published": published, "needs": needs, "services": services, "can_send": await ctx.can(org, "docs.manage"), "can_edit": edit}


@router.put("/organisations/{org}/transport/papers/{code}")
async def send_paper(org: UUID, code: str, body: PaperIn, ctx: User):
    return await TRANSPORT.send(ctx, org, await _carrier(ctx, org, "docs.manage"), code, body)


class ServiceIn(In):
    mode: Mode
    title: Short
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=20, max_length=5000)]
    from_place: Short
    from_country: Country
    to_place: Short | None = None          # empty for work at one place
    to_country: Country | None = None
    through: Annotated[list[Country], Field(max_length=40)] = []  # on the way, or the countries served from one place
    frequency: Literal["daily", "weekly", "monthly", "on_request"] = "on_request"
    both_ways: bool = False
    goods: Annotated[list[Goods], Field(max_length=8)] = []
    dangerous_goods: bool = False
    vehicles: Short | None = None
    max_load_tonnes: Annotated[Decimal, Field(gt=0, le=100000, decimal_places=2)] | None = None
    carried_by: Literal["own", "partners"]
    tracking: bool = False
    insured: bool = False
    price_from: Annotated[Decimal, Field(gt=0, le=10**12)] | None = None
    currency: Annotated[str, Field(pattern="^[A-Z]{3}$")] | None = None
    price_unit: Annotated[str, Field(max_length=60)] | None = None
    is_public: bool = True
    promise: bool = False     # the rules every carrier agrees to before an advert is shown


async def _checked(ctx: Ctx, org: UUID, body: ServiceIn, tid: UUID | None) -> dict[str, Any]:
    home = await _carrier(ctx, org, "company.edit")
    refuse_unless_carried("description", body.title, body.description)
    row = body.model_dump(exclude={"promise"})
    if body.mode not in ROUTES:
        row |= {"to_place": body.from_place, "to_country": body.from_country, "both_ways": False}
        if body.from_country != home:
            raise invalid("from_country", "Choose the country your company is registered in. Its papers hold only there.")
    for field in ("to_place", "to_country"):
        if not row[field]:
            raise invalid(field, "Say where it goes.")
    open_to = AFRICA | {c["code"] for c in await ctx.db.all("select code from country_config where may_sell")} if body.mode in WORLD else AFRICA
    where = "Choose a country from the list." if body.mode in WORLD else "Choose a country in Africa."
    for field in ("from_country", "to_country"):
        if row[field] not in open_to:
            raise invalid(field, where)
    if any(c not in open_to for c in body.through):
        raise invalid("through", where)
    if row["from_country"] == row["to_country"] != home:
        raise invalid("to_country", "A carrier may usually not move goods between two places inside another country. Choose a route that starts or ends in a different country.")
    if not {row["from_country"], row["to_country"]} & AFRICA:
        raise invalid("to_country", "Choose a route that starts or ends in Africa.")
    if body.mode in LOADED and not body.goods:
        raise invalid("goods", "Choose at least one.")
    if "people" in body.goods and body.mode != "air":
        raise invalid("goods", "Only charter flights may carry people here.")
    if body.price_from is not None and not body.currency:
        raise invalid("currency", "Choose the currency of the price.")
    if body.is_public and not body.promise:
        raise invalid("promise", "Agree to the rules for carriers before you show this.")
    row["through"] = sorted(set(body.through) - {row["from_country"], row["to_country"]})
    now = {"promised_at": datetime.now(UTC), "promised_by": ctx.uid} if body.promise else {"promised_at": None, "promised_by": None}
    if tid is None and await ctx.db.val("select count(*) from transport_services where organisation_id = %(o)s", o=org) >= MOST:
        raise conflict("too_many", f"You have reached the limit of {MOST} adverts.")
    return row | now


async def _saved(ctx: Ctx, org: UUID, tid: UUID, body: ServiceIn, action: str) -> dict[str, Any]:
    await note(ctx.db, "company", org, [body.title, body.description], org=org)
    await ctx.audit(action, org=org, target=("transport", tid), changes={"public": body.is_public, "promise": body.promise})
    async with ctx.db.system() as db:
        return {"id": tid, "live": bool(await db.val("select 1 from public_transport where id = %(t)s", t=tid))}


@router.post("/organisations/{org}/transport/services", status_code=201)
async def add(org: UUID, body: ServiceIn, ctx: User):
    row = await ctx.db.insert("transport_services", organisation_id=org, created_by=ctx.uid, **await _checked(ctx, org, body, None))
    return await _saved(ctx, org, row["id"], body, "transport.added")


@router.put("/organisations/{org}/transport/services/{tid}")
async def change(org: UUID, tid: UUID, body: ServiceIn, ctx: User):
    if not await ctx.db.update("transport_services", {"id": tid, "organisation_id": org}, await _checked(ctx, org, body, tid), "id"):
        raise not_found("This advert")
    return await _saved(ctx, org, tid, body, "transport.changed")


@router.delete("/organisations/{org}/transport/services/{tid}")
async def drop(org: UUID, tid: UUID, ctx: User):
    await _carrier(ctx, org, "company.edit")
    if not await ctx.db.run("delete from transport_services where id = %(t)s and organisation_id = %(o)s", t=tid, o=org):
        raise not_found("This advert")
    await ctx.audit("transport.removed", org=org, target=("transport", tid))
    return {"ok": True}


# ---------- Staff check the papers ----------
@desk.get("")
async def queue(ctx: User, status: Literal["waiting", "confirmed", "refused"] = "waiting"):
    return await TRANSPORT.queue(ctx, status)


@desk.post("/{pid}")
async def review(pid: UUID, body: PaperReview, ctx: User):
    return await TRANSPORT.review(ctx, pid, body)
