"""Results people report: contracts won, money raised, jobs. Reported and confirmed figures are never mixed."""
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import Field

from ..context import Ctx, Public, User
from ..errors import conflict, forbidden, invalid, not_found
from ..notify import notify
from .common import In, Page, Reason, Short, Size

router = APIRouter(tags=["results"])
KINDS = {"contract_won": "Contracts won", "sale": "Sales", "export_deal": "Export deals", "money_raised": "Money raised", "jobs_created": "Jobs created", "job_found": "People who found work", "business_registered": "Businesses registered"}
COLS = "r.id, r.kind, r.happened_on, r.amount, r.currency, r.people, r.jobs_kind, r.title, r.note, r.helped, r.opportunity_id, r.rfq_id, r.interest_id, r.count_publicly, r.check_status, r.evidence, r.checked_at, r.check_note, r.created_at"


class ResultIn(In):
    kind: Literal["contract_won", "sale", "export_deal", "money_raised", "jobs_created", "job_found", "business_registered"]
    happened_on: date
    amount: Annotated[Decimal, Field(gt=0, le=10**13)] | None = None
    currency: Annotated[str, Field(pattern="^[A-Z]{3}$")] | None = None
    people: Annotated[int, Field(gt=0, le=100000)] | None = None
    jobs_kind: Literal["permanent", "temporary"] | None = None
    title: Short
    note: Reason | None = None
    helped: Literal["yes", "partly", "no"]
    opportunity_id: UUID | None = None
    rfq_id: UUID | None = None
    interest_id: UUID | None = None
    count_publicly: bool = False


async def _add(ctx: Ctx, body: ResultIn, org: UUID | None) -> Any:
    await ctx.feature("results")
    if body.happened_on > date.today():
        raise invalid("happened_on", "Record a result after it happens.")
    if (body.amount is None) != (body.currency is None):
        raise invalid("currency", "Give the amount and its currency together.")
    if body.kind == "jobs_created" and not body.people:
        raise invalid("people", "Say how many jobs.")
    for table, key in (("opportunities", body.opportunity_id), ("rfqs", body.rfq_id), ("investment_interests", body.interest_id)):
        if key and not await ctx.db.val(f"select 1 from {table} where id = %(k)s", k=key):  # noqa: S608
            raise not_found("The linked record")
    row = await ctx.db.insert("results", **body.model_dump(), organisation_id=org, user_id=None if org else ctx.uid, created_by=ctx.uid)
    await ctx.audit("result.recorded", org=org, target=("result", row["id"]), changes={"kind": body.kind})
    return row


@router.get("/organisations/{org}/results")
async def org_results(org: UUID, ctx: User):
    await ctx.require(org, "org.read")
    return await ctx.db.all(f"select {COLS} from results r where r.organisation_id = %(o)s order by r.happened_on desc", o=org)  # noqa: S608


@router.post("/organisations/{org}/results", status_code=201)
async def add_org_result(org: UUID, body: ResultIn, ctx: User):
    await ctx.require(org, "opps.team")
    return await _add(ctx, body, org)


@router.get("/me/results")
async def my_results(ctx: User):
    return await ctx.db.all(f"select {COLS} from results r where r.user_id = %(u)s order by r.happened_on desc", u=ctx.uid)  # noqa: S608


@router.post("/me/results", status_code=201)
async def add_my_result(body: ResultIn, ctx: User):
    return await _add(ctx, body, None)


async def _own(ctx: Ctx, rid: UUID) -> dict[str, Any]:
    r = await ctx.db.one("select * from results where id = %(r)s", r=rid)
    if not r or not (r["user_id"] == ctx.uid or (r["organisation_id"] and await ctx.can(r["organisation_id"], "opps.team"))):
        raise not_found("This result")
    return r


@router.delete("/results/{rid}")
async def drop(rid: UUID, ctx: User):
    r = await _own(ctx, rid)
    await ctx.db.run("delete from results where id = %(r)s", r=rid)
    await ctx.audit("result.deleted", org=r["organisation_id"], target=("result", rid))
    return {"ok": True}


class AskCheck(In):
    evidence: Reason


@router.post("/results/{rid}/check")
async def ask_check(rid: UUID, body: AskCheck, ctx: User):
    """Sharing for a check is a choice. Until then staff cannot see the result."""
    r = await _own(ctx, rid)
    if r["check_status"] in ("waiting", "confirmed"):
        raise conflict("already", "This result was already sent for a check.")
    async with ctx.db.system() as db:
        await db.run("update results set check_status = 'waiting', evidence = %(e)s, checked_by = null, checked_at = null, check_note = null where id = %(r)s", e=body.evidence, r=rid)
    await ctx.audit("result.check_requested", org=r["organisation_id"], target=("result", rid))
    return {"ok": True}


@router.get("/desk/results")
async def to_check(ctx: User, status: Literal["waiting", "confirmed", "not_confirmed"] = "waiting", page: Page = 1, size: Size = 30):
    await ctx.require_staff("impact.record")
    data = await ctx.db.page(f"select {COLS}, r.organisation_id, r.user_id, count(*) over() as total_ from results r where r.check_status = %(s)s order by r.updated_at", page, size, s=status)  # noqa: S608
    async with ctx.db.system() as db:
        for r in data["items"]:
            r["who"] = await db.val("select coalesce((select name from organisations where id = %(o)s), (select display_name from users where id = %(u)s))", o=r["organisation_id"], u=r["user_id"])
    return data


class DecideIn(In):
    confirmed: bool
    note: Reason


@router.post("/desk/results/{rid}")
async def decide(rid: UUID, body: DecideIn, ctx: User):
    await ctx.require_staff("impact.record")
    r = await ctx.db.one("select * from results where id = %(r)s and check_status = 'waiting'", r=rid)
    if not r:
        raise not_found("This result")
    if r["created_by"] == ctx.uid:
        raise forbidden("Someone else must check a result you recorded.")
    async with ctx.db.system() as db:
        await db.run("update results set check_status = %(s)s, checked_by = %(u)s, checked_at = now(), check_note = %(n)s where id = %(r)s", s="confirmed" if body.confirmed else "not_confirmed", u=ctx.uid, n=body.note, r=rid)
    await ctx.audit("result.checked", org=r["organisation_id"], target=("result", rid), changes={"confirmed": body.confirmed}, reason=body.note)
    await notify(ctx.db, r["created_by"], "account", "We confirmed your result" if body.confirmed else "We could not confirm your result", body.note, f"/orgs/{r['organisation_id']}/results" if r["organisation_id"] else "/impact/results", email=False)
    return {"ok": True}


@router.get("/results/summary")
async def summary(ctx: Public, period_start: date | None = None, period_end: date | None = None, country: str | None = None):
    """Only results whose owner agreed to be counted. Groups smaller than five are hidden."""
    await ctx.feature("results")
    a, b = period_start or date(date.today().year, 1, 1), period_end or date.today()
    async with ctx.db.system() as db:
        rows = await db.all("""select r.kind, r.check_status = 'confirmed' as confirmed, count(*) as results, count(distinct coalesce(r.organisation_id, r.user_id)) as owners, sum(r.people) as people
            from results r left join organisations o on o.id = r.organisation_id left join user_profiles p on p.user_id = r.user_id
            where r.count_publicly and r.helped <> 'no' and r.happened_on between %(a)s and %(b)s and (%(c)s::text is null or coalesce(o.country_code, p.country_code) = %(c)s) group by 1, 2""", a=a, b=b, c=country)
        money = await db.all("""select r.kind, r.check_status = 'confirmed' as confirmed, r.currency, sum(r.amount) as total, count(distinct coalesce(r.organisation_id, r.user_id)) as owners from results r left join organisations o on o.id = r.organisation_id left join user_profiles p on p.user_id = r.user_id
            where r.amount is not null and r.count_publicly and r.helped <> 'no' and r.happened_on between %(a)s and %(b)s and (%(c)s::text is null or coalesce(o.country_code, p.country_code) = %(c)s) group by 1, 2, 3""", a=a, b=b, c=country)
    out = []
    for k, name in KINDS.items():
        item: dict[str, Any] = {"kind": k, "name": name}
        for label, yes in (("confirmed", True), ("reported", False)):
            r = next((x for x in rows if x["kind"] == k and x["confirmed"] is yes), None)
            small = bool(r and r["owners"] < 5)
            item[label] = {"results": 0 if not r else None if small else r["results"], "people": None if not r or small else r["people"], "small": small,
                           "money": [{"currency": m["currency"], "total": m["total"]} for m in money if m["kind"] == k and m["confirmed"] is yes and m["owners"] >= 5]}
        out.append(item)
    return {"period_start": a, "period_end": b, "results": out, "made_at": datetime.now(UTC), "note": "Confirmed means our team saw evidence. Reported means the owner told us. Results that Afrivexis did not help with are left out."}
