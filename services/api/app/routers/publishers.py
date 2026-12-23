"""Official bodies post, change and cancel their own notices, by hand, from a spreadsheet or from their own system."""
import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Annotated, Any, Literal
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import APIRouter, Header, Request
from pydantic import Field, StringConstraints

from ..context import Ctx, Public, User, write_audit
from ..db import Db
from ..errors import ApiError, conflict, forbidden, invalid, not_found
from ..notify import notify, notify_org
from .common import In, Reason, Short, Url
from .integrations import api_key
from .opportunities import OppIn, _children, _columns

router = APIRouter(tags=["official publishers"])
partner = APIRouter(prefix="/partner/v1", tags=["partner API"])


class PostIn(OppIn):
    source_id: None = None  # type: ignore[assignment]
    external_id: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)] | None = None
    note: Short | None = None  # what changed, shown to people who saved the listing


def on_domain(url: str, domains: list[str]) -> bool:
    host = (urlsplit(url).hostname or "").lower().rstrip(".")
    return any(host == d or host.endswith("." + d) for d in domains)


async def _publisher(ctx: Ctx, org: UUID) -> dict[str, Any]:
    await ctx.feature("official_publishers")
    async with ctx.db.system() as db:
        o = await db.one("select id, name, country_code, publisher_domains, publisher_set_by, publisher_until, app.official_publisher(id) as ok from organisations where id = %(o)s", o=org)
    if not o or not o["ok"]:
        raise forbidden("Afrivexis has not confirmed this organisation as an official body yet. Send the listing for review instead.")
    return o


async def save(ctx: Ctx, org: dict[str, Any], body: PostIn, uid: UUID | None, oid: UUID | None = None) -> dict[str, Any]:
    """Creates a notice, or changes the one with the same number. Every change is kept and told to people who saved it."""
    if body.country_code != org["country_code"]:
        raise forbidden("An official body can only post for its own country.")
    if not on_domain(body.source_url, org["publisher_domains"]):
        raise invalid("source_url", "Link to the notice on your official website: " + ", ".join(org["publisher_domains"]))
    if body.closes_at and body.closes_at.tzinfo and body.closes_at <= datetime.now(UTC):
        raise invalid("closes_at", "The closing time has already passed.")
    vals = _columns(body)
    vals.pop("note", None)
    now = datetime.now(UTC)
    async with ctx.db.system() as db:
        vals |= {"source_id": await db.val("select id from data_sources where code = 'official'"), "buyer_name": body.buyer_name or org["name"], "last_checked_at": now, "confidence": "high", "accepts_applications": False}  # people always apply through the official channel
        old = await db.one("select * from opportunities where submitted_by_org = %(o)s and official and (id = %(i)s or (%(e)s::text is not null and external_id = %(e)s)) for update", o=org["id"], i=oid, e=body.external_id)
        if oid and not old:
            raise not_found("This notice")
        if not old:
            row = await db.insert("opportunities", "id, ref, status", **vals, status="verified_active", official=True, submitted_by_org=org["id"], created_by=uid, verified_at=now, verified_by=org["publisher_set_by"])
            await _children(ctx, row["id"], body)
            await write_audit(db, {"id": uid, "account_kind": "customer"} if uid else None, org["id"], "official.published", target=("opportunity", row["id"]), changes={"title": body.title})
            return {**row, "created": True}
        if old["status"] in ("cancelled", "suspended", "archived"):
            raise conflict("not_open", f"This notice is {old['status']} and cannot be changed.")
        changes = {k: [old[k], v] for k, v in vals.items() if k in old and k not in ("last_checked_at", "confidence") and str(old[k]) != str(v) and not (isinstance(old[k], Decimal) and v is not None and float(old[k]) == float(v))}
        await db.update("opportunities", {"id": old["id"]}, {**vals, "status": "verified_active"}, "id")
        await _children(ctx, old["id"], body, replace=True)
        if changes:
            await db.run("insert into opportunity_history (opportunity_id, from_status, to_status, note, changes, actor_id) values (%(i)s, %(f)s, 'verified_active', %(n)s, %(c)s::text::jsonb, %(u)s)", i=old["id"], f=old["status"], n=body.note or "Changed by the official body", c=json.dumps(changes, default=str), u=uid)
            await write_audit(db, {"id": uid, "account_kind": "customer"} if uid else None, org["id"], "official.changed", target=("opportunity", old["id"]), changes={"fields": sorted(changes)})
            if {"closes_at", "title", "eligibility", "submission_instructions", "submission_method"} & set(changes):
                await _tell(db, old["id"], f"Changed: {body.title}", body.note or ("The closing date changed. " if "closes_at" in changes else "") + "Open the listing to see what is different.", f"official:{old['id']}:{now.isoformat()}")
        return {"id": old["id"], "ref": old["ref"], "status": "verified_active", "created": False, "changed": sorted(changes)}


async def _tell(db: Db, oid: UUID, title: str, body: str, key: str) -> None:
    for w in await db.all("select distinct user_id from saved_opportunities where opportunity_id = %(i)s and stage not in ('dismissed','not_won','withdrawn')", i=oid):
        await notify(db, w["user_id"], "opportunity_changes", title[:180], body, f"/opportunities/{oid}", key)


@router.get("/organisations/{org}/official")
async def mine(org: UUID, ctx: User):
    await ctx.require(org, "opps.submit")
    async with ctx.db.system() as db:
        o = await db.one("select institution_type, institution_status, publisher_domains, publisher_until, app.official_publisher(id) as confirmed from organisations where id = %(o)s", o=org)
        notices = await db.all("select o.id, o.ref, o.external_id, o.title, o.category, o.type, app.effective_status(o.status, o.closes_at) as status, o.closes_at, o.updated_at, (select count(*) from saved_opportunities s where s.opportunity_id = o.id and s.stage <> 'dismissed') as saved, (select count(*) from awards a where a.opportunity_id = o.id) as awards from opportunities o where o.submitted_by_org = %(o)s and o.official order by o.updated_at desc limit 500", o=org)
    return {**(o or {}), "notices": notices}


@router.post("/organisations/{org}/official", status_code=201)
async def post(org: UUID, body: PostIn, ctx: User):
    await ctx.require(org, "opps.submit")
    await ctx.limit("official_post", 300, 86400)
    return await save(ctx, await _publisher(ctx, org), body, ctx.uid)


@router.put("/organisations/{org}/official/{oid}")
async def change(org: UUID, oid: UUID, body: PostIn, ctx: User):
    await ctx.require(org, "opps.submit")
    return await save(ctx, await _publisher(ctx, org), body, ctx.uid, oid)


class ManyIn(In):
    rows: Annotated[list[dict[str, Any]], Field(min_length=1, max_length=200)]
    publish: bool = False  # false only checks the rows


@router.post("/organisations/{org}/official/import")
async def many(org: UUID, body: ManyIn, ctx: User):
    """Rows from a spreadsheet. All must be right before any is published."""
    from pydantic import ValidationError
    await ctx.require(org, "opps.submit")
    await ctx.limit("official_import", 20, 3600)
    o = await _publisher(ctx, org)
    good, problems, seen = [], [], set()
    for n, raw in enumerate(body.rows, 1):
        try:
            p = PostIn.model_validate({"buyer_name": o["name"], "country_code": o["country_code"], **{k: v for k, v in raw.items() if v not in (None, "")}})
            if not p.external_id:
                raise invalid("external_id", "Give each row its own number, so a second upload updates it and does not repeat it.")
            if p.external_id in seen:
                raise invalid("external_id", "This number is used twice in the file.")
            seen.add(p.external_id)
            if not on_domain(p.source_url, o["publisher_domains"]):
                raise invalid("source_url", "Link to the notice on your official website.")
            if p.closes_at and p.closes_at <= datetime.now(UTC) if p.closes_at and p.closes_at.tzinfo else False:
                raise invalid("closes_at", "The closing time has already passed.")
            if p.country_code != o["country_code"]:
                raise invalid("country_code", "Use your own country.")
            _columns(p)
            good.append(p)
        except ValidationError as e:
            problems += [{"row": n, "field": ".".join(str(x) for x in err["loc"]), "problem": err["msg"].removeprefix("Value error, ")} for err in e.errors()]
        except ApiError as e:
            problems += [{"row": n, "field": k, "problem": v} for k, v in (e.fields or {"row": e.message}).items()]
    if problems or not body.publish:
        return {"published": False, "ready": len(good), "problems": problems}
    done = [await save(ctx, o, p, ctx.uid) for p in good]
    return {"published": True, "created": sum(d["created"] for d in done), "updated": sum(not d["created"] for d in done), "problems": []}


class CancelIn(In):
    reason: Reason


@router.post("/organisations/{org}/official/{oid}/cancel")
async def cancel(org: UUID, oid: UUID, body: CancelIn, ctx: User):
    await ctx.require(org, "opps.submit")
    async with ctx.db.system() as db:
        o = await db.one("select id, title, status from opportunities where id = %(i)s and submitted_by_org = %(o)s and official for update", i=oid, o=org)
        if not o:
            raise not_found("This notice")
        if o["status"] == "cancelled":
            return {"ok": True}
        await db.val("select set_config('app.note', %(n)s, true)", n=body.reason)
        await db.run("update opportunities set status = 'cancelled', last_checked_at = now() where id = %(i)s", i=oid)
        await _tell(db, oid, f"Cancelled: {o['title']}", body.reason, f"official:{oid}:cancelled")
    await ctx.audit("official.cancelled", org=org, target=("opportunity", oid), reason=body.reason)
    return {"ok": True}


class AwardIn(In):
    winner_name: Short
    amount: Annotated[Decimal, Field(ge=0, le=10**15)] | None = None
    currency: Annotated[str, Field(pattern="^[A-Z]{3}$")] | None = None
    awarded_on: date
    notice_url: Url | None = None


@router.post("/organisations/{org}/official/{oid}/awards", status_code=201)
async def award(org: UUID, oid: UUID, body: AwardIn, ctx: User):
    """Publishing who won builds trust, and helps people see false award letters."""
    await ctx.require(org, "opps.submit")
    p = await _publisher(ctx, org)
    if (body.amount is None) != (body.currency is None):
        raise invalid("currency", "Give the amount and its currency together.")
    if body.awarded_on > date.today():
        raise invalid("awarded_on", "Record an award after it is made.")
    if body.notice_url and not on_domain(body.notice_url, p["publisher_domains"]):
        raise invalid("notice_url", "Link to your official website.")
    async with ctx.db.system() as db:
        o = await db.one("select title, closes_at, status from opportunities where id = %(i)s and submitted_by_org = %(o)s and official", i=oid, o=org)
        if not o:
            raise not_found("This notice")
        if o["status"] == "cancelled" or (o["closes_at"] and o["closes_at"] > datetime.now(UTC)):
            raise conflict("still_open", "Record an award after the notice closes.")
        row = await db.insert("awards", opportunity_id=oid, created_by=ctx.uid, **body.model_dump())
        await _tell(db, oid, f"Awarded: {o['title']}", f"Awarded to {body.winner_name}.", f"official:{oid}:award:{row['id']}")
        # Tell the winner to open its job record, but only when one business here has exactly this name.
        found = await db.all("select id from organisations where lower(trim(name)) = lower(trim(%(n)s)) and status = 'active' and id <> %(o)s limit 2", n=body.winner_name, o=org) if await ctx.on("projects") else []
        if len(found) == 1:
            await notify_org(db, found[0]["id"], "projects.manage", "projects", f"Did you win this? {o['title']}", "The buyer published a winner with your name. If it is you, open a job record and agree the dates.", f"/orgs/{found[0]['id']}/projects/new?from={oid}", f"job-award:{oid}")
    await ctx.audit("official.awarded", org=org, target=("opportunity", oid), changes={"winner": body.winner_name})
    return row


# ---------- Staff confirm who is official ----------
class GrantIn(In):
    domains: Annotated[list[Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, pattern=r"^([A-Za-z0-9-]+\.)+[A-Za-z]{2,}$")]], Field(max_length=5)]
    months: Annotated[int, Field(ge=1, le=12)] = 12
    evidence: Reason  # who was contacted, and how their identity was confirmed
    allow: bool = True


@router.put("/admin/organisations/{org}/official-publisher")
async def grant(org: UUID, body: GrantIn, ctx: User):
    await ctx.require_staff("institutions.approve")
    async with ctx.db.system() as db:
        o = await db.one("select kind, institution_status, status from organisations where id = %(o)s and app.staff_in('institutions.approve', country_code) for update", o=org)
        if not o:
            raise not_found("This organisation")
        if body.allow and (o["kind"] != "institution" or o["institution_status"] != "approved" or o["status"] != "active"):
            raise conflict("approve_first", "Approve the institution first.")
        if body.allow and not body.domains:
            raise invalid("domains", "Add the body’s official web address.")
        if await db.val("select 1 from organisation_members where organisation_id = %(o)s and user_id = %(u)s and status = 'active'", o=org, u=ctx.uid):
            raise forbidden("Someone outside the organisation must decide this.")
        until = date.today() + timedelta(days=30 * body.months) if body.allow else None
        await db.update("organisations", {"id": org}, {"publisher_domains": body.domains if body.allow else [], "publisher_until": until, "publisher_set_by": ctx.uid, "publisher_evidence": body.evidence}, "id")
    await ctx.audit("official.confirmed" if body.allow else "official.removed", org=org, target=("organisation", org), changes={"domains": body.domains, "until": until}, reason=body.evidence)
    await notify_org(ctx.db, org, "opps.submit", "verification", "You can now publish official notices" if body.allow else "Direct publishing was switched off", f"This lasts until {until:%d %B %Y}. Link every notice to your official website." if until else "Your notices now go to our team for review.", f"/orgs/{org}/official")
    return {"until": until}


# ---------- A government system can post by itself ----------
@partner.post("/notices", status_code=201)
async def system_post(request: Request, body: PostIn, ctx: Public, x_api_key: Annotated[str | None, Header()] = None):
    """Send the same `external_id` again to change a notice."""
    key = await api_key(request, x_api_key, "notices:write")
    if not body.external_id:
        raise invalid("external_id", "Send your own number for this notice.")
    return await save(ctx, await _publisher(ctx, key["organisation_id"]), body, None)


class SystemCancel(In):
    external_id: Short
    action: Literal["cancel"] = "cancel"
    reason: Reason


@partner.post("/notices/cancel")
async def system_cancel(request: Request, body: SystemCancel, ctx: Public, x_api_key: Annotated[str | None, Header()] = None):
    key = await api_key(request, x_api_key, "notices:write")
    async with ctx.db.system() as db:
        await db.val("select set_config('app.note', %(n)s, true)", n=body.reason)
        o = await db.one("update opportunities set status = 'cancelled', last_checked_at = now() where submitted_by_org = %(o)s and official and external_id = %(e)s returning id, title", o=key["organisation_id"], e=body.external_id)
        if not o:
            raise not_found("This notice")
        await _tell(db, o["id"], f"Cancelled: {o['title']}", body.reason, f"official:{o['id']}:cancelled")
        await write_audit(db, None, key["organisation_id"], "official.cancelled", target=("opportunity", o["id"]), reason=body.reason)
    return {"ok": True}
