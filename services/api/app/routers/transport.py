"""Truck and train companies. They advertise their routes, and an advert is public only while a person has confirmed every paper the law asks for on that kind of work.
Naming a union or an agreement tells people which rules hold. It never says that a union supports a company."""
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import Field, StringConstraints

from ..context import Ctx, Public, User
from ..db import Db
from ..errors import conflict, invalid, not_found
from ..notify import notify_org
from ..scam import caution, note, warnings
from ..search import COUNTED
from .common import AFRICA, In, Page, Reason, Short, Size
from .stories import _outsider

router = APIRouter(tags=["transport"])
desk = APIRouter(prefix="/desk/transport", tags=["transport"])
Mode = Literal["road", "rail"]
Goods = Literal["general", "refrigerated", "bulk", "containers", "vehicles", "livestock", "oversize"]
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
    """What a person confirmed. The number, the file and the company's own words stay private."""
    needed = "true" if t is None else "r.mode in (%(m)s, 'both') and (r.applies = 'always' or (r.applies = 'cross_border' and %(b)s) or (r.applies = 'dangerous_goods' and %(d)s))"
    args = {} if t is None else {"m": t["mode"], "b": t["cross_border"], "d": t["dangerous_goods"]}
    return await db.all(f"""select r.code, r.title, r.mode, p.applies, p.source, p.reviewed_at::date as checked_on, p.confirmed_until, l.body as law, l.source_url from transport_papers p join transport_requirements r on r.code = p.requirement_code and r.active
        left join trade_rules l on l.code = r.rule_code and l.active and l.check_again_on >= current_date where p.organisation_id = %(o)s and p.status = 'confirmed' and p.confirmed_until >= current_date and {needed} order by r.sort""", o=org, **args)  # noqa: S608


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
        needs = await db.all("""select r.code, r.mode, r.applies, r.title, r.ask, r.may_not_apply, l.title as rule, l.body as law, l.source_url from transport_requirements r left join trade_rules l on l.code = r.rule_code and l.active and l.check_again_on >= current_date
            where r.active and r.country_code = %(c)s order by r.sort""", c=country)
        papers = await db.all("select id, requirement_code, applies, details, number, valid_until, file_id, status, source, note, confirmed_until, confirmed_until < current_date as expired, created_at from transport_papers where organisation_id = %(o)s and status <> 'replaced' order by created_at desc", o=org)
        services = await db.all("""select t.*, t.max_load_tonnes::float8 as max_load_tonnes, t.price_from::float8 as price_from, app.may_carry(t.organisation_id, t.mode, t.cross_border, t.dangerous_goods) as open,
            array(select app.transport_missing(t.organisation_id, t.mode, t.cross_border, t.dangerous_goods)) as missing from transport_services t where t.organisation_id = %(o)s order by t.created_at""", o=org) if edit else []
        published = await db.val("select published from company_profiles where organisation_id = %(o)s", o=org)
    for s in services:
        s.pop("search")
    for n in needs:
        found = [p for p in papers if p["requirement_code"] == n["code"]]
        n["used"] = any(s["mode"] == n["mode"] or n["mode"] == "both" for s in services if n["applies"] == "always" or s[n["applies"]])
        n["confirmed_until"] = next((p["confirmed_until"] for p in found if p["status"] == "confirmed" and not p["expired"]), None)
        n["waiting"] = any(p["status"] == "waiting" for p in found)
        # The newest one says most, but only people who may read documents see what it holds.
        n["paper"] = found[0] if docs and found else None
    return {"country_code": country, "published": published, "needs": needs, "services": services, "can_send": await ctx.can(org, "docs.manage"), "can_edit": edit}


class PaperIn(In):
    applies: bool = True
    details: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=2000)]
    number: Short | None = None
    valid_until: date | None = None
    file_id: UUID | None = None


@router.put("/organisations/{org}/transport/papers/{code}")
async def send_paper(org: UUID, code: str, body: PaperIn, ctx: User):
    country = await _carrier(ctx, org, "docs.manage")
    r = await ctx.db.one("select title, may_not_apply from transport_requirements where code = %(k)s and country_code = %(c)s and active", k=code, c=country)
    if not r:
        raise not_found("This paper")
    if not body.applies and not r["may_not_apply"]:
        raise invalid("applies", "Every company that does this work needs this paper.")
    if body.valid_until and body.valid_until < date.today():
        raise invalid("valid_until", "This date has passed. Send the new paper.")
    if body.file_id and not await ctx.db.val("select 1 from files where id = %(f)s and organisation_id = %(o)s", f=body.file_id, o=org):
        raise not_found("This file")
    async with ctx.db.system() as db:
        # A paper that is still valid stays in force until we have looked at the new one.
        await db.run("""insert into transport_papers (organisation_id, requirement_code, applies, details, number, valid_until, file_id, created_by) values (%(o)s, %(k)s, %(a)s, %(d)s, %(n)s, %(v)s, %(f)s, %(u)s)
            on conflict (organisation_id, requirement_code) where status = 'waiting' do update set applies = excluded.applies, details = excluded.details, number = excluded.number, valid_until = excluded.valid_until, file_id = excluded.file_id, created_by = excluded.created_by, created_at = clock_timestamp()""",
                     o=org, k=code, a=body.applies, d=body.details, n=body.number, v=body.valid_until, f=body.file_id, u=ctx.uid)
    await ctx.audit("transport.paper_sent", org=org, changes={"paper": code, "applies": body.applies})
    return {"ok": True}


class ServiceIn(In):
    mode: Mode
    title: Short
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=20, max_length=5000)]
    from_place: Short
    from_country: Country
    to_place: Short
    to_country: Country
    through: Annotated[list[Country], Field(max_length=10)] = []
    frequency: Literal["daily", "weekly", "monthly", "on_request"]
    both_ways: bool = False
    goods: Annotated[list[Goods], Field(min_length=1, max_length=7)]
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
    for field in ("from_country", "to_country"):
        if getattr(body, field) not in AFRICA:
            raise invalid(field, "Choose a country in Africa.")
    if any(c not in AFRICA for c in body.through):
        raise invalid("through", "Choose countries in Africa.")
    if body.from_country == body.to_country != home:
        raise invalid("to_country", "A carrier may usually not move goods between two places inside another country. Choose a route that starts or ends in a different country.")
    if body.price_from is not None and not body.currency:
        raise invalid("currency", "Choose the currency of the price.")
    if body.is_public and not body.promise:
        raise invalid("promise", "Agree to the rules for carriers before you show this.")
    through = sorted(set(body.through) - {body.from_country, body.to_country})
    now = {"promised_at": datetime.now(UTC), "promised_by": ctx.uid} if body.promise else {"promised_at": None, "promised_by": None}
    if tid is None and await ctx.db.val("select count(*) from transport_services where organisation_id = %(o)s", o=org) >= MOST:
        raise conflict("too_many", f"You have reached the limit of {MOST} adverts.")
    return body.model_dump(exclude={"promise", "through"}) | {"through": through} | now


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
    await ctx.require_staff("verify.decide")
    async with ctx.db.system() as db:  # a company hands these papers in to be checked
        return await db.all("""select p.id, p.organisation_id, o.name as company, o.registration_number, o.verification_level, p.applies, p.details, p.number, p.valid_until, case when p.status = 'waiting' then p.file_id end as file_id, p.status, p.source, p.note, p.confirmed_until, p.created_at, p.reviewed_at,
              r.title, r.mode, r.how_to_check, l.title as rule, l.body as law, l.source_url, exists (select 1 from transport_papers x where x.organisation_id = p.organisation_id and x.requirement_code = p.requirement_code and x.status = 'confirmed' and x.confirmed_until >= current_date) as renewal
            from transport_papers p join organisations o on o.id = p.organisation_id and o.status = 'active' join transport_requirements r on r.code = p.requirement_code left join trade_rules l on l.code = r.rule_code and l.active and l.check_again_on >= current_date
            where p.status = %(s)s and app.staff_in('verify.decide', o.country_code) order by case when p.status = 'waiting' then p.created_at end, p.reviewed_at desc limit 200""", s=status)


class PaperReview(In):
    approve: bool
    note: Reason                           # the company reads this
    source: Short | None = None            # where the reviewer checked it, shown to the public
    confirmed_until: date | None = None
    version: datetime                      # the paper the reviewer looked at


@desk.post("/{pid}")
async def review(pid: UUID, body: PaperReview, ctx: User):
    await ctx.require_staff("verify.decide")
    async with ctx.db.system() as db:
        p = await db.one("select p.*, r.title from transport_papers p join transport_requirements r on r.code = p.requirement_code where p.id = %(p)s and p.status in ('waiting','confirmed') and app.staff_in('verify.decide', app.org_country(p.organisation_id)) for update of p", p=pid)
        if not p or (body.approve and p["status"] != "waiting"):
            raise not_found("This paper")
        await _outsider(ctx, db, p["organisation_id"])
        if p["created_at"] != body.version:
            raise conflict("changed", "The company sent something new after you opened this. Load it again.")
        if body.approve:
            today = date.today()
            last = min(today + timedelta(days=366), p["valid_until"] or date.max)
            if not body.source:
                raise invalid("source", "Name the register, office or website where you confirmed it.")
            if not body.confirmed_until or not today < body.confirmed_until <= last:
                raise invalid("confirmed_until", f"Choose a day after today, up to {last:%d %B %Y}.")
            await db.run("update transport_papers set status = 'replaced' where organisation_id = %(o)s and requirement_code = %(k)s and status = 'confirmed'", o=p["organisation_id"], k=p["requirement_code"])
        await db.run("update transport_papers set status = %(s)s, note = %(n)s, source = %(w)s, confirmed_until = %(d)s, reviewed_by = %(u)s, reviewed_at = now() where id = %(p)s",
                     s="confirmed" if body.approve else "refused", n=body.note, w=body.source if body.approve else p["source"], d=body.confirmed_until if body.approve else None, u=ctx.uid, p=pid)
    await ctx.audit("transport.paper_confirmed" if body.approve else "transport.paper_refused", org=p["organisation_id"], target=("transport_paper", pid), reason=body.note)
    await notify_org(ctx.db, p["organisation_id"], "docs.manage", "verification", f"{'Confirmed' if body.approve else 'Please look at this paper again'}: {p['title']}", body.note, f"/orgs/{p['organisation_id']}/transport")
    return {"ok": True}
