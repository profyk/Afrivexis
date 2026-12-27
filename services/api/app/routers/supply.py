"""One project, everything it needs. A business describes the job, checks the list, and sees who can supply each thing. It then asks the companies it chose, one request each, under the same rules as every other match."""
from datetime import date
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import Field, StringConstraints

from ..context import Public, User
from ..errors import ApiError, conflict, invalid, not_found
from ..supply_lists import LISTS, best, shown
from .common import In
from .matches import top_for_each_need
from .needs import MINE, MOST, UNITS, NeedIn, add_one, may_edit, prepare

router = APIRouter(tags=["business matching"])
Project = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=120)]
AT_ONCE = 40


class ItemIn(In):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=200)]
    kind: Literal["product", "service"] = "product"
    amount: Annotated[float, Field(gt=0, le=10**12)] | None = None
    unit: UNITS | None = None
    sector: Annotated[str, Field(max_length=40)] | None = None


class PlanIn(In):
    project: Project
    country_code: Annotated[str, Field(pattern="^[A-Z]{2}$")]
    place: Annotated[str, Field(max_length=200)] | None = None
    needed_by: date | None = None
    look: Literal["country", "africa", "abroad"] = "abroad"
    items: Annotated[list[ItemIn], Field(min_length=1, max_length=AT_ONCE)]


@router.get("/supply-lists")
async def lists(ctx: Public, q: Annotated[str, Query(max_length=500)] = ""):
    """All lists, and the one that fits these words. Open to everyone, also to people who have no account yet."""
    await ctx.feature("business_matching")
    return {"best": best(q), "lists": [shown(x) for x in LISTS]}


@router.post("/organisations/{org}/supply", status_code=201)
async def plan(org: UUID, body: PlanIn, ctx: User):
    await may_edit(ctx, org)
    await ctx.limit("supply", 20, 3600)
    sectors = {r["code"]: r["id"] for r in await ctx.db.all("select code, id from sectors where code = any(%(c)s)", c=[i.sector for i in body.items if i.sector])}
    ready = []
    for i, item in enumerate(body.items):
        need = NeedIn(**item.model_dump(exclude={"sector"}), sector_id=sectors.get(item.sector or ""), **body.model_dump(include={"country_code", "place", "needed_by", "look"}))
        try:
            ready.append((need, await prepare(ctx, org, need)))
        except ApiError as e:  # says which line is wrong
            raise invalid(f"items.{i}", f"{item.title}: {e.message}") if e.status == 422 else e from None
    have = {r["t"] for r in await ctx.db.all("select lower(title) as t from business_needs where organisation_id = %(o)s and project = %(p)s and state = 'open'", o=org, p=body.project)}
    fresh = {n.title.lower(): (n, v) for n, v in ready if n.title.lower() not in have}
    if await ctx.db.val("select count(*) from business_needs where organisation_id = %(o)s and state = 'open'", o=org) + len(fresh) > MOST:
        raise conflict("too_many", f"A business can have {MOST} open needs. Close some that are no longer true, or choose fewer things.")
    for need, vals in fresh.values():
        await add_one(ctx, org, need, vals | {"project": body.project})
    return {"project": body.project, "added": len(fresh)}


@router.get("/organisations/{org}/supply")
async def projects(org: UUID, ctx: User):
    await ctx.feature("business_matching")
    await ctx.require(org, "org.read")
    return await ctx.db.all("""select project, min(country_code::text) as country_code, min(place) as place, count(*) as items, count(*) filter (where state = 'met') as met, max(created_at) as created_at
        from business_needs where organisation_id = %(o)s and project is not null group by project order by max(created_at) desc limit 100""", o=org)


@router.get("/organisations/{org}/supply/project")
async def project(org: UUID, name: Annotated[str, Query(min_length=3, max_length=120)], ctx: User, abroad: bool = False):
    """Every thing the project needs, each with the three businesses that fit it best."""
    await ctx.feature("business_matching")
    await ctx.require(org, "network.request")
    needs: list[dict[str, Any]] = await ctx.db.all(f"select {MINE} from business_needs n where n.organisation_id = %(o)s and n.project = %(p)s order by n.created_at, n.id", o=org, p=name)  # noqa: S608
    if not needs:
        raise not_found("This project")
    found = await top_for_each_need(ctx, org, [n["id"] for n in needs], abroad=abroad)
    for n in needs:
        n["matches"] = [m for m in found if m["need"]["id"] == n["id"]]
    return {"project": name, "items": needs}
