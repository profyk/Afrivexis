"""Requests for quotation, quotations and outcomes."""
import hashlib
import json
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Header
from pydantic import Field

from .. import projects as jobs
from ..context import Ctx, User
from ..errors import ApiError, conflict, forbidden, invalid, not_found
from ..forbidden import refuse
from ..jobs import queue_webhooks
from ..notify import notify_org
from ..scam import warnings
from .common import In, Page, Reason, Short, Size, Text, entitlement

router = APIRouter(tags=["requests for quotation"])


class ItemIn(In):
    description: Short
    quantity: Annotated[Decimal, Field(gt=0, le=10**9)]
    unit: Short = "each"


class RfqIn(In):
    title: Short
    description: Text
    visibility: Literal["public", "invited"] = "invited"
    international: bool = False  # whether checked sellers outside Africa may quote as well
    country_code: str
    delivery: Literal["supplier_delivers", "buyer_collects", "separate_transport"] = "supplier_delivers"
    delivery_location: str | None = None
    collect_from: str | None = None
    delivery_terms: str | None = None
    quality_requirements: str | None = None
    currency: Annotated[str, Field(pattern="^[A-Z]{3}$")]
    closes_at: datetime | None = None
    sectors: list[UUID] = []
    items: Annotated[list[ItemIn], Field(min_length=1, max_length=200)]


async def once(ctx: Ctx, key: str | None, route: str, body: In) -> Any:
    """Returns the first answer when a phone on a weak connection sends the same request twice."""
    if not key:
        return None
    digest = hashlib.sha256(body.model_dump_json().encode()).hexdigest()
    async with ctx.db.system() as db:
        new = await db.val("insert into idempotency_keys (user_id, key, route, body_hash) values (%(u)s, %(k)s, %(r)s, %(h)s) on conflict do nothing returning key", u=ctx.uid, k=key[:100], r=route, h=digest)
        if new:
            return None
        old = await db.one("select * from idempotency_keys where user_id = %(u)s and key = %(k)s", u=ctx.uid, k=key[:100])
    if not old or old["route"] != route or old["body_hash"] != digest:
        raise conflict("key_reused", "This idempotency key was used for a different request.")
    return old["response"]


async def remember(ctx: Ctx, key: str | None, response: dict[str, Any]) -> dict[str, Any]:
    if key:
        async with ctx.db.system() as db:
            await db.run("update idempotency_keys set response = %(r)s::text::jsonb where user_id = %(u)s and key = %(k)s", r=json.dumps(response, default=str), u=ctx.uid, k=key[:100])
    return response


async def _rfq(ctx: Ctx, rid: UUID, buyer: bool = False, lock: bool = False) -> dict[str, Any]:
    if lock:  # before reading, so that two people who act at the same moment both see what the other did
        async with ctx.db.system() as db:
            await db.val("select 1 from rfqs where id = %(r)s for update", r=rid)
    r = await ctx.db.one("select *, status as stored_status, case when status = 'open' and closes_at <= now() then 'closed' else status end as status from rfqs where id = %(r)s", r=rid)
    if not r:
        raise not_found("This request for quotation")
    if buyer and not await ctx.can(r["organisation_id"], "rfq.manage"):
        raise not_found("This request for quotation")
    return r


async def _may_quote(ctx: Ctx, r: dict[str, Any], org: UUID) -> None:
    """African suppliers may always answer. A seller from abroad needs the buyer's yes, a valid company check and a plan."""
    async with ctx.db.system() as db:
        o = await db.one("select international, app.may_sell_here(id) as open from organisations where id = %(o)s", o=org)
    if o and o["international"]:
        if not r["international"]:
            raise forbidden("The buyer asked for African suppliers only.")
        if not o["open"]:
            raise forbidden("Finish your company check and your plan before you quote.")


def _allowed(body: RfqIn) -> None:
    """Nobody may ask for things that nobody may offer."""
    refuse("title", body.title)
    refuse("description", body.description, body.quality_requirements)
    refuse("items", *(i.description for i in body.items))


async def _children(ctx: Ctx, rid: UUID, body: RfqIn) -> None:
    await ctx.db.run("delete from rfq_items where rfq_id = %(r)s", r=rid)
    await ctx.db.run("delete from rfq_sectors where rfq_id = %(r)s", r=rid)
    for i, x in enumerate(body.items):
        await ctx.db.insert("rfq_items", rfq_id=rid, sort=i, **x.model_dump())
    await ctx.db.run("insert into rfq_sectors select %(r)s, id from sectors where id = any(%(s)s)", r=rid, s=body.sectors)


# ---------- Buyer ----------
@router.get("/organisations/{org}/rfqs")
async def mine(org: UUID, ctx: User):
    await ctx.require(org, "rfq.manage")
    return await ctx.db.all("""select r.id, r.ref, r.title, r.visibility, case when r.status = 'open' and r.closes_at <= now() then 'closed' else r.status end as status, r.closes_at, r.currency, r.created_at,
        (select count(*) from rfq_invitations i where i.rfq_id = r.id) as invited, (select count(*) from quotations q where q.rfq_id = r.id and q.status not in ('draft','withdrawn')) as quotations,
        (select count(*) from clarifications c where c.rfq_id = r.id and c.answer is null) as questions from rfqs r where r.organisation_id = %(o)s order by r.created_at desc""", o=org)


@router.post("/organisations/{org}/rfqs", status_code=201)
async def create(org: UUID, body: RfqIn, ctx: User, idempotency_key: Annotated[str | None, Header()] = None):
    await ctx.feature("rfqs")
    await ctx.require(org, "rfq.manage")
    _allowed(body)
    if done := await once(ctx, idempotency_key, f"rfq:{org}", body):
        return done
    row = await ctx.db.insert("rfqs", "id, ref, status", organisation_id=org, created_by=ctx.uid, **body.model_dump(exclude={"items", "sectors"}))
    await _children(ctx, row["id"], body)
    await ctx.audit("rfq.created", org=org, target=("rfq", row["id"]))
    return await remember(ctx, idempotency_key, row)


@router.post("/rfqs/{rid}/transport", status_code=201)
async def transport(rid: UUID, ctx: User):
    """Starts a second request to transport companies for the same goods. The buyer checks it before sending."""
    r = await _rfq(ctx, rid, buyer=True, lock=True)
    if r["status"] in ("cancelled", "no_award"):
        raise conflict("not_open", "This request is no longer open.")
    if old := await ctx.db.one("select id, ref, status from rfqs where goods_rfq_id = %(r)s and status <> 'cancelled'", r=rid):
        return old
    row = await ctx.db.insert("rfqs", "id, ref, status", organisation_id=r["organisation_id"], created_by=ctx.uid, goods_rfq_id=rid, title=f"Transport for: {r['title']}"[:200], country_code=r["country_code"], currency=r["currency"], closes_at=r["closes_at"], visibility=r["visibility"], international=r["international"],
        description=f"Collect the goods listed below and deliver them.\nCollect from: {r['collect_from'] or 'to be confirmed'}\nDeliver to: {r['delivery_location'] or 'to be confirmed'}\nAdd the weight, size and collection date before you send this request.", collect_from=r["collect_from"], delivery_location=r["delivery_location"])
    await ctx.db.run("insert into rfq_items (rfq_id, description, quantity, unit, sort) select %(n)s, description, quantity, unit, sort from rfq_items where rfq_id = %(r)s", n=row["id"], r=rid)
    await ctx.db.run("insert into rfq_sectors select %(n)s, id from sectors where code = 'logistics'", n=row["id"])
    await ctx.audit("rfq.transport_started", org=r["organisation_id"], target=("rfq", row["id"]))
    return row


@router.put("/rfqs/{rid}")
async def edit(rid: UUID, body: RfqIn, ctx: User):
    r = await _rfq(ctx, rid, buyer=True, lock=True)
    if r["status"] != "draft":
        raise conflict("published", "A published request cannot be changed. Answer a question to clarify it, or cancel it and make a new one.")
    _allowed(body)
    await ctx.db.update("rfqs", {"id": rid}, body.model_dump(exclude={"items", "sectors"}), "id")
    await _children(ctx, rid, body)
    await ctx.audit("rfq.edited", org=r["organisation_id"], target=("rfq", rid))
    return {"ok": True}


class InviteIn(In):
    organisation_ids: Annotated[list[UUID], Field(min_length=1, max_length=50)]


async def _tell_invited(ctx: Ctx, r: dict[str, Any], orgs: list[UUID]) -> None:
    for o in orgs:
        await notify_org(ctx.db, o, "quote.manage", "rfqs", f"You are invited to quote: {r['title']}", f"Closes {r['closes_at']:%d %B %Y %H:%M} UTC", f"/rfqs/{r['id']}", f"rfq-invite:{r['id']}:{o}")
        await queue_webhooks(ctx.db, "rfq.invited", {"id": r["id"], "ref": r["ref"], "title": r["title"], "closes_at": r["closes_at"]}, o)


@router.post("/rfqs/{rid}/invitations", status_code=201)
async def invite(rid: UUID, body: InviteIn, ctx: User):
    r = await _rfq(ctx, rid, buyer=True)
    if r["status"] not in ("draft", "open"):
        raise conflict("not_open", "This request is no longer open.")
    async with ctx.db.system() as db:
        good = [x["id"] for x in await db.all("select id from public_companies where id = any(%(i)s) and supplies and id <> %(o)s and (%(all)s or not international)", i=body.organisation_ids, o=r["organisation_id"], all=r["international"])]
    if not good:
        raise not_found("A published supplier who may quote")
    added = [o for o in good if await ctx.db.run("insert into rfq_invitations (rfq_id, organisation_id, invited_by) values (%(r)s, %(o)s, %(u)s) on conflict do nothing", r=rid, o=o, u=ctx.uid)]
    await ctx.audit("rfq.invited", org=r["organisation_id"], target=("rfq", rid), changes={"suppliers": added})
    if r["status"] == "open":
        await _tell_invited(ctx, r, added)
    return {"added": len(added), "skipped": len(body.organisation_ids) - len(added)}


@router.post("/rfqs/{rid}/publish")
async def publish(rid: UUID, ctx: User):
    r = await _rfq(ctx, rid, buyer=True, lock=True)
    org = r["organisation_id"]
    if r["status"] != "draft":
        raise conflict("published", "This request is already published.")
    if not r["closes_at"] or r["closes_at"] <= datetime.now(UTC):
        raise invalid("closes_at", "Choose a closing time in the future.")
    if why := await jobs.blocked(ctx.db, org):
        raise conflict("on_hold", why)
    invited = [x["organisation_id"] for x in await ctx.db.all("select organisation_id from rfq_invitations where rfq_id = %(r)s", r=rid)]
    if r["visibility"] == "invited" and not invited:
        raise conflict("nobody_invited", "Invite at least one supplier first.")
    if await ctx.db.val("select count(*) from rfqs where organisation_id = %(o)s and status = 'open' and closes_at > now()", o=org) >= await entitlement(ctx.db, "open_rfqs", org=org):
        raise ApiError(402, "plan_limit", "Your plan’s limit of open requests is reached. Close one or ask us about a larger plan.")
    await ctx.db.update("rfqs", {"id": rid}, {"status": "open"}, "id")
    await ctx.audit("rfq.published", org=org, target=("rfq", rid), changes={"visibility": r["visibility"]})
    await _tell_invited(ctx, r, invited)
    return {"ok": True}


class CancelIn(In):
    reason: Reason


@router.post("/rfqs/{rid}/cancel")
async def cancel(rid: UUID, body: CancelIn, ctx: User):
    r = await _rfq(ctx, rid, buyer=True, lock=True)
    if r["status"] in ("awarded", "no_award", "cancelled"):
        raise conflict("finished", "This request is already finished.")
    await ctx.db.update("rfqs", {"id": rid}, {"status": "cancelled"}, "id")
    await ctx.audit("rfq.cancelled", org=r["organisation_id"], target=("rfq", rid), reason=body.reason)
    await _tell_suppliers(ctx, rid, f"Cancelled: {r['title']}", body.reason)
    return {"ok": True}


async def _tell_suppliers(ctx: Ctx, rid: UUID, title: str, text: str) -> None:
    async with ctx.db.system() as db:
        orgs = await db.all("select organisation_id from rfq_invitations where rfq_id = %(r)s and status <> 'declined' union select organisation_id from quotations where rfq_id = %(r)s and status not in ('draft','withdrawn')", r=rid)
    for o in orgs:
        await notify_org(ctx.db, o["organisation_id"], "quote.manage", "rfqs", title, text, f"/rfqs/{rid}")


@router.get("/rfqs/{rid}/quotations")
async def compare(rid: UUID, ctx: User):
    """Side-by-side comparison for the buyer. Warns when someone belongs to both sides."""
    r = await _rfq(ctx, rid, buyer=True)
    rows = await ctx.db.all("select id, organisation_id, status, currency, total, lead_time_days, valid_until, notes, submitted_at from quotations where rfq_id = %(r)s and status not in ('draft','withdrawn') order by total", r=rid)
    tracked = await ctx.on("projects")
    async with ctx.db.system() as db:
        for q in rows:
            q["supplier"] = await db.one("select o.id, o.name, o.verification_level, o.verified_on, o.international, o.country_code, c.slug from organisations o join company_profiles c on c.organisation_id = o.id where o.id = %(o)s", o=q["organisation_id"])
            q["record"] = await jobs.record(db, q["organisation_id"]) if tracked else None
            q["items"] = await db.all("select rfq_item_id, unit_price, note from quotation_items where quotation_id = %(q)s", q=q["id"])
            q["files"] = await db.all("select f.id, f.filename from quotation_files x join files f on f.id = x.file_id where x.quotation_id = %(q)s", q=q["id"])
            q["conflict_of_interest"] = bool(await db.val("select 1 from organisation_members a join organisation_members b on b.user_id = a.user_id and b.status = 'active' where a.organisation_id = %(a)s and b.organisation_id = %(b)s and a.status = 'active'", a=r["organisation_id"], b=q["organisation_id"]))
    outcome = await ctx.db.one("select outcome, quotation_id, reason, created_at from procurement_outcomes where rfq_id = %(r)s", r=rid)
    return {"items": await ctx.db.all("select id, description, quantity, unit from rfq_items where rfq_id = %(r)s order by sort", r=rid), "quotations": rows, "outcome": outcome}


@router.post("/quotations/{qid}/shortlist")
async def shortlist(qid: UUID, ctx: User):
    q = await ctx.db.one("select * from quotations where id = %(q)s", q=qid)
    if not q:
        raise not_found("This quotation")
    r = await _rfq(ctx, q["rfq_id"], buyer=True)
    if r["status"] not in ("open", "closed"):
        raise conflict("finished", "This request is already finished.")
    async with ctx.db.system() as db:
        await db.run("update quotations set status = case status when 'shortlisted' then 'submitted' else 'shortlisted' end where id = %(q)s and status in ('submitted','shortlisted')", q=qid)
    await ctx.audit("quotation.shortlisted", org=r["organisation_id"], target=("quotation", qid))
    return {"ok": True}


class OutcomeIn(In):
    quotation_id: UUID | None = None
    reason: Reason


@router.post("/rfqs/{rid}/outcome")
async def outcome(rid: UUID, body: OutcomeIn, ctx: User):
    r = await _rfq(ctx, rid, buyer=True, lock=True)
    if r["status"] not in ("open", "closed"):
        raise conflict("finished", "This request has no open decision.")
    if r["status"] == "open":
        raise conflict("still_open", "Wait for the closing time before recording a decision, so every supplier has the same chance.")
    result = "awarded" if body.quotation_id else "no_award"
    async with ctx.db.system() as db:
        if body.quotation_id and not await db.val("select 1 from quotations where id = %(q)s and rfq_id = %(r)s and status in ('submitted','shortlisted')", q=body.quotation_id, r=rid):
            raise not_found("This quotation")
        await db.run("insert into procurement_outcomes (rfq_id, outcome, quotation_id, reason, recorded_by) values (%(r)s, %(o)s, %(q)s, %(n)s, %(u)s)", r=rid, o=result, q=body.quotation_id, n=body.reason, u=ctx.uid)
        await db.run("update rfqs set status = %(s)s where id = %(r)s", s=result, r=rid)
        quotes = await db.all("update quotations set status = case when id = %(q)s then 'awarded' else 'unsuccessful' end where rfq_id = %(r)s and status in ('submitted','shortlisted') returning id, organisation_id, status, total, currency", q=body.quotation_id, r=rid)
    await ctx.audit(f"rfq.{result}", org=r["organisation_id"], target=("rfq", rid), changes={"quotation": body.quotation_id}, reason=body.reason)
    job = None
    for q in quotes:
        won = q["status"] == "awarded"
        if won and await ctx.on("projects"):
            job = await _record_job(ctx, r, q)
            await jobs.tell(ctx.db, job, "contractor", f"You won: {r['title']}", "Agree the start and finish dates with the buyer within 14 days. The job rules apply to this work. Afrivexis is not part of the contract.")
            continue
        await notify_org(ctx.db, q["organisation_id"], "quote.manage", "rfqs", ("You were selected: " if won else "Not selected this time: ") + r["title"], "The buyer will contact you to agree terms. Afrivexis is not part of the contract." if won else "Thank you for quoting.", f"/rfqs/{rid}")
    return {"outcome": result, "project_id": job["id"] if job else None}


async def _record_job(ctx: Ctx, r: dict[str, Any], q: dict[str, Any]) -> dict[str, Any]:
    async with ctx.db.system() as db:
        buyer = await db.val("select name from organisations where id = %(o)s", o=r["organisation_id"])
    return await jobs.open_project(ctx.db, by=ctx.uid, side="client", origin="rfq", rfq_id=r["id"], contractor_org=q["organisation_id"], client_org=r["organisation_id"], client_name=buyer, kind="services" if r["goods_rfq_id"] else "goods",
                                   title=r["title"], description=r["description"], country_code=r["country_code"], place=r["delivery_location"], value=q["total"], currency=q["currency"])


# ---------- Both sides ----------
@router.get("/rfqs")
async def public_list(ctx: User, q: str | None = None, sector_id: UUID | None = None, country: str | None = None, page: Page = 1, size: Size = 20):
    await ctx.feature("rfqs")
    data = await ctx.db.page("""select r.id, r.ref, r.title, r.organisation_id, r.country_code, r.delivery_location, r.closes_at, r.currency, r.status, r.international, count(*) over() as total_ from rfqs r where r.visibility = 'public' and r.status = 'open' and r.closes_at > now()
        and (%(q)s::text is null or to_tsvector('english', r.title || ' ' || r.description) @@ websearch_to_tsquery('english', %(q)s)) and (%(c)s::text is null or r.country_code = %(c)s)
        and (%(s)s::uuid is null or exists (select 1 from rfq_sectors x join sectors s on s.id = x.sector_id where x.rfq_id = r.id and %(s)s in (s.id, s.parent_id))) order by r.closes_at""", page, size, q=q, s=sector_id, c=country)
    async with ctx.db.system() as db:
        for r in data["items"]:
            r["buyer"] = await db.one("select name, verification_level from organisations where id = %(o)s", o=r.pop("organisation_id"))
    return data


@router.get("/organisations/{org}/quotations")
async def supplier_view(org: UUID, ctx: User):
    await ctx.require(org, "quote.read")
    async with ctx.db.system() as db:
        return {
            "invitations": await db.all("select i.id, i.status, r.id as rfq_id, r.ref, r.title, r.closes_at, o.name as buyer, case when r.status = 'open' and r.closes_at <= now() then 'closed' else r.status end as rfq_status from rfq_invitations i join rfqs r on r.id = i.rfq_id and r.status <> 'draft' join organisations o on o.id = r.organisation_id where i.organisation_id = %(o)s order by r.closes_at desc", o=org),
            "quotations": await db.all("select q.id, q.status, q.total, q.currency, q.submitted_at, r.id as rfq_id, r.ref, r.title, r.closes_at, o.name as buyer from quotations q join rfqs r on r.id = q.rfq_id join organisations o on o.id = r.organisation_id where q.organisation_id = %(o)s order by q.updated_at desc", o=org)}


@router.get("/rfqs/{rid}")
async def get(rid: UUID, ctx: User, org: UUID | None = None):
    r = await _rfq(ctx, rid)
    r.pop("stored_status")
    is_buyer = await ctx.can(r["organisation_id"], "rfq.manage")
    async with ctx.db.system() as db:
        r["buyer"] = await db.one("select o.id, o.name, o.verification_level, c.slug, c.published from organisations o join company_profiles c on c.organisation_id = o.id where o.id = %(o)s", o=r["organisation_id"])
        r["sectors"] = await db.all("select s.id, s.name from rfq_sectors x join sectors s on s.id = x.sector_id where x.rfq_id = %(r)s", r=rid)
    r["items"] = await ctx.db.all("select id, description, quantity, unit from rfq_items where rfq_id = %(r)s order by sort", r=rid)
    r["is_buyer"] = is_buyer
    async with ctx.db.system() as db:  # the job record, for the two sides only
        r["project_id"] = await db.val("select id from projects where rfq_id = %(r)s and %(o)s in (contractor_org, client_org)", r=rid, o=r["organisation_id"]) if is_buyer else await db.val("select id from projects where rfq_id = %(r)s and contractor_org = %(o)s", r=rid, o=org) if org and await ctx.can(org, "quote.read") else None
    r["warnings"] = [] if is_buyer else await warnings(ctx.db, r["title"], r["description"])
    goods = r.pop("goods_rfq_id")
    if is_buyer:
        r["goods_request"] = await ctx.db.one("select id, ref, title from rfqs where id = %(g)s", g=goods)
        r["transport_request"] = await ctx.db.one("select id, ref, title, status from rfqs where goods_rfq_id = %(r)s order by created_at desc limit 1", r=rid)
    if is_buyer:
        r["questions"] = await ctx.db.all("select id, question, answer, answered_at, shared, created_at from clarifications where rfq_id = %(r)s order by created_at", r=rid)
        async with ctx.db.system() as db:
            r["invitations"] = await db.all("select i.id, i.status, o.id as organisation_id, o.name from rfq_invitations i join organisations o on o.id = i.organisation_id where i.rfq_id = %(r)s order by o.name", r=rid)
    else:
        r.pop("created_by")
        async with ctx.db.system() as db:  # answers shared with everyone, without saying who asked
            r["questions"] = await db.all("select id, question, answer, answered_at from clarifications where rfq_id = %(r)s and shared and answer is not null order by answered_at", r=rid)
        if org:
            await ctx.require(org, "quote.read")
            r["my_questions"] = await ctx.db.all("select id, question, answer, answered_at, shared from clarifications where rfq_id = %(r)s and organisation_id = %(o)s order by created_at", r=rid, o=org)
            r["invitation"] = await ctx.db.one("select id, status from rfq_invitations where rfq_id = %(r)s and organisation_id = %(o)s", r=rid, o=org)
            q = await ctx.db.one("select id, status, currency, total, lead_time_days, valid_until, notes, submitted_at from quotations where rfq_id = %(r)s and organisation_id = %(o)s", r=rid, o=org)
            if q:
                q["items"] = await ctx.db.all("select rfq_item_id, unit_price, note from quotation_items where quotation_id = %(q)s", q=q["id"])
                q["files"] = await ctx.db.all("select f.id, f.filename from quotation_files x join files f on f.id = x.file_id where x.quotation_id = %(q)s", q=q["id"])
            r["quotation"] = q
    return r


class QuestionIn(In):
    organisation_id: UUID
    question: Text


@router.post("/rfqs/{rid}/questions", status_code=201)
async def ask(rid: UUID, body: QuestionIn, ctx: User):
    await ctx.require(body.organisation_id, "quote.manage")
    r = await _rfq(ctx, rid)
    if r["status"] != "open":
        raise conflict("not_open", "This request is closed.")
    if r["organisation_id"] == body.organisation_id:
        raise forbidden("You cannot ask a question on your own request.")
    await _may_quote(ctx, r, body.organisation_id)
    await ctx.limit("question", 20, 3600)
    row = await ctx.db.insert("clarifications", rfq_id=rid, asked_by=ctx.uid, **body.model_dump())
    await notify_org(ctx.db, r["organisation_id"], "rfq.manage", "rfqs", f"A supplier asked a question: {r['title']}", body.question[:500], f"/rfqs/{rid}")
    return row


class AnswerIn(In):
    answer: Text
    shared: bool = True


@router.post("/rfqs/{rid}/questions/{cid}/answer")
async def answer(rid: UUID, cid: UUID, body: AnswerIn, ctx: User):
    r = await _rfq(ctx, rid, buyer=True)
    c = await ctx.db.one("update clarifications set answer = %(a)s, shared = %(s)s, answered_by = %(u)s, answered_at = now() where id = %(c)s and rfq_id = %(r)s and answer is null returning organisation_id", a=body.answer, s=body.shared, u=ctx.uid, c=cid, r=rid)
    if not c:
        raise not_found("An unanswered question")
    await ctx.audit("rfq.question_answered", org=r["organisation_id"], target=("rfq", rid), changes={"shared": body.shared})
    if body.shared:
        await _tell_suppliers(ctx, rid, f"The buyer clarified: {r['title']}", body.answer[:1000])
    else:
        await notify_org(ctx.db, c["organisation_id"], "quote.manage", "rfqs", f"The buyer answered: {r['title']}", body.answer[:1000], f"/rfqs/{rid}")
    return {"ok": True}


# ---------- Supplier ----------
class ReplyIn(In):
    organisation_id: UUID
    status: Literal["interested", "declined"]


@router.post("/rfqs/{rid}/reply")
async def reply(rid: UUID, body: ReplyIn, ctx: User):
    await ctx.require(body.organisation_id, "quote.manage")
    if not await ctx.db.run("update rfq_invitations set status = %(s)s where rfq_id = %(r)s and organisation_id = %(o)s and status <> 'quoted'", s=body.status, r=rid, o=body.organisation_id):
        raise not_found("This invitation")
    await ctx.audit(f"rfq.{body.status}", org=body.organisation_id, target=("rfq", rid))
    return {"ok": True}


class QuoteItem(In):
    rfq_item_id: UUID
    unit_price: Annotated[Decimal, Field(ge=0, le=10**12)]
    note: str | None = None


class QuoteIn(In):
    organisation_id: UUID
    lead_time_days: Annotated[int, Field(ge=0, le=3650)] | None = None
    valid_until: date | None = None
    notes: str | None = None
    items: Annotated[list[QuoteItem], Field(max_length=200)] = []
    file_ids: Annotated[list[UUID], Field(max_length=10)] = []
    submit: bool = False


@router.put("/rfqs/{rid}/quotation")
async def quote(rid: UUID, body: QuoteIn, ctx: User, idempotency_key: Annotated[str | None, Header()] = None):
    org = body.organisation_id
    await ctx.require(org, "quote.manage")
    if done := await once(ctx, idempotency_key, f"quote:{rid}", body):
        return done
    r = await _rfq(ctx, rid, lock=True)
    if r["organisation_id"] == org:
        raise forbidden("An organisation cannot quote on its own request.")
    if r["status"] != "open":
        raise conflict("not_open", "This request is closed, so quotations can no longer be sent or changed.")
    await _may_quote(ctx, r, org)
    lines = {x["id"]: x["quantity"] for x in await ctx.db.all("select id, quantity from rfq_items where rfq_id = %(r)s", r=rid)}
    priced = {i.rfq_item_id: i for i in body.items}
    if set(priced) - set(lines):
        raise invalid("items", "One of the items is not part of this request.")
    if body.submit and (why := await jobs.blocked(ctx.db, org)):
        raise conflict("on_hold", why)
    if body.submit and set(priced) != set(lines):
        raise invalid("items", "Price every item before you submit.")
    if body.submit and body.valid_until and body.valid_until < date.today():
        raise invalid("valid_until", "The quotation would already be out of date.")
    total = sum((lines[k] * i.unit_price for k, i in priced.items()), Decimal(0)).quantize(Decimal("0.01"))  # worked out here, never taken from the browser
    old = await ctx.db.one("select id, status from quotations where rfq_id = %(r)s and organisation_id = %(o)s", r=rid, o=org)
    if old and old["status"] not in ("draft", "submitted", "withdrawn"):
        raise conflict("under_review", "The buyer is already reviewing this quotation.")
    if old and old["status"] == "submitted" and not body.submit:
        raise conflict("submitted", "Submit your changes, or withdraw the quotation.")
    vals = {"currency": r["currency"], "total": total, "lead_time_days": body.lead_time_days, "valid_until": body.valid_until, "notes": body.notes, "status": "submitted" if body.submit else "draft", "submitted_at": datetime.now(UTC) if body.submit else None, "submitted_by": ctx.uid if body.submit else None}
    if old and old["status"] == "withdrawn":
        async with ctx.db.system() as db:
            await db.run("update quotations set status = 'draft' where id = %(q)s", q=old["id"])
    row = await ctx.db.update("quotations", {"id": old["id"]}, vals, "id, status, total, currency") if old else await ctx.db.insert("quotations", "id, status, total, currency", rfq_id=rid, organisation_id=org, created_by=ctx.uid, **vals)
    assert row
    await ctx.db.run("delete from quotation_items where quotation_id = %(q)s", q=row["id"])
    for i in priced.values():
        await ctx.db.insert("quotation_items", quotation_id=row["id"], **i.model_dump())
    await ctx.db.run("delete from quotation_files where quotation_id = %(q)s", q=row["id"])
    for f in set(body.file_ids):
        if not await ctx.db.val("select 1 from files where id = %(f)s and organisation_id = %(o)s and purpose = 'quotation'", f=f, o=org):
            raise not_found("This file")
        await ctx.db.run("insert into quotation_files values (%(q)s, %(f)s)", q=row["id"], f=f)
    if body.submit:
        await ctx.db.run("update rfq_invitations set status = 'quoted' where rfq_id = %(r)s and organisation_id = %(o)s", r=rid, o=org)
        async with ctx.db.system() as db:
            name = await db.val("select name from organisations where id = %(o)s", o=org)
        await notify_org(ctx.db, r["organisation_id"], "rfq.manage", "rfqs", f"New quotation from {name}", r["title"], f"/rfqs/{rid}", f"quote:{row['id']}:{datetime.now(UTC):%Y%m%d%H%M}")
        await queue_webhooks(ctx.db, "quotation.received", {"rfq_id": rid, "rfq_ref": r["ref"], "quotation_id": row["id"]}, r["organisation_id"])
    await ctx.audit("quotation.submitted" if body.submit else "quotation.saved", org=org, target=("quotation", row["id"]), changes={"total": total})
    return await remember(ctx, idempotency_key, row)


@router.post("/quotations/{qid}/withdraw")
async def withdraw(qid: UUID, ctx: User):
    q = await ctx.db.one("select q.organisation_id, q.status, r.status as rfq_status from quotations q join rfqs r on r.id = q.rfq_id where q.id = %(q)s", q=qid)
    if not q or not await ctx.can(q["organisation_id"], "quote.manage"):
        raise not_found("This quotation")
    async with ctx.db.system() as db:
        if not await db.run("update quotations set status = 'withdrawn' where id = %(q)s and status in ('draft','submitted','shortlisted')", q=qid):
            raise conflict("finished", "This quotation can no longer be withdrawn.")
    await ctx.audit("quotation.withdrawn", org=q["organisation_id"], target=("quotation", qid))
    return {"ok": True}
