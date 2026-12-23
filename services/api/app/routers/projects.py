"""Jobs won through Afrivexis: agree the dates, start, send news, finish with proof, confirm. And the staff desk that decides when it goes wrong.
Afrivexis is not part of the contract and never holds money. The rules and the clock are in app/projects.py."""
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import AwareDatetime, BeforeValidator, Field, StringConstraints

from .. import checks
from .. import projects as jobs
from ..context import Ctx, User
from ..errors import conflict, forbidden, invalid, not_found
from ..notify import notify_org
from .common import In, Reason, Short, Text
from .media import public_picture
from .stories import _outsider

router = APIRouter(tags=["projects"])
Side = Literal["contractor", "client"]
Work = Literal["goods", "services", "works"]
Note = Annotated[str, BeforeValidator(lambda v: v or ""), StringConstraints(strip_whitespace=True, max_length=2000)]  # an empty box in a form arrives as null
LATE = "(p.due_at < now() and p.status in ('planned','in_progress'))"
PICTURES = "select id, kind, about, path, width, height, size_bytes, small_bytes, provider, video_id, seconds, status, stage, created_at, organisation_id from media where project_id = %(p)s and status not in ('processing','broken') order by created_at"


# ---------- Reading ----------
def _next(p: dict[str, Any]) -> tuple[str | None, str]:
    """Whose turn it is, and what to do."""
    ask, outside = p["ask"], p["client_org"] is None
    if ask and outside:
        return None, "Our team is looking at your question."
    if ask:
        return jobs.OTHER[ask["by"]], "Answer the question about the dates." if ask["kind"] == "dates" else "Say if you agree to end this job."
    return {
        "agreeing": ("contractor", "Agree when the work starts and when it is finished."),
        "planned": ("contractor", "Say when you start."),
        "in_progress": ("contractor", "Send news while you work. When you are done, send the finished work with proof."),
        "checking": (None, "Our team checks the proof.") if outside else ("client", "Look at the proof. Confirm the work, or send it back."),
        "completed": (None, "This job is finished and confirmed."),
        "ended": (None, "This job was closed."),
    }[p["status"]]


def _actions(p: dict[str, Any], side: str) -> list[str]:
    ask, status = p["ask"], p["status"]
    answer = ["answer"] if ask and ask["by"] != side else []
    if status == "agreeing":
        return [*answer, "ask", "end"]
    if status in jobs.RUNNING:
        work = ([] if side == "client" else ["start"] if status == "planned" else ["update", "finish"])
        return [*answer, *work, "ask", "end", "problem"]
    if status == "checking":
        return ["confirm", "problem"] if side == "client" else ["problem"]
    return ["paid"] if status == "completed" and side == "client" else []


async def _job(ctx: Ctx, pid: UUID, *, act: str | None = None) -> tuple[dict[str, Any], str]:
    """The job and the side this person is on. With `act`, the person must be allowed to do it now."""
    p = await ctx.db.one("select * from projects where id = %(p)s", p=pid)
    if not p:
        raise not_found("This job")
    perm = "projects.manage" if act else "projects.read"
    side = "contractor" if await ctx.can(p["contractor_org"], perm) else "client" if p["client_org"] and await ctx.can(p["client_org"], perm) else None
    if not side:
        if act and (await ctx.can(p["contractor_org"], "projects.read") or (p["client_org"] and await ctx.can(p["client_org"], "projects.read"))):
            raise forbidden()
        raise not_found("This job")
    if act:
        async with ctx.db.system() as db:
            p = await db.one("select * from projects where id = %(p)s for update", p=pid)
        assert p
        if side == "contractor" and act not in _actions(p, side) and p["client_org"] and await ctx.can(p["client_org"], perm):
            side = "client"  # one person who works for both sides
        if act not in _actions(p, side):
            raise conflict("not_now", "This step is not possible right now.")
    return p, side


@router.get("/organisations/{org}/projects")
async def mine(org: UUID, ctx: User):
    await ctx.require(org, "projects.read")
    async with ctx.db.system() as db:
        rows = await db.all(f"""select p.id, p.ref, p.title, p.kind, p.status, p.ask, p.client_org, p.client_name, p.starts_at, p.due_at, p.finished_at, p.progress, p.completed_by, p.fault, p.created_at, {LATE} as late, o.name as contractor,
              case when p.contractor_org = %(o)s then 'contractor' else 'client' end as side, exists (select 1 from project_cases c where c.project_id = p.id and c.status in ('open','second','appealed')) as open_case
            from projects p join organisations o on o.id = p.contractor_org where %(o)s in (p.contractor_org, p.client_org) order by (p.status in ('completed','ended')), p.due_at nulls first, p.created_at desc limit 300""", o=org)  # noqa: S608
        cases = await db.all("select * from project_cases where organisation_id = %(o)s and project_id is null order by created_at desc limit 20", o=org)
        hold = await db.val("select work_hold_at from organisations where id = %(o)s", o=org)
        out = {"record": await jobs.record(db, org), "hold": hold, "blocked": await jobs.blocked(db, org)}
    for r in rows:
        turn, text = _next(r)
        r |= {"my_turn": turn == r["side"], "next": text, "other": r.pop("client_name") if r["side"] == "contractor" else r["contractor"]}
        for k in ("ask", "client_org", "contractor"):
            r.pop(k)
    return out | {"items": rows, "cases": [_case(c, org, None, await ctx.can(org, "support.approve")) for c in cases], "rules": await jobs.rules(ctx.db)}


def _case(c: dict[str, Any], org: UUID, side: str | None, owner: bool) -> dict[str, Any]:
    """What one side may read. The answer of one side, and a measure against it, are not shown to the other."""
    about, hit = c["organisation_id"] == org, c["measure_org"] == org
    final = c["status"] in ("decided", "appealed")
    out = {k: c[k] for k in ("id", "reason", "details", "opened_side", "status", "answer_due", "created_at")} | {"about_us": about, "answer": c["answer"] if about else None}
    if final:
        out |= {"outcome": c["outcome"], "note": c["note"], "decided_at": c["decided_at"], "measure": c["measure"] if hit else None}
        if hit:
            out |= {"held": c["held_at"] is not None, "appeal": c["appeal"], "appeal_result": c["appeal_result"], "appeal_note": c["appeal_note"]}
    out["can_reply"] = about and c["status"] == "open"
    out["can_appeal"] = owner and hit and c["status"] == "decided" and c["measure"] != "none" and not c["appealed_at"]
    return out


@router.get("/projects/{pid}")
async def one(pid: UUID, ctx: User, org: UUID | None = None):
    """`org` picks the side for someone who works for both."""
    p, side = await _job(ctx, pid)
    if org and org == p["client_org"] and await ctx.can(org, "projects.read"):
        side = "client"
    mine_ = p[f"{side}_org"]
    manage, owner = await ctx.can(mine_, "projects.manage"), await ctx.can(mine_, "support.approve")
    turn, text = _next(p)
    keep = "id ref origin rfq_id bid_id opportunity_id client_name kind title description country_code place value currency status starts_at due_at first_due_at started_at finished_at finish_sent_at completed_at completed_by progress proof_note proof_reference sent_back was_late ask related client_may_be_named ended_reason ended_by fault created_at".split()
    out = {k: p[k] for k in keep} | {"side": side, "my_turn": turn == side, "next": text, "outside_client": p["client_org"] is None, "rules_accepted": p["rules_accepted_at"] is not None}
    if side == "client":
        out["paid"] = p["paid"]
    async with ctx.db.system() as db:
        for s in ("contractor", "client"):
            out[s] = await db.one("select o.id, o.name, o.verification_level, o.status, case when c.published then c.slug end as slug from organisations o join company_profiles c on c.organisation_id = o.id where o.id = %(o)s", o=p[f"{s}_org"])
        out["events"] = await db.all("select id, kind, side, note, data, created_at from project_events where project_id = %(p)s order by id desc limit 300", p=pid)
        out["media"] = [public_picture(m) | {"mine": m["organisation_id"] == mine_} for m in await db.all(PICTURES, p=pid)]
        cases = await db.all("select * from project_cases where project_id = %(p)s order by created_at desc", p=pid)
        out["showcase"] = await db.one("select id, slug, status from showcases where project_id = %(p)s", p=pid) if side == "contractor" else None
    out["cases"] = [_case(c, mine_, side, owner) for c in cases]
    out["can"] = _actions(p, side) if manage else []
    out["manage"] = manage
    out["rules"] = await jobs.rules(ctx.db)
    out["late"] = bool(p["due_at"] and p["status"] in jobs.RUNNING and p["due_at"] < datetime.now(UTC))
    return out


# ---------- Starting a job record ----------
class NewJob(In):
    side: Side
    title: Short
    kind: Work = "goods"
    description: Note | None = None
    place: Short | None = None
    other_org: UUID | None = None                 # the other side, when it is on Afrivexis
    client_name: Short | None = None              # for a client who is not
    opportunity_id: UUID | None = None            # the notice this was won from
    value: Annotated[Decimal, Field(ge=0, le=10**15)] | None = None
    currency: Annotated[str, Field(pattern="^[A-Z]{3}$")] | None = None


@router.post("/organisations/{org}/projects", status_code=201)
async def create(org: UUID, body: NewJob, ctx: User):
    """For work that Afrivexis could not see being won, such as a government tender. A request for prices and a won bid make their own record."""
    await ctx.feature("projects")
    await ctx.require(org, "projects.manage")
    await ctx.limit("project", 20, 86400)
    if (body.value is None) != (body.currency is None):
        raise invalid("currency", "Give the amount and its currency together.")
    if body.other_org == org:
        raise invalid("other_org", "A job needs two different sides.")
    if body.side == "client" and not body.other_org:
        raise invalid("other_org", "Choose the business that does the work.")
    if body.side == "contractor" and not (body.other_org or body.client_name):
        raise invalid("client_name", "Say who the client is.")
    async with ctx.db.system() as db:
        me = await db.one("select name, country_code from organisations where id = %(o)s", o=org)
        other = await db.one("select id, name from organisations where id = %(o)s and status = 'active'", o=body.other_org) if body.other_org else None
        if body.other_org and not other:
            raise not_found("This organisation")
        if body.opportunity_id and not await db.val("select 1 from opportunities where id = %(i)s and app.opp_public(status)", i=body.opportunity_id):
            raise not_found("This notice")
    assert me
    contractor = org if body.side == "contractor" else body.other_org
    client = body.other_org if body.side == "contractor" else org
    assert contractor
    if why := await jobs.blocked(ctx.db, contractor if body.side == "contractor" else org):
        raise conflict("on_hold", why)
    p = await jobs.open_project(ctx.db, by=ctx.uid, side=body.side, origin="direct", contractor_org=contractor, client_org=client, client_name=me["name"] if body.side == "client" else other["name"] if other else body.client_name, country_code=me["country_code"], **body.model_dump(exclude={"side", "other_org", "client_name"}))
    await jobs.tell(ctx.db, p, jobs.OTHER[body.side], f"New job record: {body.title}", f"{me['name']} says you {'gave them this work' if body.side == 'contractor' else 'won this work'}. Agree the dates, or say that this is not right.", f"job-new:{p['id']}")
    await ctx.audit("project.created", org=org, target=("project", p["id"]), changes={"side": body.side})
    return {"id": p["id"], "ref": p["ref"]}


# ---------- Dates, and ending early ----------
class AskIn(In):
    kind: Literal["dates", "end"] = "dates"
    starts_at: AwareDatetime | None = None
    due_at: AwareDatetime | None = None
    reason: Note = ""
    accept_rules: bool = False
    work: Work | None = None


async def _accept(ctx: Ctx, p: dict[str, Any], side: str, accepted: bool) -> None:
    if side != "contractor" or p["rules_accepted_at"]:
        return
    if not accepted:
        raise invalid("accept_rules", "Read and accept the job rules first.")
    async with ctx.db.system() as db:
        await db.run("update projects set rules_accepted_at = now(), rules_accepted_by = %(u)s, rules_version = (select version from articles where kind = 'legal' and slug = 'job-rules') where id = %(p)s", u=ctx.uid, p=p["id"])


@router.post("/projects/{pid}/ask")
async def ask(pid: UUID, body: AskIn, ctx: User):
    """Proposes dates, or new ones. Asking again before the other side answers replaces the first question."""
    p, side = await _job(ctx, pid, act="ask")
    now, first, outside = datetime.now(UTC), p["status"] == "agreeing", p["client_org"] is None
    if body.kind == "end":
        raise invalid("kind", "Use the step for ending a job.")
    starts = p["starts_at"] if p["status"] == "in_progress" else body.starts_at or p["starts_at"]
    if not starts:
        raise invalid("starts_at", "Choose when the work starts.")
    if not body.due_at or body.due_at <= max(starts, now):
        raise invalid("due_at", "The finish must be after the start, and in the future.")
    if body.due_at > now + timedelta(days=3650):
        raise invalid("due_at", "Choose a finish within ten years. Split longer work into parts.")
    if not first and len(body.reason) < 5:
        raise invalid("reason", "Say why the dates change.")
    await _accept(ctx, p, side, body.accept_rules)
    old = p["ask"]
    question = {"kind": "dates", "by": side, "at": old["at"] if old and old["by"] == side else now.isoformat(), "starts_at": starts.isoformat(), "due_at": body.due_at.isoformat(), "reason": body.reason}
    async with ctx.db.system() as db:
        if first and body.work:
            await db.run("update projects set kind = %(k)s where id = %(p)s", k=body.work, p=pid)
        if first and outside:
            await jobs.set_dates(db, p, starts, body.due_at)
        else:
            await db.run("update projects set ask = %(a)s where id = %(p)s", a=question, p=pid)
    await jobs.event(ctx.db, pid, "dates_set" if first and outside else "dates_asked", side, ctx.uid, body.reason or None, starts_at=starts, due_at=body.due_at)
    if outside and not first:
        await jobs.open_case(ctx.db, p, "new_dates", f"New finish date asked: {body.due_at:%d %B %Y}. {body.reason}", "contractor", about=p["contractor_org"], by=ctx.uid)
    await jobs.tell(ctx.db, p, jobs.OTHER[side], f"Dates to agree: {p['title']}", f"Start {starts:%d %B %Y}, finish {body.due_at:%d %B %Y}. {body.reason}", f"job-ask:{pid}:{now.isoformat()}")
    await ctx.audit("project.dates_asked", org=p[f"{side}_org"], target=("project", pid))
    return {"ok": True}


class AnswerIn(In):
    accept: bool
    note: Note = ""
    accept_rules: bool = False


@router.post("/projects/{pid}/answer")
async def answer(pid: UUID, body: AnswerIn, ctx: User):
    p, side = await _job(ctx, pid, act="answer")
    q = p["ask"]
    if not body.accept and len(body.note) < 5:
        raise invalid("note", "Say why, so the other side can suggest something better.")
    if body.accept and q["kind"] == "dates":
        await _accept(ctx, p, side, body.accept_rules)
        due = datetime.fromisoformat(q["due_at"])
        if due <= datetime.now(UTC):
            raise conflict("too_old", "This finish date has already passed. Suggest a new one.")
        await jobs.set_dates(ctx.db, p, datetime.fromisoformat(q["starts_at"]), due)
        await jobs.settle(ctx.db, p)
    elif body.accept:
        await jobs.end(ctx.db, p, "agreed", q["by"])
        await jobs.settle(ctx.db, p)
    else:
        async with ctx.db.system() as db:
            await db.run("update projects set ask = null where id = %(p)s", p=pid)
    kind = f"{q['kind']}_{'agreed' if body.accept else 'refused'}"
    await jobs.event(ctx.db, pid, kind, side, ctx.uid, body.note or None, **({"starts_at": q["starts_at"], "due_at": q["due_at"]} if q["kind"] == "dates" else {}))
    await jobs.tell(ctx.db, p, jobs.OTHER[side], f"{'Agreed' if body.accept else 'Not agreed'}: {p['title']}", body.note)
    await ctx.audit(f"project.{kind}", org=p[f"{side}_org"], target=("project", pid))
    return {"ok": True}


class WhyIn(In):
    reason: Reason


@router.post("/projects/{pid}/end")
async def end(pid: UUID, body: WhyIn, ctx: User):
    """Before the dates are agreed, either side can step back. After that both must agree, or our team decides."""
    p, side = await _job(ctx, pid, act="end")
    async with ctx.db.system() as db:
        gone = bool(p["client_org"]) and await db.val("select status <> 'active' from organisations where id = %(o)s", o=p[f"{jobs.OTHER[side]}_org"])
        if p["status"] == "agreeing" or gone:
            await jobs.end(db, p, "declined" if p["status"] == "agreeing" else "other_side_gone", side)
            await jobs.settle(db, p)
        else:
            await db.run("update projects set ask = %(a)s where id = %(p)s", a={"kind": "end", "by": side, "at": datetime.now(UTC).isoformat(), "reason": body.reason}, p=pid)
    now = p["status"] == "agreeing" or gone
    await jobs.event(ctx.db, pid, "ended" if now else "end_asked", side, ctx.uid, body.reason)
    if not now and p["client_org"] is None:
        await jobs.open_case(ctx.db, p, "end", body.reason, side, about=p["contractor_org"], by=ctx.uid)
    await jobs.tell(ctx.db, p, jobs.OTHER[side], f"{'Job closed' if now else 'The other side wants to end this job'}: {p['title']}", body.reason)
    await ctx.audit("project.ended" if now else "project.end_asked", org=p[f"{side}_org"], target=("project", pid), reason=body.reason)
    return {"ended": bool(now)}


# ---------- The work ----------
class StartIn(In):
    started_at: AwareDatetime
    note: Note = ""


@router.post("/projects/{pid}/start")
async def start(pid: UUID, body: StartIn, ctx: User):
    p, side = await _job(ctx, pid, act="start")
    now = datetime.now(UTC)
    if body.started_at > now + timedelta(minutes=5):
        raise invalid("started_at", "Record the start once the work has started.")
    if body.started_at < min(p["starts_at"], p["created_at"]) - timedelta(days=365):
        raise invalid("started_at", "Check the year.")
    async with ctx.db.system() as db:
        await db.run("update projects set status = 'in_progress', started_at = least(%(s)s, now()) where id = %(p)s", s=body.started_at, p=pid)
    await jobs.event(ctx.db, pid, "started", side, ctx.uid, body.note or None, started_at=body.started_at)
    await jobs.tell(ctx.db, p, "client", f"Work has started: {p['title']}", body.note)
    await ctx.audit("project.started", org=p["contractor_org"], target=("project", pid))
    return {"ok": True}


class NewsIn(In):
    note: Text
    progress: Annotated[int, Field(ge=0, le=99)]


@router.post("/projects/{pid}/updates", status_code=201)
async def news(pid: UUID, body: NewsIn, ctx: User):
    p, side = await _job(ctx, pid, act="update")
    await ctx.limit("project_news", 20, 86400)
    async with ctx.db.system() as db:
        await db.run("update projects set progress = %(n)s, last_update_at = now() where id = %(p)s", n=body.progress, p=pid)
    await jobs.event(ctx.db, pid, "news", side, ctx.uid, body.note, progress=body.progress)
    await jobs.tell(ctx.db, p, "client", f"News about {p['title']}: {body.progress}% done", body.note[:1000])
    return {"ok": True}


class FinishIn(In):
    finished_at: AwareDatetime
    proof_note: Text
    proof_reference: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] | None = None


@router.post("/projects/{pid}/finish")
async def finish(pid: UUID, body: FinishIn, ctx: User):
    """The finished work with its proof. It only counts once the client, or our team, confirms it."""
    p, side = await _job(ctx, pid, act="finish")
    now = datetime.now(UTC)
    if body.finished_at > now + timedelta(minutes=5):
        raise invalid("finished_at", "Send this once the work is finished.")
    if body.finished_at < p["started_at"]:
        raise invalid("finished_at", "The work cannot finish before it started.")
    if len(body.proof_note) < 20:
        raise invalid("proof_note", "Describe what you delivered in a sentence or two.")
    async with ctx.db.system() as db:
        seen = await db.val("select count(*) from media where project_id = %(p)s and stage = 'finished' and status not in ('processing','broken')", p=pid)
        if p["kind"] == "works" and seen < 2:
            raise conflict("proof_missing", "Add at least two pictures of the finished work first.")
        if p["kind"] != "works" and not seen and not body.proof_reference:
            raise conflict("proof_missing", "Add a picture of the finished work, or the number of a signed delivery note or certificate.")
        # Sent long after the date it claims, the claim alone does not make it on time.
        late = body.finished_at.date() > p["due_at"].date() or now > p["due_at"] + timedelta(days=7)
        await db.run("""update projects set status = 'checking', finished_at = least(%(f)s, now()), finish_sent_at = now(), proof_note = %(n)s, proof_reference = %(r)s, progress = 100, was_late = was_late or %(l)s, ask = null where id = %(p)s""",
                     f=body.finished_at, n=body.proof_note, r=body.proof_reference or None, l=late, p=pid)
    await jobs.settle(ctx.db, p)
    await jobs.event(ctx.db, pid, "finish_sent", side, ctx.uid, body.proof_note, finished_at=body.finished_at, reference=body.proof_reference)
    if p["client_org"] is None:
        await jobs.open_case(ctx.db, p, "proof", "The client is not on Afrivexis. Check the proof of the finished work.", "contractor", about=p["contractor_org"], by=ctx.uid)
    r = await jobs.rules(ctx.db)
    await jobs.tell(ctx.db, p, "client", f"Is this work finished? {p['title']}", f"{p['ref']} was sent as finished. Confirm it or send it back within {jobs.in_days(r['confirm_within'])}. After that our team decides from the proof.")
    await ctx.audit("project.finish_sent", org=p["contractor_org"], target=("project", pid))
    return {"ok": True}


class ConfirmIn(In):
    accept: bool
    note: Note = ""
    fix_by: AwareDatetime | None = None
    name_ok: bool = False      # the public page may name this client


@router.post("/projects/{pid}/confirm")
async def confirm(pid: UUID, body: ConfirmIn, ctx: User):
    p, side = await _job(ctx, pid, act="confirm")
    if body.accept:
        async with ctx.db.system() as db:
            await db.run("update projects set status = 'completed', completed_by = 'client', completed_at = now(), client_may_be_named = %(n)s where id = %(p)s", n=body.name_ok, p=pid)
        await jobs.settle(ctx.db, p)
        await jobs.event(ctx.db, pid, "confirmed", side, ctx.uid, body.note or None)
        await jobs.tell(ctx.db, p, "contractor", f"Confirmed: {p['title']}", "The client confirmed the finished work. It now counts in your track record. You can show the pictures in the public gallery.")
    else:
        if len(body.note) < 10:
            raise invalid("note", "Say exactly what is missing or wrong.")
        if not body.fix_by or body.fix_by <= datetime.now(UTC):
            raise invalid("fix_by", "Choose a fair date for putting it right.")
        await _send_back(ctx, p, side, body.note, body.fix_by)
        most = (await jobs.rules(ctx.db))["most_send_backs"]
        if p["sent_back"] + 1 >= most:
            await jobs.open_case(ctx.db, p, "problem", f"The work was sent back {p['sent_back'] + 1} times. Last reason: {body.note}", "system", about=p["contractor_org"])
    await ctx.audit("project.confirmed" if body.accept else "project.sent_back", org=p["client_org"], target=("project", pid), reason=body.note or None)
    return {"ok": True}


async def _send_back(ctx: Ctx, p: dict[str, Any], side: str, note: str, fix_by: datetime) -> None:
    async with ctx.db.system() as db:
        await db.run("update projects set status = 'in_progress', progress = 90, sent_back = sent_back + 1, due_at = greatest(due_at, %(d)s), late_warned_at = null, last_update_at = now() where id = %(p)s", d=fix_by, p=p["id"])
    await jobs.event(ctx.db, p["id"], "sent_back", side, ctx.uid, note, fix_by=fix_by)
    await jobs.tell(ctx.db, p, "contractor", f"Sent back: {p['title']}", f"{note}\nPut it right by {fix_by:%d %B %Y}.")


class ProblemIn(In):
    fraud: bool = False
    note: Annotated[str, StringConstraints(strip_whitespace=True, min_length=20, max_length=4000)]


@router.post("/projects/{pid}/problem", status_code=201)
async def problem(pid: UUID, body: ProblemIn, ctx: User):
    """Either side can ask our team to look. While we do, the clock stops."""
    p, side = await _job(ctx, pid, act="problem")
    await ctx.limit("project_problem", 10, 86400)
    other = p[f"{jobs.OTHER[side]}_org"]
    cid = await jobs.open_case(ctx.db, p, "fraud" if body.fraud else "problem", body.note, side, about=other, by=ctx.uid)
    await ctx.audit("project.problem", org=p[f"{side}_org"], target=("project", pid), changes={"fraud": body.fraud})
    return {"id": cid}


class PaidIn(In):
    paid: Literal["on_time", "late", "no"]


@router.post("/projects/{pid}/paid")
async def paid(pid: UUID, body: PaidIn, ctx: User):
    p, side = await _job(ctx, pid, act="paid")
    async with ctx.db.system() as db:
        await db.run("update projects set paid = %(v)s where id = %(p)s", v=body.paid, p=pid)
    await jobs.event(ctx.db, pid, "paid", side, ctx.uid, None, paid=body.paid)
    await jobs.tell(ctx.db, p, "contractor", f"The client answered about payment: {p['title']}", "Open the job to read it. If it is wrong, tell us.")
    return {"ok": True}


# ---------- The other side of a case ----------
class ReplyIn(In):
    organisation_id: UUID
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=4000)]


@router.post("/project-cases/{cid}/reply")
async def reply(cid: UUID, body: ReplyIn, ctx: User):
    await ctx.require(body.organisation_id, "projects.manage")
    async with ctx.db.system() as db:
        if not await db.run("update project_cases set answer = %(a)s, answered_at = now() where id = %(c)s and organisation_id = %(o)s and status = 'open'", a=body.text, c=cid, o=body.organisation_id):
            raise not_found("An open case")
    await ctx.audit("project_case.answered", org=body.organisation_id, target=("project_case", cid))
    return {"ok": True}


@router.post("/project-cases/{cid}/appeal")
async def appeal(cid: UUID, body: ReplyIn, ctx: User):
    """An Owner can appeal once. This also works while the business is banned."""
    await ctx.require(body.organisation_id, "support.approve")
    days = (await jobs.rules(ctx.db))["appeal_within"]
    async with ctx.db.system() as db:
        c = await db.one("select * from project_cases where id = %(c)s and measure_org = %(o)s and status = 'decided' and measure <> 'none' for update", c=cid, o=body.organisation_id)
        if not c:
            raise not_found("A decision you can appeal")
        if c["appealed_at"]:
            raise conflict("appealed", "This decision was already appealed.")
        if c["decided_at"] < datetime.now(UTC) - timedelta(days=days):
            raise conflict("too_late", f"An appeal is possible within {days} days. Write to us if something new came up.")
        await db.run("update project_cases set status = 'appealed', appeal = %(a)s, appealed_at = now() where id = %(c)s", a=body.text, c=cid)
    await ctx.audit("project_case.appealed", org=body.organisation_id, target=("project_case", cid))
    return {"ok": True}


# ---------- Staff desk ----------
CASE = """c.id, c.project_id, c.organisation_id, c.reason, c.details, c.opened_side, c.answer, c.answered_at, c.answer_due, c.status, c.outcome, c.measure, c.measure_org, c.held_at, c.held_org, c.note, c.decided_by, c.decided_at, c.second_by, c.second_note,
    c.appeal, c.appealed_at, c.appeal_by, c.appeal_result, c.appeal_note, c.created_at, (select name from organisations where id = c.organisation_id) as about, coalesce(p.country_code, o.country_code) as country_code"""
CASES = f"select {CASE} from project_cases c left join projects p on p.id = c.project_id left join organisations o on o.id = c.organisation_id"  # noqa: S608
WAIT = ("open", "second", "appealed")


@router.get("/desk/projects")
async def desk(ctx: User, status: Literal["open", "second", "appealed", "decided"] = "open"):
    await ctx.require_staff("projects.check")
    async with ctx.db.system() as db:
        rows = await db.all(f"select * from ({CASES} where c.status = %(s)s) x where app.staff_in('projects.check', x.country_code) order by (reason = 'fraud') desc, created_at limit 200", s=status)  # noqa: S608
        for c in rows:
            c["job"] = await db.one("select ref, title, status, due_at from projects where id = %(p)s", p=c["project_id"]) if c["status"] in WAIT else None
            c["heard"] = _heard(c)
    return {"items": rows, "rules": await jobs.rules(ctx.db)}


def _heard(c: dict[str, Any]) -> bool:
    return c["reason"] not in ("proof", "new_dates", "end") and (c["answered_at"] is not None or c["answer_due"] < datetime.now(UTC))


async def _open(ctx: Ctx, db: Any, cid: UUID, *status: str) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """The case and its job, locked. Nobody decides about a business they belong to."""
    if not await db.val("select 1 from project_cases where id = %(c)s for update", c=cid):
        raise not_found("This case")
    c = await db.one(f"select * from ({CASES} where c.id = %(c)s) x where app.staff_in('projects.check', x.country_code)", c=cid)  # noqa: S608
    if not c:
        raise not_found("This case")
    if c["status"] not in status:
        raise conflict("not_now", "This case is not waiting for this step.")
    p = await db.one("select * from projects where id = %(p)s for update", p=c["project_id"]) if c["project_id"] else None
    for org in {c["organisation_id"], c["measure_org"], *((p["contractor_org"], p["client_org"]) if p else ())} - {None}:
        await _outsider(ctx, db, org)
    return c, p


@router.get("/desk/projects/{cid}")
async def desk_one(cid: UUID, ctx: User):
    """A closed case shows its decision. The job itself can only be read while the case waits for us, and never its price."""
    await ctx.require_staff("projects.check")
    async with ctx.db.system() as db:
        c, p = await _open(ctx, db, cid, *WAIT, "decided", "closed")
        c["heard"] = _heard(c)
        for k in ("decided_by", "second_by", "appeal_by"):
            c[k + "_me"] = c.pop(k) == ctx.uid
        c["earlier"] = await db.all("select id, reason, status, outcome, measure, decided_at from project_cases where organisation_id = %(o)s and id <> %(c)s order by created_at desc limit 20", o=c["organisation_id"], c=cid)
        c["record"] = await jobs.record(db, c["organisation_id"]) if c["organisation_id"] else None
        c["job"] = None
        if p and c["status"] in WAIT:
            keep = "id ref origin title description kind place country_code client_name status starts_at due_at first_due_at started_at finished_at finish_sent_at progress proof_note proof_reference sent_back ask".split()
            c["job"] = {k: p[k] for k in keep} | {"outside_client": p["client_org"] is None, "contractor": await db.val("select name from organisations where id = %(o)s", o=p["contractor_org"]),
                "events": await db.all("select id, kind, side, note, data, created_at from project_events where project_id = %(p)s order by id desc limit 300", p=p["id"]), "media": [public_picture(m | {"warnings": checks.explain(m["warnings"])}) for m in await db.all(PICTURES.replace(" from media", ", check_status, warnings from media"), p=p["id"])],
                "notice": await db.one("select id, ref, title, source_url from opportunities where id = %(i)s", i=p["opportunity_id"])}
    await ctx.audit("project_case.opened_by_staff", org=c["organisation_id"], target=("project_case", cid))
    return c


class RulesIn(In):
    remind_after: Annotated[int, Field(ge=1, le=30)]
    no_dates_after: Annotated[int, Field(ge=3, le=90)]
    lapse_after: Annotated[int, Field(ge=7, le=180)]
    warn_after: Annotated[int, Field(ge=1, le=60)]
    case_after: Annotated[int, Field(ge=2, le=120)]
    confirm_within: Annotated[int, Field(ge=3, le=60)]
    update_every: Annotated[int, Field(ge=3, le=90)]
    answer_within: Annotated[int, Field(ge=3, le=60)]
    appeal_within: Annotated[int, Field(ge=7, le=365)]
    most_send_backs: Annotated[int, Field(ge=2, le=10)]
    reason: Reason


@router.put("/desk/projects/rules")
async def set_rules(body: RulesIn, ctx: User):
    await ctx.require_staff("flags.manage")
    if not body.warn_after < body.case_after:
        raise invalid("case_after", "The warning must come before the case.")
    vals = body.model_dump(exclude={"reason"})
    old = await jobs.rules(ctx.db)
    async with ctx.db.system() as db:
        await db.run("update system_settings set value = %(v)s where key = 'project_rules'", v=vals)
    await ctx.audit("project_rules.changed", target=("setting", "project_rules"), changes={k: [old[k], v] for k, v in vals.items() if old[k] != v}, reason=body.reason)
    return vals


class ReportIn(In):
    organisation_id: UUID
    details: Annotated[str, StringConstraints(strip_whitespace=True, min_length=20, max_length=4000)]


@router.post("/desk/projects/cases", status_code=201)
async def report(body: ReportIn, ctx: User):
    """For a report about a business that has no job record here, such as a tender that was abandoned."""
    await ctx.require_staff("projects.check")
    async with ctx.db.system() as db:
        o = await db.one("select country_code from organisations where id = %(o)s and status = 'active'", o=body.organisation_id)
        if not o or not await db.val("select app.staff_in('projects.check', %(c)s)", c=o["country_code"]):
            raise not_found("This organisation")
        await _outsider(ctx, db, body.organisation_id)
        cid = await jobs.open_case(db, None, "report", body.details, "team", about=body.organisation_id, by=ctx.uid)
    await ctx.audit("project_case.opened", org=body.organisation_id, target=("project_case", cid), reason=body.details)
    return {"id": cid}


class HearIn(In):
    about: Side
    fraud: bool = False
    note: Annotated[str, StringConstraints(strip_whitespace=True, min_length=20, max_length=4000)]


@router.post("/desk/projects/cases/{cid}/hear")
async def hear(cid: UUID, body: HearIn, ctx: User):
    """Asks one side to answer something specific. A hold or a ban is only possible after this."""
    await ctx.require_staff("projects.check")
    async with ctx.db.system() as db:
        c, p = await _open(ctx, db, cid, "open")
        org = p[f"{body.about}_org"] if p else c["organisation_id"]
        if not org:
            raise conflict("not_here", "This client is not on Afrivexis.")
        days = (await jobs.rules(db))["answer_within"]
        await db.run("""update project_cases set reason = %(r)s, answer = case when organisation_id = %(o)s then answer end, organisation_id = %(o)s, details = left(details || E'\\n\\n' || %(n)s, 8000), answered_at = null, answer_due = now() + make_interval(days => %(d)s) where id = %(c)s""", r="fraud" if body.fraud else "report" if not p else "problem", o=org, n=body.note, d=days, c=cid)
    await jobs.ask_side(ctx.db, p, org, body.note, days)
    await ctx.audit("project_case.hear", org=org, target=("project_case", cid), reason=body.note)
    return {"ok": True}


async def _hold(db: Any, cid: UUID, org: UUID, on: bool) -> None:
    await db.run("update project_cases set held_at = case when %(y)s then coalesce(held_at, now()) end, held_org = %(o)s where id = %(c)s", y=on, o=org, c=cid)
    await db.run("update organisations set work_hold_at = (select max(held_at) from project_cases where held_org = %(o)s) where id = %(o)s", o=org)


@router.post("/desk/projects/cases/{cid}/hold")
async def hold_now(cid: UUID, body: WhyIn, ctx: User):
    """Only for fraud: no new work while we look. Everything else waits until the business is heard."""
    await ctx.require_staff("suspend")
    async with ctx.db.system() as db:
        c, _ = await _open(ctx, db, cid, "open")
        if c["reason"] != "fraud" or not c["organisation_id"]:
            raise conflict("not_fraud", "Work can only be stopped at once when the case is about fraud.")
        await _hold(db, cid, c["organisation_id"], True)
    await notify_org(ctx.db, c["organisation_id"], "projects.read", "account", "You cannot take new work while we look into a report", f"{body.reason}\nYou can still finish your running jobs. Please answer the case.", f"/orgs/{c['organisation_id']}/projects")
    await ctx.audit("project_case.held", org=c["organisation_id"], target=("project_case", cid), reason=body.reason)
    return {"ok": True}


@router.post("/desk/projects/cases/{cid}/lift")
async def lift(cid: UUID, body: WhyIn, ctx: User):
    """Ends a hold once the business has put things right. A ban ends through an appeal or the suspension desk."""
    await ctx.require_staff("suspend.lift")
    async with ctx.db.system() as db:
        c, _ = await _open(ctx, db, cid, "open", "decided")
        if not c["held_at"] or c["measure"] == "ban":
            raise conflict("no_hold", "This case has no hold to lift.")
        await _hold(db, cid, c["held_org"], False)
    await notify_org(ctx.db, c["held_org"], "projects.read", "account", "You can take new work again", body.reason, f"/orgs/{c['held_org']}/projects")
    await ctx.audit("project_case.lifted", org=c["held_org"], target=("project_case", cid), reason=body.reason)
    return {"ok": True}


class DecideIn(In):
    outcome: Literal["none", "confirm", "send_back", "more_time", "end"]
    due_at: AwareDatetime | None = None           # more time, or the date for putting it right
    fault: Literal["contractor", "client", "nobody"] = "nobody"  # when the job ends
    measure: Literal["none", "warning", "hold", "ban"] = "none"
    against: Side | None = None
    note: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=2000)]  # both sides read this


@router.post("/desk/projects/cases/{cid}")
async def decide(cid: UUID, body: DecideIn, ctx: User):
    await ctx.require_staff("projects.check")
    if body.measure in ("hold", "ban"):
        await ctx.require_staff("suspend")
    async with ctx.db.system() as db:
        c, p = await _open(ctx, db, cid, "open")
        target = _possible(c, p, body)
        ban = body.measure == "ban"
        await db.run("""update project_cases set status = %(s)s, outcome = %(o)s, measure = %(m)s, measure_org = %(t)s, note = %(n)s, decided_by = %(u)s, decided_at = now() where id = %(c)s""",
                     s="second" if ban else "decided", o=body.outcome, m=body.measure, t=target, n=body.note, u=ctx.uid, c=cid)
        if c["held_org"] and c["held_org"] != target:
            await _hold(db, cid, c["held_org"], False)
        if target:
            await _hold(db, cid, target, body.measure in ("hold", "ban"))
        if p:
            await _apply(ctx, p, body, c)
        if not ban:
            await _tell_decision(ctx, p, c["organisation_id"], target, body.measure, body.note)
        elif target:
            await notify_org(db, target, "projects.read", "account", "You cannot take new work right now", "We proposed to ban your business under the job rules. A second person on our team is checking this. We tell you what they decide.", f"/orgs/{target}/projects")
    await ctx.audit("project_case.ban_proposed" if ban else "project_case.decided", org=c["organisation_id"], target=("project_case", cid), changes={"outcome": body.outcome, "measure": body.measure, "against": target}, reason=body.note)
    return {"status": "second" if ban else "decided"}


def _possible(c: dict[str, Any], p: dict[str, Any] | None, body: DecideIn) -> UUID | None:
    """Refuses a decision that does not fit the job, and finds who a measure is against."""
    status = p["status"] if p else None
    if body.outcome == "confirm" and status != "checking":
        raise conflict("not_now", "Only finished work that was sent with proof can be confirmed.")
    if body.outcome == "send_back" and (status != "checking" or not body.due_at):
        raise conflict("not_now", "Sending back needs finished work and a date for putting it right.")
    if body.outcome == "more_time" and (status not in jobs.RUNNING or not (body.due_at or (p and p["ask"] and p["ask"]["kind"] == "dates"))):
        raise conflict("not_now", "More time needs a running job and a new date.")
    if body.due_at and body.due_at <= datetime.now(UTC):
        raise invalid("due_at", "Choose a date in the future.")
    if body.outcome == "end" and status not in ("agreeing", *jobs.RUNNING, "checking"):
        raise conflict("not_now", "This job is already closed.")
    if body.outcome == "none" and c["reason"] in ("late", "proof", "no_answer") and status in (*jobs.RUNNING, "checking"):
        raise conflict("decide", "This case needs a decision about the job itself.")
    if body.measure == "none":
        return None
    target = (p[f"{body.against}_org"] if body.against else None) if p else c["organisation_id"]
    if not target:
        raise invalid("against", "Say which side this is for. It must be a business on Afrivexis.")
    if body.measure in ("hold", "ban") and not (target == c["organisation_id"] and _heard(c)):
        raise conflict("not_heard", "Ask this business for its side first, and wait for its answer or the end of its time to answer.")
    return target


async def _apply(ctx: Ctx, p: dict[str, Any], body: DecideIn, c: dict[str, Any]) -> None:
    db, pid = ctx.db, p["id"]
    if body.outcome == "confirm":
        async with db.system():
            await db.run("update projects set status = 'completed', completed_by = 'team', completed_at = now(), ask = null where id = %(p)s", p=pid)
        await jobs.event(db, pid, "confirmed", "team", ctx.uid, body.note)
    elif body.outcome == "send_back":
        assert body.due_at
        await _send_back(ctx, p, "team", body.note, body.due_at)
    elif body.outcome == "more_time":
        q = p["ask"] or {}
        due = body.due_at or datetime.fromisoformat(q["due_at"])
        starts = datetime.fromisoformat(q["starts_at"]) if q.get("starts_at") and p["status"] == "planned" else p["starts_at"]
        if due <= max(starts, datetime.now(UTC)):
            raise invalid("due_at", "Choose a date after the start, and in the future.")
        await jobs.set_dates(db, p, starts, due)
        await jobs.event(db, pid, "dates_agreed", "team", ctx.uid, body.note, starts_at=starts, due_at=due)
    elif body.outcome == "end":
        await jobs.end(db, p, "decided", "team", body.fault)
        await jobs.event(db, pid, "ended", "team", ctx.uid, body.note, fault=body.fault)
    else:
        async with db.system():
            if p["ask"] and c["reason"] in ("new_dates", "end"):
                await db.run("update projects set ask = null where id = %(p)s", p=pid)
        await jobs.event(db, pid, "case_closed", "team", ctx.uid, body.note)


async def _tell_decision(ctx: Ctx, p: dict[str, Any] | None, about: UUID | None, target: UUID | None, measure: str, note: str) -> None:
    title = p["title"] if p else "the report about your business"
    extra = {"warning": "This is a written warning. It stays on your record with us.", "hold": "You cannot take new work until we lift this. You can still finish your running jobs."}
    for org in {about, target, *((p["contractor_org"], p["client_org"]) if p else ())} - {None}:
        text = f"\n{extra[measure]}\nAn Owner can appeal from this page." if org == target and measure in extra else ""
        await notify_org(ctx.db, org, "projects.read", "account", f"Our decision: {title}", note + text, f"/orgs/{org}/projects/{p['id']}" if p else f"/orgs/{org}/projects")


class SecondIn(In):
    approve: bool
    note: Reason


@router.post("/desk/projects/cases/{cid}/second")
async def second(cid: UUID, body: SecondIn, ctx: User):
    """A ban needs two people. The second reads the case again and can say no."""
    await ctx.require_staff("suspend")
    async with ctx.db.system() as db:
        c, p = await _open(ctx, db, cid, "second")
        org = c["measure_org"]
        if c["decided_by"] == ctx.uid:
            raise forbidden("Someone else on the team must confirm a ban.")
        if body.approve:
            await db.run("update project_cases set status = 'decided', second_by = %(u)s, second_note = %(n)s where id = %(c)s", u=ctx.uid, n=body.note, c=cid)
            await db.run("update organisations set status = 'suspended' where id = %(o)s and status = 'active'", o=org)
            await db.run("insert into admin_cases (kind, organisation_id, reason_code, decision_note, opened_by) values ('suspension', %(o)s, 'job_rules', %(n)s, %(u)s)", o=org, n=c["note"], u=c["decided_by"])
            await db.run("""insert into org_bans (organisation_id, case_id, registration_number, people) select o.id, %(c)s, app.registration_key(o.registration_number), array(select m.user_id from organisation_members m join member_roles r on r.membership_id = m.id and r.role_code = 'owner' where m.organisation_id = o.id and m.status = 'active')
                from organisations o where o.id = %(o)s on conflict do nothing""", o=org, c=cid)
            await db.run("update showcases set status = 'hidden' where organisation_id = %(o)s and status = 'live'", o=org)
        else:  # the person who proposed it keeps the case, and the hold ends
            await db.run("update project_cases set status = 'decided', measure = 'none', measure_org = null, second_by = %(u)s, second_note = %(n)s where id = %(c)s", u=ctx.uid, n=body.note, c=cid)
            await _hold(db, cid, org, False)
        days = (await jobs.rules(db))["appeal_within"]
        await notify_org(db, org, "org.read", "account", "Your business is banned from Afrivexis" if body.approve else "Your business is not banned", f"{c['note']}\nTwo people on our team agreed. An Owner can appeal within {days} days on this page." if body.approve else "A second person on our team did not agree. You can take new work again.", f"/orgs/{org}/projects")
        if p:
            other = p["client_org"] if org == p["contractor_org"] else p["contractor_org"]
            if other:
                await notify_org(db, other, "projects.read", "account", f"Our decision: {p['title']}", c["note"], f"/orgs/{other}/projects/{p['id']}")
        if body.approve:
            for x in await db.all("select * from projects where %(o)s in (contractor_org, client_org) and status in ('agreeing','planned','in_progress','checking') and id is distinct from %(p)s", o=org, p=c["project_id"]):
                await jobs.tell(db, x, "client" if x["contractor_org"] == org else "contractor", f"The other side of this job was banned: {x['title']}", "Your contract with them has not changed. You can close this job record.", f"job-banned:{x['id']}")
    await ctx.audit("organisation.banned" if body.approve else "project_case.ban_refused", org=org, target=("project_case", cid), reason=body.note)
    return {"ok": True}


class AppealIn(In):
    overturn: bool
    note: Reason


@router.post("/desk/projects/cases/{cid}/appeal")
async def decide_appeal(cid: UUID, body: AppealIn, ctx: User):
    await ctx.require_staff("suspend.lift")
    async with ctx.db.system() as db:
        c, p = await _open(ctx, db, cid, "appealed")
        org = c["measure_org"]
        if ctx.uid in (c["decided_by"], c["second_by"]):
            raise forbidden("Someone who was not part of the decision must look at the appeal.")
        await db.run("update project_cases set status = 'decided', appeal_by = %(u)s, appeal_result = %(r)s, appeal_note = %(n)s where id = %(c)s", u=ctx.uid, r="overturned" if body.overturn else "upheld", n=body.note, c=cid)
        if body.overturn:
            await _hold(db, cid, org, False)
            if c["measure"] == "ban":
                await db.run("update admin_cases set status = 'overturned', decided_by = %(u)s, decided_at = now(), decision_note = %(n)s where organisation_id = %(o)s and kind = 'suspension' and reason_code = 'job_rules' and status = 'open'", u=ctx.uid, n=body.note, o=org)
                if not await db.val("select 1 from admin_cases where organisation_id = %(o)s and kind = 'suspension' and status = 'open'", o=org):  # another suspension stays
                    await db.run("update organisations set status = 'active' where id = %(o)s and status = 'suspended'", o=org)
            if p and p["fault"] and p["fault"] != "nobody" and p[f"{p['fault']}_org"] == org:  # the record is corrected too
                await db.run("update projects set fault = 'nobody' where id = %(p)s", p=p["id"])
        await notify_org(db, org, "org.read", "account", "Your appeal was accepted" if body.overturn else "Your appeal was not accepted", body.note, f"/orgs/{org}/projects")
    await ctx.audit(f"project_case.appeal_{'overturned' if body.overturn else 'upheld'}", org=org, target=("project_case", cid), reason=body.note)
    return {"ok": True}
