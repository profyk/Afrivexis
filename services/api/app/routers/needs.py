"""What a business needs and wants to achieve. The match worker in services/match reads it and finds who fits."""
from datetime import date, timedelta
from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import Field

from ..context import Ctx, User
from ..errors import conflict, invalid, not_found
from ..forbidden import refuse
from ..match_notices import NOT_YET
from ..medicine import refuse_medicine
from ..scam import note
from .common import In, Short

router = APIRouter(tags=["business matching"])
Country = Annotated[str, Field(pattern="^[A-Z]{2}$")]
UNITS = Literal["kg", "tonne", "litre", "each", "m", "m2", "m3", "hour", "day", "month"]
GOALS = Literal["find_buyers", "find_suppliers", "export", "import", "find_partners", "find_transport", "find_investors", "grow_capacity"]
MINE = """n.id, n.kind, n.title, n.details, n.sector_id, n.amount::float8 as amount, n.unit, n.how_often, n.country_code, n.place, n.from_country, n.budget::float8 as budget, n.currency, n.needed_by, n.visibility, n.look, n.project,
    case when n.state = 'open' and n.expires_on < current_date then 'ended' else n.state end as state, n.expires_on, n.created_at, n.updated_at"""
SHOWN = "n.id, n.kind, n.title, n.details, n.amount::float8 as amount, n.unit, n.how_often, n.country_code, n.place, n.from_country, n.needed_by, n.created_at"  # never the budget
MOST, DAYS = 100, 90


class NeedIn(In):
    kind: Literal["product", "service", "transport"] = "product"
    title: Annotated[Short, Field(min_length=3)]
    details: Annotated[str, Field(max_length=3000)] | None = None
    sector_id: UUID | None = None
    amount: Annotated[Decimal, Field(gt=0, le=10**12)] | None = None
    unit: UNITS | None = None
    how_often: Literal["once", "weekly", "monthly", "seasonal", "yearly"] = "once"
    country_code: Country
    place: Short | None = None
    from_country: Country | None = None
    budget: Annotated[Decimal, Field(gt=0, le=10**13)] | None = None
    currency: Annotated[str, Field(pattern="^[A-Z]{3}$")] | None = None
    needed_by: date | None = None
    visibility: Literal["public", "matches", "private"] = "matches"
    look: Literal["country", "africa", "abroad"] = "abroad"  # Africa always comes first


class StateIn(In):
    state: Literal["open", "met", "closed"]


class GoalIn(In):
    goal: GOALS
    countries: Annotated[list[Country], Field(max_length=54)] = []
    note: Annotated[str, Field(max_length=500)] = ""


class GoalsIn(In):
    goals: Annotated[list[GoalIn], Field(max_length=8)]


class SettingsIn(In):
    how_often: Literal["daily", "weekly", "off"]


async def may_edit(ctx: Ctx, org: UUID) -> None:
    await ctx.feature("business_matching")
    if not await ctx.can(org, "rfq.manage"):  # a buyer may add needs without being allowed to change the company page
        await ctx.require(org, "company.edit")


async def prepare(ctx: Ctx, org: UUID, body: NeedIn) -> dict[str, Any]:
    refuse("title", body.title)
    refuse("details", body.details)
    refuse_medicine(body.title, None, body.details)
    if (body.amount is None) != (body.unit is None):
        raise invalid("amount" if body.amount is None else "unit", "Fill in both the amount and the unit, or leave both empty.")
    if body.budget and not body.currency:
        raise invalid("currency", "Choose the currency of your budget.")
    if body.kind == "transport" and not body.from_country:
        raise invalid("from_country", "Choose the country where the load starts.")
    if body.needed_by and body.needed_by < date.today():
        raise invalid("needed_by", "This date has passed.")
    known = {r["code"] for r in await ctx.db.all("select code from country_config where code = any(%(c)s)", c=[body.country_code, body.from_country or body.country_code])}
    for field in ("country_code", "from_country"):
        if (code := getattr(body, field)) and code not in known:
            raise invalid(field, "Choose a country from the list.")
    if body.sector_id and not await ctx.db.val("select 1 from sectors where id = %(s)s", s=body.sector_id):
        raise invalid("sector_id", "Choose an industry from the list.")
    return body.model_dump() | {"details": body.details or "", "from_country": body.from_country if body.kind == "transport" else None, "currency": body.currency if body.budget else None}


@router.get("/organisations/{org}/needs")
async def mine(org: UUID, ctx: User):
    await ctx.feature("business_matching")
    await ctx.require(org, "org.read")
    needs = await ctx.db.all(f"select {MINE} from business_needs n where n.organisation_id = %(o)s order by n.state = 'open' desc, n.created_at desc", o=org)  # noqa: S608
    async with ctx.db.system() as db:
        found = {r["need_id"]: r["n"] for r in await db.all(f"select m.need_id, count(*) as n from business_matches m where m.buyer_org = %(o)s and m.state = 'open' and m.buyer_state <> 'dismissed' and not {NOT_YET} group by m.need_id", o=org)}  # noqa: S608
    for n in needs:
        n["matches"] = found.get(n["id"], 0)
    return {"needs": needs, "goals": await ctx.db.all("select goal, countries, note from business_goals where organisation_id = %(o)s order by goal", o=org),
            "how_often": await ctx.db.val("select how_often from match_settings where organisation_id = %(o)s", o=org) or "daily", "can_edit": await ctx.can(org, "company.edit") or await ctx.can(org, "rfq.manage"),
            "can_edit_goals": await ctx.can(org, "company.edit")}


@router.post("/organisations/{org}/needs", status_code=201)
async def add(org: UUID, body: NeedIn, ctx: User):
    await may_edit(ctx, org)
    await ctx.limit("needs", 60, 3600)
    vals = await prepare(ctx, org, body)
    if await ctx.db.val("select count(*) from business_needs where organisation_id = %(o)s and state = 'open'", o=org) >= MOST:
        raise conflict("too_many", f"You have {MOST} open needs. Close some that are no longer true.")
    return await add_one(ctx, org, body, vals)


async def add_one(ctx: Ctx, org: UUID, body: NeedIn, vals: dict[str, Any]) -> dict[str, Any]:
    row = await ctx.db.insert("business_needs", organisation_id=org, created_by=ctx.uid, **vals)
    await note(ctx.db, "need", row["id"], [body.title, body.details], org=org)
    await ctx.audit("need.added", org=org, target=("need", row["id"]))
    return row


@router.put("/organisations/{org}/needs/{nid}")
async def change(org: UUID, nid: UUID, body: NeedIn, ctx: User):
    await may_edit(ctx, org)
    vals = await prepare(ctx, org, body)
    old = await ctx.db.one("select kind, title, sector_id, country_code, from_country, version from business_needs where id = %(n)s and organisation_id = %(o)s for update", n=nid, o=org)
    if not old:
        raise not_found("This need")
    # Another product or country is another need, so matches that were dismissed may come back. A new date is not.
    new = any(vals[k] != old[k] for k in ("kind", "title", "sector_id", "country_code", "from_country"))
    await ctx.db.update("business_needs", {"id": nid, "organisation_id": org}, vals | {"version": old["version"] + new, "expires_on": date.today() + timedelta(days=DAYS), "reminded_at": None}, "id")
    await note(ctx.db, "need", nid, [body.title, body.details], org=org)
    await ctx.audit("need.changed", org=org, target=("need", nid))
    return {"ok": True}


@router.post("/organisations/{org}/needs/{nid}/state")
async def state(org: UUID, nid: UUID, body: StateIn, ctx: User):
    """"Open" also answers the question whether a need is still true, and keeps it for another 90 days."""
    await may_edit(ctx, org)
    if not await ctx.db.update("business_needs", {"id": nid, "organisation_id": org}, {"state": body.state, **({"expires_on": date.today() + timedelta(days=DAYS), "reminded_at": None} if body.state == "open" else {})}, "id"):
        raise not_found("This need")
    await ctx.audit(f"need.{body.state}", org=org, target=("need", nid))
    return {"ok": True}


@router.delete("/organisations/{org}/needs/{nid}")
async def drop(org: UUID, nid: UUID, ctx: User):
    await may_edit(ctx, org)
    if not await ctx.db.run("delete from business_needs where id = %(n)s and organisation_id = %(o)s", n=nid, o=org):
        raise not_found("This need")
    await ctx.audit("need.deleted", org=org, target=("need", nid))
    return {"ok": True}


@router.put("/organisations/{org}/goals")
async def goals(org: UUID, body: GoalsIn, ctx: User):
    await ctx.feature("business_matching")
    await ctx.require(org, "company.edit")
    if len({g.goal for g in body.goals}) != len(body.goals):
        raise invalid("goals", "Choose each goal once.")
    refuse("goals", *(g.note for g in body.goals))
    await ctx.db.run("delete from business_goals where organisation_id = %(o)s", o=org)
    for g in body.goals:
        await ctx.db.insert("business_goals", "goal", organisation_id=org, goal=g.goal, countries=sorted(set(g.countries)), note=g.note)
    await ctx.audit("goals.changed", org=org, changes={"goals": sorted(g.goal for g in body.goals)})
    return {"ok": True}


@router.put("/organisations/{org}/match-settings")
async def settings(org: UUID, body: SettingsIn, ctx: User):
    await ctx.feature("business_matching")
    await ctx.require(org, "company.edit")
    await ctx.db.run("insert into match_settings (organisation_id, how_often) values (%(o)s, %(h)s) on conflict (organisation_id) do update set how_often = excluded.how_often, updated_at = now()", o=org, h=body.how_often)
    return {"ok": True}


async def shown_needs(ctx: Ctx, org: UUID) -> list[dict[str, Any]]:
    """The needs that a business shows on its public page."""
    if not await ctx.on("business_matching"):
        return []
    async with ctx.db.system() as db:
        return await db.all(f"""select {SHOWN} from business_needs n where n.organisation_id = %(o)s and n.visibility = 'public' and n.state = 'open' and n.expires_on >= current_date order by n.created_at desc limit 50""", o=org)  # noqa: S608
