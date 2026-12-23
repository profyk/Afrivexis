"""Bid workspace, compliance vault and calendar feed."""
import hashlib
from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Response

from .. import projects as jobs
from ..context import Ctx, Public, User
from ..db import transaction
from ..errors import ApiError, conflict, not_found
from ..matching import KINDS, company_facts, details, score
from ..notify import notify
from .common import In, Short, entitlement

router = APIRouter(tags=["bids"])
QUESTIONS = [
    {"key": "can_deliver", "text": "Can you deliver everything asked for, on time?"},
    {"key": "meets_rules", "text": "Do you meet every compulsory requirement?"},
    {"key": "papers_ready", "text": "Will all your documents be valid on the closing date?"},
    {"key": "worth_it", "text": "Is the work worth the cost of preparing and delivering it?"},
    {"key": "enough_time", "text": "Is there enough time to prepare a good submission?"},
    {"key": "cash_flow", "text": "Can you carry the costs until you are paid?"},
]


@router.get("/organisations/{org}/bids")
async def bids(org: UUID, ctx: User):
    await ctx.require(org, "opps.team")
    return await ctx.db.all("""select b.id, b.stage, b.decision, b.updated_at, o.id as opportunity_id, o.ref, o.title, o.buyer_name, o.closes_at, app.effective_status(o.status, o.closes_at) as status, p.display_name as lead,
        (select count(*) from bid_tasks t where t.bid_id = b.id) as tasks, (select count(*) from bid_tasks t where t.bid_id = b.id and t.done_at is not null) as done
        from bids b join opportunities o on o.id = b.opportunity_id left join people p on p.id = b.lead_user where b.organisation_id = %(o)s order by (b.stage in ('deciding','preparing','ready')) desc, o.closes_at nulls last""", o=org)


class StartIn(In):
    opportunity_id: UUID


@router.post("/organisations/{org}/bids", status_code=201)
async def start(org: UUID, body: StartIn, ctx: User):
    await ctx.feature("bids")
    await ctx.require(org, "opps.team")
    if old := await ctx.db.val("select id from bids where organisation_id = %(o)s and opportunity_id = %(i)s", o=org, i=body.opportunity_id):
        return {"id": old}
    opp = await ctx.db.one("select id, closes_at from opportunities where id = %(i)s and app.opp_public(status) and (closes_at is null or closes_at > now())", i=body.opportunity_id)
    if not opp:
        raise conflict("closed", "This opportunity is no longer open.")
    if await ctx.db.val("select count(*) from bids where organisation_id = %(o)s and stage in ('deciding','preparing','ready')", o=org) >= await entitlement(ctx.db, "open_bids", org=org):
        raise ApiError(402, "plan_limit", "Your plan’s limit of bids in progress is reached. Finish one first.")
    row = await ctx.db.insert("bids", organisation_id=org, opportunity_id=opp["id"], lead_user=ctx.uid, created_by=ctx.uid)
    # The listing's own requirements become the checklist.
    reqs = (await details(ctx.db, [opp["id"]]))[1][opp["id"]]
    papers = await ctx.db.all("select id, kind from compliance_items where organisation_id = %(o)s and (valid_until is null or valid_until >= %(d)s)", o=org, d=opp["closes_at"].date() if opp["closes_at"] else date.today()) if await ctx.can(org, "docs.read") else []
    for i, r in enumerate(reqs):
        kind = next((v for k, v in KINDS.items() if k in r["description"].lower() + " "), None)
        paper = next((p["id"] for p in papers if p["kind"] == kind), None) if kind else None
        await ctx.db.insert("bid_tasks", bid_id=row["id"], title=r["description"][:500], mandatory=r["mandatory"], sort=i, compliance_item_id=paper)
    if opp["closes_at"]:
        last = opp["closes_at"].date()
        for t, days in [("Read the full notice and note every rule", 0), ("Price the work and check your costs", 5), ("Have someone else read the submission", 2), ("Submit and keep proof of delivery", 1)]:
            await ctx.db.insert("bid_tasks", bid_id=row["id"], title=t, sort=100 + 10 - days, due_on=max(date.today(), last - timedelta(days=days)) if days else date.today() + timedelta(days=1))
    await ctx.audit("bid.started", org=org, target=("bid", row["id"]))
    return row


async def _bid(ctx: Ctx, bid: UUID) -> dict[str, Any]:
    b = await ctx.db.one("select * from bids where id = %(b)s", b=bid)
    if not b:
        raise not_found("This bid")
    return b


@router.get("/bids/{bid}")
async def one(bid: UUID, ctx: User):
    b = await _bid(ctx, bid)
    o = await ctx.db.one("select o.id, o.ref, o.title, o.description, o.buyer_name, o.country_code, o.closes_at, o.timezone, app.effective_status(o.status, o.closes_at) as status, o.source_url, o.submission_method, o.submission_instructions, s.name as source_name from opportunities o join data_sources s on s.id = o.source_id where o.id = %(i)s", i=b["opportunity_id"])
    assert o
    s, r = await details(ctx.db, [o["id"]])
    b["match"] = score(await company_facts(ctx.db, b["organisation_id"]), o, s[o["id"]], r[o["id"]], date.today())
    b["opportunity"] = o
    b["questions"] = QUESTIONS
    async with ctx.db.system() as db:
        b["project_id"] = await db.val("select id from projects where bid_id = %(b)s", b=bid)
    b["tasks"] = await ctx.db.all("select t.*, p.display_name as assignee, c.name as document, c.valid_until as document_until, c.valid_until < %(d)s as document_expires_first from bid_tasks t left join people p on p.id = t.assigned_to left join compliance_items c on c.id = t.compliance_item_id where t.bid_id = %(b)s order by t.sort, t.created_at",
                                  b=bid, d=o["closes_at"].date() if o["closes_at"] else None)
    must = [t for t in b["tasks"] if t["mandatory"]]
    b["ready"] = {"tasks_done": sum(bool(t["done_at"]) for t in b["tasks"]), "tasks": len(b["tasks"]), "compulsory_open": sum(not t["done_at"] for t in must)}
    return b


class BidEdit(In):
    stage: Literal["deciding", "preparing", "ready", "submitted", "won", "not_won", "withdrawn"] | None = None
    decision: Literal["go", "no_go"] | None = None
    decision_answers: dict[str, bool] | None = None
    decision_note: str | None = None
    outcome_note: str | None = None
    lead_user: UUID | None = None


@router.patch("/bids/{bid}")
async def edit(bid: UUID, body: BidEdit, ctx: User):
    b = await _bid(ctx, bid)
    vals = body.model_dump(exclude_none=True)
    if "decision_answers" in vals:
        vals["decision_answers"] = {k: v for k, v in vals["decision_answers"].items() if k in {q["key"] for q in QUESTIONS}}
    if body.decision and not body.stage:
        vals["stage"] = "preparing" if body.decision == "go" else "withdrawn"
    if vals.get("stage") == "submitted" and b["stage"] != "submitted":
        vals["submitted_at"] = datetime.now(UTC)
    if body.lead_user and not await ctx.db.val("select 1 from organisation_members where organisation_id = %(o)s and user_id = %(u)s and status = 'active'", o=b["organisation_id"], u=body.lead_user):
        raise not_found("This team member")
    if "stage" in vals and vals["stage"] != b["stage"] and "won" in (vals["stage"], b["stage"]):
        await _job_record(ctx, b, vals["stage"] == "won")
    await ctx.db.update("bids", {"id": bid}, vals, "id")
    await ctx.audit("bid.updated", org=b["organisation_id"], target=("bid", bid), changes={k: v for k, v in vals.items() if k in ("stage", "decision")})
    async with ctx.db.system() as db:
        return {"ok": True, "project_id": await db.val("select id from projects where bid_id = %(b)s", b=bid)}


async def _job_record(ctx: Ctx, b: dict[str, Any], won: bool) -> None:
    """A won bid opens a job record. The buyer confirms it only when the notice is the buyer's own, otherwise our team checks the proof."""
    async with ctx.db.system() as db:
        old = await db.one("select id, status from projects where bid_id = %(b)s", b=b["id"])
        if not won:
            if old and old["status"] != "agreeing":
                raise conflict("job_open", "The job for this bid is already under way. End the job first.")
            if old:
                await db.run("delete from projects where id = %(p)s", p=old["id"])
            return
        if old or not await ctx.on("projects"):
            return
        o = await db.one("select id, title, buyer_name, country_code, submitted_by_org, official or own_offer as by_buyer from opportunities where id = %(i)s", i=b["opportunity_id"])
        assert o
        client = o["submitted_by_org"] if o["by_buyer"] and o["submitted_by_org"] != b["organisation_id"] and await db.val("select 1 from organisations where id = %(o)s and status = 'active'", o=o["submitted_by_org"]) else None
    p = await jobs.open_project(ctx.db, by=ctx.uid, side="contractor", origin="bid", bid_id=b["id"], opportunity_id=o["id"], contractor_org=b["organisation_id"], client_org=client, client_name=o["buyer_name"], kind="services", title=o["title"], country_code=o["country_code"])
    await jobs.tell(ctx.db, p, "client", f"A business says it won this: {o['title']}", "Agree the dates with them, or say that this is not right.", f"job-new:{p['id']}")


class TaskIn(In):
    title: Short | None = None
    assigned_to: UUID | None = None
    due_on: date | None = None
    compliance_item_id: UUID | None = None
    done: bool | None = None


async def _task_values(ctx: Ctx, org: UUID, body: TaskIn) -> dict[str, Any]:
    if body.assigned_to and not await ctx.db.val("select 1 from organisation_members where organisation_id = %(o)s and user_id = %(u)s and status = 'active'", o=org, u=body.assigned_to):
        raise not_found("This team member")
    if body.compliance_item_id and not await ctx.db.val("select 1 from compliance_items where id = %(c)s and organisation_id = %(o)s", c=body.compliance_item_id, o=org):
        raise not_found("This document")
    vals = body.given("done")
    if body.done is not None:
        vals |= {"done_at": datetime.now(UTC) if body.done else None, "done_by": ctx.uid if body.done else None}
    return vals


@router.post("/bids/{bid}/tasks", status_code=201)
async def add_task(bid: UUID, body: TaskIn, ctx: User):
    b = await _bid(ctx, bid)
    vals = await _task_values(ctx, b["organisation_id"], body)
    vals.setdefault("title", "New task")
    row = await ctx.db.insert("bid_tasks", bid_id=bid, sort=200, **vals)
    if body.assigned_to and body.assigned_to != ctx.uid:
        await notify(ctx.db, body.assigned_to, "team", f"Bid task for you: {vals['title']}", link=f"/orgs/{b['organisation_id']}/bids/{bid}")
    return row


@router.patch("/bids/{bid}/tasks/{tid}")
async def edit_task(bid: UUID, tid: UUID, body: TaskIn, ctx: User):
    b = await _bid(ctx, bid)
    vals = await _task_values(ctx, b["organisation_id"], body)
    if vals.get("title", "x") is None:
        vals.pop("title")
    row = await ctx.db.update("bid_tasks", {"id": tid, "bid_id": bid}, vals, "id, title, assigned_to")
    if not row:
        raise not_found("This task")
    if body.assigned_to and body.assigned_to != ctx.uid:
        await notify(ctx.db, body.assigned_to, "team", f"Bid task for you: {row['title']}", link=f"/orgs/{b['organisation_id']}/bids/{bid}")
    return {"ok": True}


@router.delete("/bids/{bid}/tasks/{tid}")
async def drop_task(bid: UUID, tid: UUID, ctx: User):
    await _bid(ctx, bid)
    await ctx.db.run("delete from bid_tasks where id = %(t)s and bid_id = %(b)s", t=tid, b=bid)
    return {"ok": True}


# ---------- Compliance vault ----------
class PaperIn(In):
    kind: Literal["company_registration", "tax_status", "csd", "bbbee", "cidb", "coida", "industry_licence", "insurance", "bank_letter", "certificate", "other"]
    name: Short
    reference: str | None = None
    issued_on: date | None = None
    valid_until: date | None = None
    file_id: UUID | None = None


@router.get("/organisations/{org}/compliance")
async def papers(org: UUID, ctx: User):
    await ctx.require(org, "docs.read")
    return await ctx.db.all("select c.*, f.filename, case when valid_until is null then 'no_date' when valid_until < current_date then 'expired' when valid_until <= current_date + 45 then 'expiring' else 'valid' end as state from compliance_items c left join files f on f.id = c.file_id where c.organisation_id = %(o)s order by valid_until nulls last, name", o=org)


async def _file_ok(ctx: Ctx, org: UUID, fid: UUID | None) -> None:
    if fid and not await ctx.db.val("select 1 from files where id = %(f)s and organisation_id = %(o)s", f=fid, o=org):
        raise not_found("This file")


@router.post("/organisations/{org}/compliance", status_code=201)
async def add_paper(org: UUID, body: PaperIn, ctx: User):
    await ctx.require(org, "docs.manage")
    await _file_ok(ctx, org, body.file_id)
    row = await ctx.db.insert("compliance_items", organisation_id=org, **body.model_dump())
    await ctx.audit("compliance.added", org=org, target=("compliance", row["id"]), changes={"kind": body.kind})
    return row


@router.put("/organisations/{org}/compliance/{cid}")
async def edit_paper(org: UUID, cid: UUID, body: PaperIn, ctx: User):
    await ctx.require(org, "docs.manage")
    await _file_ok(ctx, org, body.file_id)
    if not await ctx.db.update("compliance_items", {"id": cid, "organisation_id": org}, body.model_dump(), "id"):
        raise not_found("This document")
    await ctx.audit("compliance.edited", org=org, target=("compliance", cid))
    return {"ok": True}


@router.delete("/organisations/{org}/compliance/{cid}")
async def drop_paper(org: UUID, cid: UUID, ctx: User):
    await ctx.require(org, "docs.manage")
    if not await ctx.db.run("delete from compliance_items where id = %(c)s and organisation_id = %(o)s", c=cid, o=org):
        raise not_found("This document")
    await ctx.audit("compliance.deleted", org=org, target=("compliance", cid))
    return {"ok": True}


# ---------- Calendar ----------
def _esc(t: str) -> str:
    return t.replace("\\", "\\\\").replace(";", r"\;").replace(",", r"\,").replace("\n", r"\n")


def ics(events: list[tuple[str, datetime, datetime, str, str]]) -> str:
    stamp = f"{datetime.now(UTC):%Y%m%dT%H%M%SZ}"
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Afrivexis//Deadlines//EN", "X-WR-CALNAME:Afrivexis", "REFRESH-INTERVAL;VALUE=DURATION:PT6H"]
    for uid, start_at, end_at, title, note in events:
        lines += ["BEGIN:VEVENT", f"UID:{uid}@afrivexis", f"DTSTAMP:{stamp}", f"DTSTART:{start_at.astimezone(UTC):%Y%m%dT%H%M%SZ}", f"DTEND:{end_at.astimezone(UTC):%Y%m%dT%H%M%SZ}", f"SUMMARY:{_esc(title)}", f"DESCRIPTION:{_esc(note)}", "END:VEVENT"]
    folded = []
    for line in [*lines, "END:VCALENDAR"]:
        raw = line.encode()
        while len(raw) > 74:  # calendar lines are at most 75 bytes, split between characters
            cut = 74
            while raw[cut] & 0xC0 == 0x80:
                cut -= 1
            folded.append(raw[:cut].decode())
            raw = b" " + raw[cut:]
        folded.append(raw.decode())
    return "\r\n".join(folded) + "\r\n"


@router.get("/calendar/{token}.ics", include_in_schema=False)
async def feed(token: str, ctx: Public):
    await ctx.limit("calendar", 60, 3600)
    async with transaction() as db:
        uid = await db.val("select c.user_id from calendar_feeds c join users u on u.id = c.user_id and u.status = 'active' where token_hash = %(h)s", h=hashlib.sha256(token.encode()).hexdigest())
        if not uid:
            raise not_found("This calendar")
        due = await db.all("""select distinct o.id, o.title, o.closes_at, o.source_url from saved_opportunities s join opportunities o on o.id = s.opportunity_id
            where s.stage in ('saved','preparing') and o.closes_at > now() - interval '7 days' and o.status not in ('cancelled','archived') and (s.user_id = %(u)s and (s.organisation_id is null or exists (select 1 from organisation_members m where m.organisation_id = s.organisation_id and m.user_id = %(u)s and m.status = 'active')))""", u=uid)
        meet = await db.all("select e.id, e.title, e.starts_at, e.ends_at, e.location from events e join event_registrations r on r.event_id = e.id and r.user_id = %(u)s and r.status = 'registered' where e.status = 'published' and e.ends_at > now() - interval '7 days'", u=uid)
    rows = [(f"opp-{o['id']}", o["closes_at"] - timedelta(hours=1), o["closes_at"], f"Closes: {o['title']}", f"Check the original notice: {o['source_url']}") for o in due]
    rows += [(f"event-{e['id']}", e["starts_at"], e["ends_at"], e["title"], e["location"] or "") for e in meet]
    return Response(ics(rows), media_type="text/calendar", headers={"cache-control": "private, max-age=900"})
