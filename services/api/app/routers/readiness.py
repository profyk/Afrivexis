"""Is this business ready to tender? Compares its recorded documents with what buyers usually ask for."""
from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter

from ..context import Public, User
from ..errors import not_found
from ..matching import KINDS, details
from .common import In, Reason, Short, Url, need_plan

router = APIRouter(tags=["readiness"])
NOTE = "This compares the documents you recorded with a usual list. It does not confirm that you qualify. Each notice sets its own rules, so read it in full."


def state(papers: list[dict[str, Any]], needed_on: date, today: date) -> dict[str, Any]:
    """The best document of one kind, judged on the day the buyer will look at it."""
    if not papers:
        return {"state": "missing", "document": None}
    best = max(papers, key=lambda p: p["valid_until"] or date.max)
    end = best["valid_until"]
    s = "check_date" if not end else "expired" if end < today else "expires_first" if end < needed_on else "expiring" if end <= needed_on + timedelta(days=30) else "ready"
    return {"state": s, "document": {"id": best["id"], "name": best["name"], "valid_until": end}}


@router.get("/readiness")
async def usual(ctx: Public, country: str = "ZA"):
    await ctx.feature("readiness")
    return {"items": await ctx.db.all("select id, kind, title, guidance, official_url, needed, sector_id, per_bid, checked_on from readiness_items where active and country_code = %(c)s order by sort", c=country.upper()), "note": NOTE}


@router.get("/organisations/{org}/readiness")
async def check(org: UUID, ctx: User, opportunity_id: UUID | None = None):
    await ctx.feature("readiness")
    await ctx.require(org, "docs.read")
    await need_plan(ctx, "readiness", "The readiness check comes with the Professional and Business plans.", org=org)
    o = await ctx.db.one("select country_code from organisations where id = %(o)s", o=org)
    opp, reqs, sectors = None, [], set()
    today = date.today()
    if opportunity_id:
        opp = await ctx.db.one("select id, title, country_code, closes_at, category from opportunities where id = %(i)s and app.opp_public(status)", i=opportunity_id)
        if not opp:
            raise not_found("This opportunity")
        s, r = await details(ctx.db, [opp["id"]])
        reqs = r[opp["id"]]
        sectors = {x["id"] for x in s[opp["id"]]} | {x["parent_id"] for x in s[opp["id"]]}
    else:
        sectors = {x for r in await ctx.db.all("select s.id, s.parent_id from company_sectors c join sectors s on s.id = c.sector_id where c.organisation_id = %(o)s", o=org) for x in (r["id"], r["parent_id"])}
    needed_on = max(opp["closes_at"].astimezone(UTC).date(), today) if opp and opp["closes_at"] else today
    papers: dict[str, list[dict[str, Any]]] = {}
    for p in await ctx.db.all("select id, kind, name, valid_until from compliance_items where organisation_id = %(o)s", o=org):
        papers.setdefault(p["kind"], []).append(p)
    asked = {}
    for r in reqs:
        kind = next((v for k, v in KINDS.items() if k in r["description"].lower() + " "), None)
        if kind:
            asked[kind] = r["description"]
    rows = []
    for i in await ctx.db.all("select id, kind, title, guidance, official_url, needed, sector_id, per_bid, checked_on from readiness_items where active and country_code = %(c)s order by sort", c=(opp or o)["country_code"]):
        if i["sector_id"] and i["sector_id"] not in sectors and i["kind"] not in asked:
            continue
        rows.append({**i, "asked_for": asked.get(i["kind"]), **({"state": "each_bid", "document": None} if i["per_bid"] else state(papers.get(i["kind"], []), needed_on, today))})
    must = [r for r in rows if not r["per_bid"] and (r["needed"] == "usually" or r["asked_for"])]
    good = [r for r in must if r["state"] in ("ready", "expiring")]
    days = (opp["closes_at"] - datetime.now(UTC)).days if opp and opp["closes_at"] else None
    return {"opportunity": opp, "needed_on": needed_on, "days_left": days, "items": rows, "ready": len(good), "of": len(must), "also_asked": [r["description"] for r in reqs if r["description"] not in asked.values()], "note": NOTE}


# ---------- Staff keep the list right ----------
class ItemIn(In):
    country_code: Short
    kind: Short
    title: Short
    guidance: Reason
    official_url: Url | None = None
    needed: Literal["usually", "sometimes"]
    sector_id: UUID | None = None
    per_bid: bool = False
    active: bool = True
    sort: int = 0
    checked_today: bool = False


@router.get("/desk/readiness")
async def all_items(ctx: User):
    await ctx.require_staff("content.edit")
    return await ctx.db.all("select r.*, p.display_name as checked_by_name from readiness_items r left join people p on p.id = r.checked_by order by country_code, sort")


async def _save(body: ItemIn, ctx: User, iid: UUID | None) -> Any:
    await ctx.require_staff("content.edit")
    vals = body.model_dump(exclude={"checked_today"})
    if body.checked_today:
        vals |= {"checked_by": ctx.uid, "checked_on": date.today()}
    row = await ctx.db.update("readiness_items", {"id": iid}, vals, "id") if iid else await ctx.db.insert("readiness_items", **vals)
    if not row:
        raise not_found("This item")
    await ctx.audit("readiness.saved", target=("readiness_item", iid or row["id"]), changes={"title": body.title, "checked": body.checked_today})
    return {"id": iid or row["id"]}


@router.post("/desk/readiness", status_code=201)
async def add_item(body: ItemIn, ctx: User):
    return await _save(body, ctx, None)


@router.put("/desk/readiness/{iid}")
async def edit_item(iid: UUID, body: ItemIn, ctx: User):
    return await _save(body, ctx, iid)
