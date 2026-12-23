"""Entrepreneur journey, ideas, skills, mentors, programmes and impact figures."""
from datetime import UTC, date, datetime
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import EmailStr

from ..context import Ctx, Public, User
from ..errors import conflict, forbidden, not_found
from ..notify import notify
from .common import In, Long, Page, Reason, Short, Size, Text, Url

router = APIRouter(prefix="/impact", tags=["impact"])


# ---------- Journey ----------
@router.get("/journey")
async def journey(ctx: Public):
    await ctx.feature("impact")
    steps = await ctx.db.all("select s.id, s.position, s.title, s.purpose, s.tasks, s.link, a.slug as lesson_slug, a.title as lesson_title, a.minutes from journey_steps s left join articles a on a.kind = 'lesson' and a.slug = s.lesson_slug and a.status = 'published' order by s.position")
    done: dict[Any, Any] = {r["step_id"]: r for r in await ctx.db.all("select * from journey_progress where user_id = %(u)s", u=ctx.uid)} if ctx.maybe_user else {}
    for s in steps:
        p = done.get(s["id"])
        s["tasks_done"], s["notes"], s["completed_at"] = (p["tasks_done"], p["notes"], p["completed_at"]) if p else ([], None, None)
    return {"steps": steps, "completed": sum(bool(s["completed_at"]) for s in steps)}


class StepIn(In):
    tasks_done: list[int] = []
    notes: Long | None = None


@router.put("/journey/{sid}")
async def do_step(sid: UUID, body: StepIn, ctx: User):
    tasks = await ctx.db.val("select tasks from journey_steps where id = %(s)s", s=sid)
    if tasks is None:
        raise not_found("This step")
    ticked = sorted({t for t in body.tasks_done if 0 <= t < len(tasks)})
    return await ctx.db.one(
        """insert into journey_progress (user_id, step_id, tasks_done, notes, completed_at) values (%(u)s, %(s)s, %(t)s, %(n)s, case when %(all)s then now() end)
           on conflict (user_id, step_id) do update set tasks_done = excluded.tasks_done, notes = excluded.notes, completed_at = case when %(all)s then coalesce(journey_progress.completed_at, now()) end returning tasks_done, notes, completed_at""",
        u=ctx.uid, s=sid, t=ticked, n=body.notes, all=len(ticked) == len(tasks))


class IdeaIn(In):
    name: Short
    problem: Long | None = None
    customer: Long | None = None
    solution: Long | None = None
    evidence: Long | None = None
    revenue: Long | None = None
    costs: Long | None = None
    next_test: Long | None = None


@router.get("/ideas")
async def ideas(ctx: User):
    return await ctx.db.all("select * from business_ideas where user_id = %(u)s order by updated_at desc", u=ctx.uid)


@router.post("/ideas", status_code=201)
async def add_idea(body: IdeaIn, ctx: User):
    if await ctx.db.val("select count(*) from business_ideas where user_id = %(u)s", u=ctx.uid) >= 20:
        raise conflict("too_many", "You can keep up to 20 ideas. Remove one first.")
    return await ctx.db.insert("business_ideas", user_id=ctx.uid, **body.model_dump())


@router.put("/ideas/{iid}")
async def edit_idea(iid: UUID, body: IdeaIn, ctx: User):
    if not await ctx.db.update("business_ideas", {"id": iid}, body.model_dump(), "id"):
        raise not_found("This idea")
    return {"ok": True}


@router.delete("/ideas/{iid}")
async def drop_idea(iid: UUID, ctx: User):
    await ctx.db.run("delete from business_ideas where id = %(i)s", i=iid)
    return {"ok": True}


# ---------- Skills ----------
class SkillsIn(In):
    headline: str = ""
    summary: Long | None = None
    skills: list[Short] = []
    work_types: list[Literal["full_time", "part_time", "contract", "freelance", "apprenticeship", "internship", "volunteer"]] = []
    visibility: Literal["private", "applications", "members"] = "private"


@router.get("/skills")
async def skills(ctx: User):
    p = await ctx.db.one("select headline, summary, skills, work_types, visibility from skills_profiles where user_id = %(u)s", u=ctx.uid) or SkillsIn().model_dump()
    p["entries"] = await ctx.db.all("select * from skills_entries where user_id = %(u)s order by kind, started_on desc nulls last", u=ctx.uid)
    p["applications"] = await ctx.db.all("select a.opportunity_id, a.status, a.created_at, o.title, o.buyer_name, o.details from applications a join opportunities o on o.id = a.opportunity_id where a.user_id = %(u)s order by a.created_at desc", u=ctx.uid)
    return p


@router.put("/skills")
async def set_skills(body: SkillsIn, ctx: User):
    v = body.model_dump()
    v["skills"] = list(dict.fromkeys(v["skills"]))[:60]
    await ctx.db.run("""insert into skills_profiles (user_id, headline, summary, skills, work_types, visibility) values (%(u)s, %(headline)s, %(summary)s, %(skills)s, %(work_types)s, %(visibility)s)
        on conflict (user_id) do update set headline = excluded.headline, summary = excluded.summary, skills = excluded.skills, work_types = excluded.work_types, visibility = excluded.visibility""", u=ctx.uid, **v)
    return {"ok": True}


class EntryIn(In):
    kind: Literal["qualification", "experience", "portfolio", "reference"]
    title: Short
    organisation: str | None = None
    started_on: date | None = None
    ended_on: date | None = None
    description: Long | None = None
    url: Url | None = None


@router.post("/skills/entries", status_code=201)
async def add_entry(body: EntryIn, ctx: User):
    return await ctx.db.insert("skills_entries", user_id=ctx.uid, **body.model_dump())


@router.delete("/skills/entries/{eid}")
async def drop_entry(eid: UUID, ctx: User):
    await ctx.db.run("delete from skills_entries where id = %(e)s and user_id = %(u)s", e=eid, u=ctx.uid)
    return {"ok": True}


# ---------- Mentors ----------
class MentorIn(In):
    headline: Short
    about: Text
    topics: list[Short] = []
    country_code: str | None = None
    availability: str | None = None


@router.get("/mentors")
async def mentors(ctx: User, q: str | None = None, page: Page = 1, size: Size = 20):
    return await ctx.db.page("select m.user_id as id, p.display_name, m.headline, m.about, m.topics, m.country_code, m.availability, count(*) over() as total_ from mentor_profiles m join people p on p.id = m.user_id where m.status = 'listed' and (%(q)s::text is null or m.headline || ' ' || m.about || ' ' || array_to_string(m.topics, ' ') ilike '%%' || %(q)s || '%%') order by p.display_name", page, size, q=q)


@router.get("/mentors/me")
async def my_mentoring(ctx: User):
    return {"profile": await ctx.db.one("select * from mentor_profiles where user_id = %(u)s", u=ctx.uid),
            "requests": await ctx.db.all("select r.id, r.message, r.status, r.created_at, r.mentor_id = %(u)s as incoming, p.display_name, p.id as person_id from mentor_requests r join people p on p.id = case when r.mentor_id = %(u)s then r.user_id else r.mentor_id end where %(u)s in (r.mentor_id, r.user_id) order by r.created_at desc", u=ctx.uid)}


@router.put("/mentors/me")
async def be_mentor(body: MentorIn, ctx: User):
    if await ctx.db.val("select 1 from mentor_profiles where user_id = %(u)s", u=ctx.uid):
        await ctx.db.update("mentor_profiles", {"user_id": ctx.uid}, body.model_dump(), "user_id")
        async with ctx.db.system() as db:  # an edited profile goes back to review
            await db.run("update mentor_profiles set status = 'pending' where user_id = %(u)s and status <> 'refused'", u=ctx.uid)
    else:
        await ctx.db.insert("mentor_profiles", "user_id", user_id=ctx.uid, **body.model_dump())
    return {"status": "pending"}


class AskMentor(In):
    message: Text


@router.post("/mentors/{mid}/requests", status_code=201)
async def ask_mentor(mid: UUID, body: AskMentor, ctx: User):
    await ctx.limit("mentor", 10, 86400)
    if mid == ctx.uid or not await ctx.db.val("select 1 from mentor_profiles where user_id = %(m)s and status = 'listed'", m=mid):
        raise not_found("This mentor")
    if await ctx.db.val("select 1 from mentor_requests where mentor_id = %(m)s and user_id = %(u)s and status = 'pending'", m=mid, u=ctx.uid):
        raise conflict("already_asked", "You already have an open request with this mentor.")
    row = await ctx.db.insert("mentor_requests", mentor_id=mid, user_id=ctx.uid, message=body.message)
    await notify(ctx.db, mid, "connections", f"{ctx.user['display_name']} asked for mentoring", body.message[:500], "/impact/mentors")
    return row


class MentorAnswer(In):
    answer: Literal["accepted", "declined", "completed"]


@router.post("/mentor-requests/{rid}")
async def answer_mentor(rid: UUID, body: MentorAnswer, ctx: User):
    r = await ctx.db.one("update mentor_requests set status = %(s)s where id = %(r)s and mentor_id = %(u)s and status = %(from)s returning user_id", s=body.answer, r=rid, u=ctx.uid, **{"from": "accepted" if body.answer == "completed" else "pending"})
    if not r:
        raise not_found("This request")
    conv = None
    if body.answer == "accepted":
        async with ctx.db.system() as db:
            from .network import _start_conversation
            conv = await _start_conversation(db, "Mentoring", [("user_id", ctx.uid), ("user_id", r["user_id"])])
    if body.answer != "completed":
        await notify(ctx.db, r["user_id"], "connections", f"{ctx.user['display_name']} {body.answer} your mentoring request", link=f"/messages/{conv}" if conv else None)
    return {"ok": True, "conversation_id": conv}


# ---------- Programmes and cohorts ----------
class ProgrammeIn(In):
    name: Short
    description: Text
    sponsor_name: str | None = None
    is_public: bool = False
    status: Literal["draft", "active", "completed", "cancelled"] = "draft"
    starts_on: date | None = None
    ends_on: date | None = None


@router.get("/programmes")
async def programmes(ctx: Public):
    rows = await ctx.db.all("select id, organisation_id, name, description, sponsor_name, status, starts_on, ends_on from programmes where is_public and status in ('active','completed') order by starts_on desc nulls last")
    async with ctx.db.system() as db:
        for r in rows:
            r["organisation"] = await db.val("select name from organisations where id = %(o)s", o=r.pop("organisation_id"))
    return rows


@router.get("/organisations/{org}/programmes")
async def org_programmes(org: UUID, ctx: User):
    await ctx.require(org, "programme.manage")
    ps = await ctx.db.all("select * from programmes where organisation_id = %(o)s order by created_at desc", o=org)
    for p in ps:
        p["cohorts"] = await ctx.db.all("select c.*, (select count(*) from cohort_members m where m.cohort_id = c.id and m.status = 'active') as active, (select count(*) from cohort_members m where m.cohort_id = c.id and m.status = 'completed') as completed, (select count(*) from cohort_members m where m.cohort_id = c.id and m.status = 'invited') as invited from cohorts c where programme_id = %(p)s order by created_at", p=p["id"])
    return ps


@router.post("/organisations/{org}/programmes", status_code=201)
async def add_programme(org: UUID, body: ProgrammeIn, ctx: User):
    await ctx.feature("programmes")
    await ctx.require(org, "programme.manage")
    row = await ctx.db.insert("programmes", organisation_id=org, created_by=ctx.uid, **body.model_dump())
    await ctx.audit("programme.created", org=org, target=("programme", row["id"]))
    return row


@router.put("/programmes/{pid}")
async def edit_programme(pid: UUID, body: ProgrammeIn, ctx: User):
    row = await ctx.db.update("programmes", {"id": pid}, body.model_dump(), "organisation_id")
    if not row:
        raise not_found("This programme")
    await ctx.audit("programme.edited", org=row["organisation_id"], target=("programme", pid))
    return {"ok": True}


class CohortIn(In):
    name: Short
    starts_on: date | None = None
    ends_on: date | None = None
    milestones: list[Short] = []


async def _manages(ctx: Ctx, pid: UUID) -> UUID:
    org = await ctx.db.val("select organisation_id from programmes where id = %(p)s", p=pid)
    await ctx.require(org, "programme.manage")
    return org


@router.post("/programmes/{pid}/cohorts", status_code=201)
async def add_cohort(pid: UUID, body: CohortIn, ctx: User):
    org = await _manages(ctx, pid)
    row = await ctx.db.insert("cohorts", programme_id=pid, **body.model_dump())
    await ctx.audit("cohort.created", org=org, target=("cohort", row["id"]))
    return row


@router.get("/cohorts/{cid}")
async def cohort(cid: UUID, ctx: User):
    c = await ctx.db.one("select c.*, p.name as programme, p.organisation_id from cohorts c join programmes p on p.id = c.programme_id where c.id = %(c)s", c=cid)
    if not c:
        raise not_found("This cohort")
    await ctx.require(c["organisation_id"], "programme.manage")
    async with ctx.db.system() as db:  # names only, and progress only after the person agreed
        c["members"] = await db.all("select m.id, u.display_name, m.status, m.consented_at, case when m.consented_at is not null then m.milestones_done else '{}' end as milestones_done from cohort_members m join users u on u.id = m.user_id where m.cohort_id = %(c)s order by u.display_name", c=cid)
    return c


class AddMembers(In):
    emails: list[EmailStr]


@router.post("/cohorts/{cid}/members", status_code=201)
async def invite_members(cid: UUID, body: AddMembers, ctx: User):
    """Invites people who already have accounts. The answer never says which addresses have one."""
    c = await ctx.db.one("select c.id, c.name, p.organisation_id, p.name as programme from cohorts c join programmes p on p.id = c.programme_id where c.id = %(c)s", c=cid)
    if not c:
        raise not_found("This cohort")
    await ctx.require(c["organisation_id"], "programme.manage")
    await ctx.limit("cohort_invite", 20, 3600)
    async with ctx.db.system() as db:
        for e in {x.lower() for x in body.emails[:200]}:
            uid = await db.val("insert into cohort_members (cohort_id, user_id) select %(c)s, id from users where lower(email) = %(e)s and status = 'active' on conflict do nothing returning user_id", c=cid, e=e)
            if uid:
                await notify(db, uid, "events", f"You are invited to {c['programme']}", f"Cohort: {c['name']}. You decide whether to join and share your progress.", "/impact")
    await ctx.audit("cohort.invited", org=c["organisation_id"], target=("cohort", cid), changes={"count": len(body.emails)})
    return {"message": "Everyone with an Afrivexis account was invited. Ask the others to sign up first."}


class JoinCohort(In):
    accept: bool
    share_progress: bool = False


@router.post("/cohort-members/{mid}/answer")
async def join_cohort(mid: UUID, body: JoinCohort, ctx: User):
    if body.accept and not body.share_progress:
        raise forbidden("Joining a cohort shares your name and programme progress with the organiser. Tick the box if you agree.")
    if not await ctx.db.run("update cohort_members set status = %(s)s, consented_at = case when %(a)s then now() end where id = %(m)s and user_id = %(u)s and status = 'invited'", s="active" if body.accept else "declined", a=body.accept, m=mid, u=ctx.uid):
        raise not_found("This invitation")
    return {"ok": True}


@router.post("/cohort-members/{mid}/leave")
async def leave_cohort(mid: UUID, ctx: User):
    await ctx.db.run("update cohort_members set status = 'withdrawn' where id = %(m)s and user_id = %(u)s and status = 'active'", m=mid, u=ctx.uid)
    return {"ok": True}


class ProgressIn(In):
    milestones_done: list[int] | None = None
    status: Literal["active", "completed", "withdrawn"] | None = None


@router.patch("/cohort-members/{mid}")
async def progress(mid: UUID, body: ProgressIn, ctx: User):
    row = await ctx.db.one("select m.id, m.user_id, app.cohort_manager(m.cohort_id) as manager from cohort_members m where m.id = %(m)s", m=mid)
    if not row or not row["manager"]:
        raise not_found("This participant")
    if not await ctx.db.update("cohort_members", {"id": mid}, body.model_dump(exclude_none=True), "id"):
        raise conflict("no_consent", "This person has not joined yet.")
    return {"ok": True}


# ---------- Impact figures ----------
PERIOD = "between %(a)s and %(b)s::date + 1"
AUTOMATIC: dict[str, str] = {
    "entrepreneurs_registered": "select count(*) from users u join user_profiles p on p.user_id = u.id where u.status = 'active' and p.labels && '{entrepreneur,youth_entrepreneur,informal_business,sme,farmer}' and u.created_at < %(b)s::date + 1 and %(a)s::date is not null",
    "learning_milestones": f"select count(distinct user_id) from (select user_id from learning_progress where completed_at {PERIOD} union select user_id from journey_progress where completed_at {PERIOD}) x",
    "businesses_onboarded": "select count(*) from organisations where status = 'active' and kind not in ('institution', 'individual') and created_at < %(b)s::date + 1 and %(a)s::date is not null",
    "businesses_verified": "select count(*) from organisations where status = 'active' and verification_level >= 2 and %(a)s::date is not null and %(b)s::date is not null",
    "women_owned": "select count(*) from public_companies where 'women_owned' = any(ownership_labels) and %(a)s::date is not null and %(b)s::date is not null",
    "township_rural": "select count(*) from public_companies where ownership_labels && '{township,rural}' and %(a)s::date is not null and %(b)s::date is not null",
    "opportunities_saved": f"select count(distinct (coalesce(organisation_id, user_id), opportunity_id)) from saved_opportunities where stage <> 'dismissed' and created_at {PERIOD}",
    "introductions_made": f"select count(*) from connections where kind = 'introduction' and status = 'accepted' and decided_at {PERIOD}",
    "quotations_submitted": f"select count(*) from quotations where status not in ('draft','withdrawn') and submitted_at {PERIOD}",
    "commercial_matches": f"select count(*) from procurement_outcomes where outcome = 'awarded' and created_at {PERIOD}",
    "training_completed": "select count(*) from cohort_members m join cohorts c on c.id = m.cohort_id where m.status = 'completed' and coalesce(c.ends_on, current_date) between %(a)s and %(b)s",
    "paid_work_listed": f"select count(*) from opportunities where category = 'work' and details->>'pay' = 'paid' and first_published_at {PERIOD}",
    "community_projects": "select count(*) from opportunities where category = 'community_project' and opp_public(status) and %(a)s::date is not null and %(b)s::date is not null",
}


async def figures(db: Any, a: date, b: date) -> list[dict[str, Any]]:
    out = []
    for m in await db.all("select * from metric_definitions order by sort"):
        if m["automatic"]:
            m["value"], m["entries"] = await db.val(AUTOMATIC[m["code"]], a=a, b=b), None
        else:
            r = await db.one("select sum(value) filter (where basis = 'independently_verified') as verified, sum(value) filter (where basis = 'self_reported') as reported, count(*) as entries from metric_observations where metric_code = %(c)s and period_start >= %(a)s and period_end <= %(b)s", c=m["code"], a=a, b=b)
            # Unverified claims are shown apart from verified ones and never added together.
            m["value"], m["self_reported_value"], m["entries"] = r["verified"], r["reported"], r["entries"]
        out.append(m)
    return out


@router.get("/metrics")
async def metrics(ctx: Public, period_start: date | None = None, period_end: date | None = None):
    a, b = period_start or date(date.today().year, 1, 1), period_end or date.today()
    async with ctx.db.system() as db:
        rows = await figures(db, a, b)
    # Small counts could point to a person or business, so the public page says "fewer than 5".
    for m in rows:
        for k in ("value", "self_reported_value"):
            if m.get(k) is not None and 0 < m[k] < 5:
                m[k], m["small"] = None, True
    return {"period_start": a, "period_end": b, "metrics": rows, "made_at": datetime.now(UTC)}


class ObservationIn(In):
    metric_code: Short
    period_start: date
    period_end: date
    value: float
    evidence: Reason
    organisation_id: UUID | None = None


@router.post("/observations", status_code=201)
async def observe(body: ObservationIn, ctx: User):
    if body.organisation_id:
        await ctx.require(body.organisation_id, "programme.manage")
    else:
        await ctx.require_staff("impact.record")
    if not await ctx.db.val("select 1 from metric_definitions where code = %(c)s and not automatic", c=body.metric_code):
        raise conflict("automatic", "The system counts this figure itself.")
    row = await ctx.db.insert("metric_observations", **body.model_dump(), basis="self_reported", recorded_by=ctx.uid)
    await ctx.audit("impact.recorded", org=body.organisation_id, target=("observation", row["id"]), changes={"metric": body.metric_code, "value": body.value})
    return row


@router.get("/observations")
async def observations(ctx: User):
    await ctx.require_staff("impact.record")
    return await ctx.db.all("select o.*, d.name as metric, o.recorded_by = %(u)s as mine from metric_observations o join metric_definitions d on d.code = o.metric_code order by o.created_at desc limit 200", u=ctx.uid)


class VerifyObs(In):
    note: Reason


@router.post("/observations/{oid}/verify")
async def verify(oid: UUID, body: VerifyObs, ctx: User):
    await ctx.require_staff("impact.record")
    row = await ctx.db.one("update metric_observations set basis = 'independently_verified', verified_by = %(u)s, verified_at = now(), evidence = evidence || E'\\nReview: ' || %(n)s where id = %(o)s and recorded_by <> %(u)s and basis = 'self_reported' returning id", u=ctx.uid, n=body.note, o=oid)
    if not row:
        raise conflict("cannot_verify", "Someone other than the person who recorded this figure must verify it.")
    await ctx.audit("impact.verified", target=("observation", oid), reason=body.note)
    return {"ok": True}
