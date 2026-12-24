"""Jobs won through Afrivexis, followed to proof of the finished work. The rules live here, so the pages, the worker and the staff desk all apply the same ones."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from .batch import Faults, each
from .db import Db, transaction
from .notify import notify_org

RUNNING = ("planned", "in_progress")
OTHER = {"contractor": "client", "client": "contractor"}
WAITING = "status in ('open','second')"
SETTLED = ("late", "no_dates", "no_answer", "new_dates", "end", "proof")  # these end by themselves once both sides agree


async def rules(db: Db) -> dict[str, int]:
    async with db.system():
        return await db.val("select value from system_settings where key = 'project_rules'")


async def event(db: Db, pid: UUID, kind: str, side: str, actor: UUID | None = None, note: str | None = None, **data: Any) -> None:
    async with db.system():
        await db.insert("project_events", project_id=pid, kind=kind, side=side, actor_id=actor, note=note, data={k: v.isoformat() if isinstance(v, datetime) else v for k, v in data.items()} or None)


async def tell(db: Db, p: dict[str, Any], side: str, title: str, body: str = "", dedupe: str | None = None, category: str = "projects") -> None:
    if org := p[f"{side}_org"]:
        await notify_org(db, org, "projects.manage", category, title, body, f"/orgs/{org}/projects/{p['id']}", dedupe)


async def open_project(db: Db, *, by: UUID | None, side: str, note: str | None = None, **v: Any) -> dict[str, Any]:
    async with db.system():
        related = bool(v.get("client_org") and await db.val("select 1 from organisation_members a join organisation_members b on b.user_id = a.user_id and b.status = 'active' where a.status = 'active' and a.organisation_id = %(a)s and b.organisation_id = %(b)s limit 1", a=v["contractor_org"], b=v["client_org"]))
        p = await db.insert("projects", "*", created_by=by, related=related, **v)
        await event(db, p["id"], "won", side, by, note)
    return p


async def open_case(db: Db, p: dict[str, Any] | None, reason: str, details: str, side: str, *, about: UUID | None, by: UUID | None = None) -> UUID:
    """One open case for each job. A second problem on the same job joins the first."""
    async with db.system():
        days = (await rules(db))["answer_within"]
        if p and (old := await db.one(f"select id, status from project_cases where project_id = %(p)s and {WAITING} for update", p=p["id"])):  # noqa: S608
            if reason not in ("problem", "fraud") or old["status"] != "open":
                return old["id"]
            # A person speaking up counts for more than a clock. The business it is about gets its full time to answer the new words.
            await db.run("""update project_cases set reason = case when reason = 'fraud' then reason else %(r)s end, details = left(details || E'\\n\\n' || %(d)s, 8000), answer = case when %(o)s::uuid is null or organisation_id = %(o)s then answer end,
                organisation_id = coalesce(%(o)s, organisation_id), answered_at = case when %(o)s::uuid is null then answered_at end, answer_due = case when %(o)s::uuid is null then answer_due else now() + make_interval(days => %(n)s) end where id = %(c)s""", r=reason, d=details, o=about, n=days, c=old["id"])
            await ask_side(db, p, about, details, days)
            return old["id"]
        c = await db.insert("project_cases", project_id=p["id"] if p else None, organisation_id=about, reason=reason, details=details, opened_side=side, opened_by=by, answer_due=datetime.now(UTC) + timedelta(days=days))
        if p:
            await event(db, p["id"], "case_opened", side, by, details if reason not in ("problem", "fraud") else None, reason=reason)
        if reason not in ("proof", "new_dates", "end"):
            await ask_side(db, p, about, details, days)
    return c["id"]


async def ask_side(db: Db, p: dict[str, Any] | None, org: UUID | None, details: str, days: int) -> None:
    if org:
        await notify_org(db, org, "projects.manage", "account", f"We need your side: {p['title'] if p else 'a report about your business'}", f"{details}\nAnswer within {days} days. A person on our team then decides.", f"/orgs/{org}/projects/{p['id']}" if p else f"/orgs/{org}/projects")


async def settle(db: Db, p: dict[str, Any]) -> None:
    async with db.system():
        await db.run("update project_cases set status = 'closed' where project_id = %(p)s and status = 'open' and reason = any(%(r)s)", p=p["id"], r=list(SETTLED))  # noqa: S608


async def set_dates(db: Db, p: dict[str, Any], starts: datetime, due: datetime) -> None:
    async with db.system():
        await db.run("""update projects set starts_at = %(s)s, due_at = %(d)s, first_due_at = coalesce(first_due_at, %(d)s), late_warned_at = null, ask = null, status = case when status = 'agreeing' then 'planned' else status end where id = %(p)s""", s=starts, d=due, p=p["id"])


async def end(db: Db, p: dict[str, Any], reason: str, by: str, fault: str = "nobody") -> None:
    async with db.system():
        await db.run("update projects set status = 'ended', ask = null, ended_reason = %(r)s, ended_by = %(b)s, fault = %(f)s where id = %(p)s", r=reason, b=by, f=fault, p=p["id"])


async def blocked(db: Db, org: UUID) -> str | None:
    """Why this business cannot take new work right now, or nothing."""
    async with db.system():
        if await db.val("select 1 from organisations where id = %(o)s and work_hold_at is not null", o=org):
            return "Your business cannot take new work right now under the job rules. Finish or settle your open job first, or appeal."
        if await db.val("select 1 from project_cases c join projects p on p.id = c.project_id where p.contractor_org = %(o)s and p.status in ('planned','in_progress') and c.reason = 'late' and c.status in ('open','second') limit 1", o=org):
            return "You have a job that is more than two weeks late. Send the finished work or agree a new date before you take new work."
    return None


async def banned(db: Db, uid: UUID, registration: str | None) -> bool:
    async with db.system():
        return bool(await db.val("select 1 from org_bans where lifted_at is null and (%(u)s = any(people) or registration_number = app.registration_key(%(r)s::text)) limit 1", u=uid, r=registration))


async def record(db: Db, org: UUID) -> dict[str, Any]:
    """The track record anyone may read. Only counts, and only jobs between businesses that have nobody in common."""
    async with db.system():
        r = await db.one("""select count(*) filter (where won and p.status = 'completed') as finished,
              count(*) filter (where won and p.status = 'completed' and (completed_by = 'team' or c.verification_level > 0 or c.institution_status = 'approved')) as checked,
              count(*) filter (where won and p.status = 'completed' and not was_late) as on_time,
              count(*) filter (where won and p.status = 'ended' and fault = 'contractor') as unfinished,
              count(*) filter (where won and p.status = 'ended' and origin = 'rfq' and ended_reason = 'declined' and ended_by = 'contractor') as turned_down,
              count(*) filter (where won and p.status in ('planned','in_progress','checking')) as running,
              count(*) filter (where not won and p.status = 'completed') as given, count(*) filter (where not won and p.status = 'ended' and fault = 'client') as let_down,
              count(*) filter (where not won and paid is not null) as paid_answers, count(*) filter (where not won and paid = 'on_time') as paid_on_time
            from (select p.*, p.contractor_org = %(o)s as won from projects p where not p.related and %(o)s in (p.contractor_org, p.client_org)) p left join organisations c on c.id = p.client_org""", o=org)
        assert r
        r["on_hold"] = bool(await db.val("select 1 from organisations where id = %(o)s and work_hold_at is not null", o=org))
    if r["paid_answers"] < 3:  # a smaller group would point at one business
        r["paid_answers"] = r["paid_on_time"] = 0
    return r


def in_days(n: int) -> str:
    return "1 day" if n == 1 else f"{n} days"


async def follow_up() -> int:
    """Worker job: reminders, warnings and cases, on the days the rules name. It never decides anything about a business."""
    n = 0
    async with transaction() as db:
        r, now = await rules(db), datetime.now(UTC)
        if not await db.val("select enabled from feature_flags where key = 'projects'"):
            return 0
        ids = await db.all("select id from projects where status in ('agreeing','planned','in_progress','checking') order by id")
    faults = Faults()

    async def look(db: Db, x: dict[str, Any]) -> None:
        nonlocal n
        p = await db.one("select * from projects where id = %(i)s and status in ('agreeing','planned','in_progress','checking') and exists (select 1 from organisations o where o.id = contractor_org and o.status = 'active') for update skip locked", i=x["id"])
        if p and not await db.val(f"select 1 from project_cases where project_id = %(p)s and {WAITING}", p=p["id"]):  # noqa: S608
            n += await _follow(db, p, r, now)
    await each(faults, "job", ids, look)
    faults.report()
    return n


async def _follow(db: Db, p: dict[str, Any], r: dict[str, int], now: datetime) -> int:
    def since(t: datetime) -> float:
        return (now - t).total_seconds() / 86400

    # After our team decided, the job gets a fair stretch before the clock can open a new case.
    decided = await db.val("select max(decided_at) from project_cases where project_id = %(p)s", p=p["id"])
    rest = decided is not None and since(decided) < r["case_after"]
    pid, title, ask, status = p["id"], p["title"], p["ask"], p["status"]
    asked = since(datetime.fromisoformat(ask["at"])) if ask else 0
    if ask and asked >= r["remind_after"]:
        await tell(db, p, OTHER[ask["by"]], f"Waiting for your answer: {title}", "The other side asked about the dates or about ending the job.", f"job-ask:{pid}:{ask['at']}")
    if status == "agreeing":
        age, late_side = since(p["created_at"]), OTHER[ask["by"]] if ask else "contractor"
        if p["origin"] == "rfq" and age >= r["no_dates_after"] and not rest:
            await open_case(db, p, "no_dates", f"The job was won {int(age)} days ago and has no agreed dates.", "system", about=p[f"{late_side}_org"])
        elif p["origin"] != "rfq" and age >= r["lapse_after"]:
            if ask and ask["by"] == "contractor":  # the client never came, so the winner's own dates count and our team checks the proof later
                await db.run("update projects set client_org = null, related = false where id = %(p)s", p=pid)
                await set_dates(db, p, datetime.fromisoformat(ask["starts_at"]), datetime.fromisoformat(ask["due_at"]))
                await event(db, pid, "client_silent", "system")
            else:
                await end(db, p, "not_accepted", "system")
                await event(db, pid, "lapsed", "system")
        elif not ask and age >= r["remind_after"]:
            await tell(db, p, "contractor", f"Agree the dates: {title}", "Say when you start and when you finish. The job rules ask for this within 14 days." if p["origin"] == "rfq" else "Say when you start and when you finish.", f"job-dates:{pid}")
        else:
            return 0
        return 1
    if status == "checking":
        wait = since(p["finish_sent_at"])
        if wait >= r["confirm_within"] and not rest:
            await open_case(db, p, "no_answer", f"The finished work was sent {int(wait)} days ago and the client has not answered.", "system", about=p["client_org"])
        elif wait >= r["remind_after"]:
            step = 2 if wait >= 2 * r["remind_after"] else 1
            await tell(db, p, "client", f"Is this work finished? {title}", f"Confirm it or send it back. After {in_days(r['confirm_within'])} our team decides from the proof.", f"job-check:{pid}:{p['finish_sent_at'].isoformat()}:{step}")
        else:
            return 0
        return 1
    late = since(p["due_at"])
    if ask and ask["by"] == "contractor" and asked < r["confirm_within"] and datetime.fromisoformat(ask["at"]) <= p["due_at"]:
        return 0  # a question asked in time stops the clock for a while
    if late >= r["case_after"] and not rest:
        await open_case(db, p, "late", f"The job was due on {p['due_at']:%d %B %Y} and is {int(late)} days late.", "system", about=p["contractor_org"])
        await tell(db, p, "client", f"We are looking into a late job: {title}", "Our team asked the business for its side. Tell us if you know more.", f"job-late-client:{pid}:{p['due_at'].isoformat()}")
    elif late >= r["warn_after"] and not p["late_warned_at"]:
        await db.run("update projects set late_warned_at = now() where id = %(p)s", p=pid)
        await event(db, pid, "warned", "system")
        await tell(db, p, "contractor", f"Warning, this job is late: {title}", f"It was due on {p['due_at']:%d %B %Y}. Send the finished work, or agree a new date. After {in_days(r['case_after'])} our team opens a case and you cannot send new quotations.", f"job-warn:{pid}:{p['due_at'].isoformat()}", "account")
    elif late > 0:
        await tell(db, p, "contractor", f"This job is due: {title}", "Send the finished work with proof, or ask the client for a new date.", f"job-due:{pid}:{p['due_at'].isoformat()}")
    elif status == "planned" and since(p["starts_at"]) >= r["remind_after"]:
        await tell(db, p, "contractor", f"Did you start? {title}", f"The agreed start was {p['starts_at']:%d %B %Y}.", f"job-start:{pid}:{p['starts_at'].isoformat()}")
    elif late > -r["remind_after"]:
        await tell(db, p, "contractor", f"Due on {p['due_at']:%d %B %Y}: {title}", "If you need more time, ask before the date passes.", f"job-soon:{pid}:{p['due_at'].isoformat()}")
    elif status == "in_progress" and since(p["last_update_at"] or p["started_at"]) >= r["update_every"]:
        last = p["last_update_at"] or p["started_at"]
        await tell(db, p, "contractor", f"How is it going? {title}", "Send the client a short update, with a picture if there is something to see.", f"job-news:{pid}:{last.isoformat()}:{int(since(last) // r['update_every'])}")
    else:
        return 0
    return 1
