"""Afrivexis's own people: offices, staff roles by region, directory, tasks, announcements and partnerships."""
from datetime import UTC, date, datetime
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import EmailStr

from ..context import Ctx, User
from ..errors import conflict, forbidden, invalid, not_found
from ..notify import notify
from .common import In, Page, Reason, Short, Size, Text, Url

router = APIRouter(prefix="/admin", tags=["offices and workforce"])


# ---------- Offices ----------
class OfficeIn(In):
    name: Short
    slug: Short
    region: Short
    country_code: str
    city: Short
    address: str | None = None
    email: EmailStr | None = None
    phone: str | None = None
    hours: str | None = None
    timezone: str = "Africa/Johannesburg"
    covers: list[str] = []
    lead_user: UUID | None = None
    status: Literal["planned", "open", "closed"] = "planned"
    is_public: bool = False
    opened_on: date | None = None


@router.get("/offices")
async def offices(ctx: User):
    await ctx.require_staff("workforce.read")
    return await ctx.db.all("""select o.*, p.display_name as lead, (select count(*) from staff_profiles s where s.office_id = o.id and s.status <> 'left') as people,
        app.staff_office('workforce.manage', o.id) as can_manage, app.staff_office('office.dashboard', o.id) as can_see_numbers from offices o left join people p on p.id = o.lead_user order by o.status = 'open' desc, o.region, o.name""")


def _office_ok(b: OfficeIn) -> None:
    if b.is_public and b.status == "planned":
        raise invalid("is_public", "An office can only be shown publicly once it is open.")


@router.post("/offices", status_code=201)
async def add_office(body: OfficeIn, ctx: User):
    await ctx.require_staff("offices.manage")
    _office_ok(body)
    row = await ctx.db.insert("offices", **body.model_dump())
    await ctx.audit("office.created", target=("office", row["id"]), changes={"name": body.name, "covers": body.covers})
    return row


@router.put("/offices/{oid}")
async def edit_office(oid: UUID, body: OfficeIn, ctx: User):
    await ctx.require_staff("offices.manage")
    _office_ok(body)
    if not await ctx.db.update("offices", {"id": oid}, body.model_dump(), "id"):
        raise not_found("This office")
    await ctx.audit("office.edited", target=("office", oid), changes={"covers": body.covers, "status": body.status})
    return {"ok": True}


@router.get("/offices/{oid}")
async def office(oid: UUID, ctx: User):
    """The office's own dashboard. Every number is counted from records in the countries it covers."""
    o = await ctx.db.one("select * from offices where id = %(o)s", o=oid)
    if not o:
        raise not_found("This office")
    if not await ctx.db.val("select app.staff_office('office.dashboard', %(o)s)", o=oid):
        raise forbidden("You can see numbers for your own office only.")
    async with ctx.db.system() as db:
        o["numbers"] = await db.one("""select
            (select count(*) from users u join user_profiles p on p.user_id = u.id where u.status = 'active' and p.country_code = any(%(c)s)) as people,
            (select count(*) from organisations where status = 'active' and country_code = any(%(c)s)) as organisations,
            (select count(*) from organisations where status = 'active' and verification_level >= 2 and country_code = any(%(c)s)) as verified,
            (select count(*) from opportunities where country_code = any(%(c)s) and status in ('verified_active','unverified_lead','upcoming') and (closes_at is null or closes_at > now())) as open_opportunities,
            (select count(*) from opportunities where country_code = any(%(c)s) and status = 'under_review') as opportunities_to_review,
            (select count(*) from verification_cases v join organisations g on g.id = v.organisation_id where v.status in ('submitted','in_review') and g.country_code = any(%(c)s)) as verifications_waiting,
            (select count(*) from partners where office_id = %(o)s and stage = 'signed') as signed_partners,
            (select count(*) from staff_tasks where office_id = %(o)s and status in ('open','in_progress')) as open_tasks,
            (select count(*) from staff_tasks where office_id = %(o)s and status in ('open','in_progress') and due_on < current_date) as late_tasks""", c=o["covers"], o=oid)
    o["people"] = await ctx.db.all("select s.user_id, p.display_name, s.job_title, s.status, s.away_until from staff_profiles s join people p on p.id = s.user_id where s.office_id = %(o)s and s.status <> 'left' order by p.display_name", o=oid)
    return o


# ---------- Directory ----------
@router.get("/staff")
async def directory(ctx: User):
    await ctx.require_staff("workforce.read")
    see_roles = await ctx.staff_can("staff.manage") or await ctx.staff_can("workforce.manage")
    async with ctx.db.system() as db:
        rows = await db.all("""select u.id, u.display_name, u.email, u.last_seen_at, u.status as account_status, s.job_title, s.office_id, o.name as office, s.manager_id, m.display_name as manager, s.employment, coalesce(s.status, 'active') as status, s.work_languages, s.started_on, s.away_until,
              (select count(*) from staff_tasks t where t.assigned_to = u.id and t.status in ('open','in_progress')) as open_tasks,
              (select coalesce(json_agg(json_build_object('id', r.id, 'role', r.role_code, 'name', x.name, 'office_id', r.office_id, 'office', f.name)), '[]') from staff_roles r join roles x on x.code = r.role_code left join offices f on f.id = r.office_id where r.user_id = u.id and r.ended_at is null) as roles
            from users u left join staff_profiles s on s.user_id = u.id left join offices o on o.id = s.office_id left join users m on m.id = s.manager_id
            where u.account_kind = 'staff' and u.status <> 'deleted' order by u.display_name""")
        rows_roles = await db.all("select r.code, r.name, r.description, array_agg(p.description order by p.description) as permissions from roles r join role_permissions rp on rp.role_code = r.code join permissions p on p.code = rp.permission_code where r.scope = 'staff' group by r.code order by r.sort")
        waiting = await db.all("select q.id, q.role_code, u.display_name, b.display_name as requested_by, q.requested_by = %(me)s as mine, q.created_at from staff_role_requests q join users u on u.id = q.user_id join users b on b.id = q.requested_by where q.status = 'pending'", me=ctx.uid)
    if not see_roles:
        for r in rows:
            r.pop("last_seen_at")
    return {"people": rows, "roles": rows_roles, "role_requests": waiting if await ctx.staff_can("staff.manage") else []}


class StaffProfileIn(In):
    job_title: Short
    office_id: UUID | None = None
    manager_id: UUID | None = None
    employment: Literal["employee", "contractor", "volunteer", "intern"] = "employee"
    status: Literal["active", "on_leave", "left"] = "active"
    work_languages: list[Short] = ["en"]
    started_on: date | None = None
    away_until: date | None = None


@router.put("/staff/{uid}")
async def edit_staff(uid: UUID, body: StaffProfileIn, ctx: User):
    await ctx.require_staff("workforce.manage")
    for office_id in {body.office_id, await ctx.db.val("select office_id from staff_profiles where user_id = %(u)s", u=uid)}:
        if not await ctx.db.val("select app.staff_office('workforce.manage', %(o)s)", o=office_id):
            raise forbidden("You can manage people in your own office only.")
    async with ctx.db.system() as db:
        if not await db.val("select 1 from users where id = %(u)s and account_kind = 'staff'", u=uid):
            raise not_found("This staff member")
        cols = body.model_dump()
        await db.run("""insert into staff_profiles (user_id, job_title, office_id, manager_id, employment, status, work_languages, started_on, away_until) values (%(u)s, %(job_title)s, %(office_id)s, %(manager_id)s, %(employment)s, %(status)s, %(work_languages)s, %(started_on)s, %(away_until)s)
            on conflict (user_id) do update set job_title = excluded.job_title, office_id = excluded.office_id, manager_id = excluded.manager_id, employment = excluded.employment, status = excluded.status, work_languages = excluded.work_languages, started_on = excluded.started_on, away_until = excluded.away_until""", u=uid, **cols)
    await ctx.audit("staff.profile_edited", target=("user", uid), changes=cols)
    return {"ok": True}


# ---------- Staff roles ----------
class GrantIn(In):
    email: EmailStr
    role: Short
    office_id: UUID | None = None
    reason: Reason


@router.post("/staff-roles", status_code=201)
async def grant(body: GrantIn, ctx: User):
    await ctx.require_staff("staff.manage")
    ctx.require_recent_sign_in()
    async with ctx.db.system() as db:
        u = await db.one("select id, display_name, account_kind, status from users where lower(email) = lower(%(e)s)", e=body.email)
        if not u or u["status"] != "active":
            raise not_found("An active account with this email")
        if u["id"] == ctx.uid:
            raise forbidden("Nobody can change their own staff roles.")
        if not await db.val("select 1 from roles where code = %(r)s and scope = 'staff'", r=body.role):
            raise invalid("role", "Choose a staff role.")
        if u["account_kind"] != "staff" and await db.val("select 1 from organisation_members where user_id = %(u)s and status = 'active'", u=u["id"]):
            raise conflict("belongs_to_organisation", "This person belongs to a customer organisation. Staff work from a separate account, so nobody is on both sides.")
        if body.role == "super_admin":
            if body.office_id:
                raise invalid("office_id", "A Super Admin works across every office.")
            if await db.val("select 1 from staff_role_requests where user_id = %(u)s and role_code = 'super_admin' and status = 'pending'", u=u["id"]):
                raise conflict("already_waiting", "This is already waiting for a second Super Admin.")
            row = await db.insert("staff_role_requests", user_id=u["id"], role_code=body.role, requested_by=ctx.uid)
            result = {"status": "waiting_for_second_person", "id": row["id"]}
        else:
            if await db.val("select 1 from staff_roles where user_id = %(u)s and role_code = %(r)s and office_id is not distinct from %(o)s and ended_at is null", u=u["id"], r=body.role, o=body.office_id):
                raise conflict("already_has_role", "This person already has this role.")
            await _give(db, u["id"], body.role, body.office_id, ctx.uid)
            result = {"status": "granted"}
    await ctx.audit("staff.role_requested" if body.role == "super_admin" else "staff.role_granted", target=("user", u["id"]), changes={"role": body.role, "office": body.office_id}, reason=body.reason)
    if result["status"] == "granted":
        await notify(ctx.db, u["id"], "account", "You have been given an Afrivexis staff role", "Turn on two-step sign-in to start using the staff area.", "/account/security")
    return result


async def _give(db: Any, uid: UUID, role: str, office: UUID | None, by: UUID) -> None:
    await db.run("update users set account_kind = 'staff' where id = %(u)s", u=uid)
    await db.insert("staff_roles", user_id=uid, role_code=role, office_id=office, granted_by=by)
    await db.run("insert into staff_profiles (user_id, job_title, office_id) select %(u)s, name, %(o)s from roles where code = %(r)s on conflict do nothing", u=uid, o=office, r=role)


class DecideIn(In):
    approve: bool


@router.post("/staff-role-requests/{rid}")
async def second_person(rid: UUID, body: DecideIn, ctx: User):
    await ctx.require_staff("staff.manage")
    ctx.require_recent_sign_in()
    async with ctx.db.system() as db:
        r = await db.one("select * from staff_role_requests where id = %(r)s and status = 'pending' for update", r=rid)
        if not r:
            raise not_found("This request")
        if ctx.uid in (r["requested_by"], r["user_id"]):
            raise forbidden("A different Super Admin must decide this.")
        await db.run("update staff_role_requests set status = %(s)s, approved_by = %(u)s where id = %(r)s", s="approved" if body.approve else "refused", u=ctx.uid, r=rid)
        if body.approve:
            await _give(db, r["user_id"], r["role_code"], r["office_id"], ctx.uid)
    await ctx.audit("staff.role_granted" if body.approve else "staff.role_refused", target=("user", r["user_id"]), changes={"role": r["role_code"], "requested_by": r["requested_by"]})
    return {"ok": True}


class EndIn(In):
    reason: Reason


@router.post("/staff-roles/{rid}/end")
async def end_role(rid: UUID, body: EndIn, ctx: User):
    await ctx.require_staff("staff.manage")
    ctx.require_recent_sign_in()
    async with ctx.db.system() as db:
        r = await db.one("select * from staff_roles where id = %(r)s and ended_at is null for update", r=rid)
        if not r:
            raise not_found("This role")
        if r["user_id"] == ctx.uid:
            raise forbidden("Nobody can change their own staff roles.")
        await db.val("select pg_advisory_xact_lock(hashtext('super_admins'))")
        if r["role_code"] == "super_admin" and await db.val("select count(distinct s.user_id) from staff_roles s join users u on u.id = s.user_id and u.status = 'active' where s.role_code = 'super_admin' and s.ended_at is null") <= 2:
            raise conflict("two_super_admins", "There must always be at least two Super Admins. Appoint another first.")
        await db.run("update staff_roles set ended_at = now() where id = %(r)s", r=rid)
        if not await db.val("select 1 from staff_roles where user_id = %(u)s and ended_at is null", u=r["user_id"]):
            await db.run("update users set account_kind = 'customer' where id = %(u)s", u=r["user_id"])
            await db.run("update staff_profiles set status = 'left' where user_id = %(u)s", u=r["user_id"])
            await db.run("update staff_tasks set assigned_to = null where assigned_to = %(u)s and status in ('open','in_progress')", u=r["user_id"])
            await db.run("delete from auth.sessions where user_id = %(u)s", u=r["user_id"])
    await ctx.audit("staff.role_ended", target=("user", r["user_id"]), changes={"role": r["role_code"]}, reason=body.reason)
    return {"ok": True}


# ---------- Tasks and announcements ----------
class TaskIn(In):
    title: Short
    details: str | None = None
    office_id: UUID | None = None
    assigned_to: UUID | None = None
    priority: Literal["low", "normal", "high"] = "normal"
    due_on: date | None = None
    link: str | None = None


@router.get("/tasks")
async def tasks(ctx: User, mine: bool = True, status: Literal["open", "done"] = "open", page: Page = 1, size: Size = 50):
    await ctx.require_staff("workforce.read")
    return await ctx.db.page("""select t.*, p.display_name as assignee, c.display_name as creator, o.name as office, count(*) over() as total_ from staff_tasks t left join people p on p.id = t.assigned_to left join people c on c.id = t.created_by left join offices o on o.id = t.office_id
        where (not %(m)s or t.assigned_to = %(u)s) and case when %(s)s = 'open' then t.status in ('open','in_progress') else t.status in ('done','cancelled') end order by t.due_on nulls last, t.priority = 'high' desc, t.created_at""", page, size, m=mine, u=ctx.uid, s=status)


@router.post("/tasks", status_code=201)
async def add_task(body: TaskIn, ctx: User):
    await ctx.require_staff("workforce.manage")
    if not await ctx.db.val("select app.staff_office('workforce.manage', %(o)s)", o=body.office_id):
        raise forbidden("You can assign work in your own office only.")
    if body.assigned_to and not await ctx.db.val("select 1 from staff_profiles where user_id = %(u)s and status <> 'left' and (%(o)s::uuid is null or office_id = %(o)s)", u=body.assigned_to, o=body.office_id):
        raise not_found("This staff member in the office")
    row = await ctx.db.insert("staff_tasks", created_by=ctx.uid, **body.model_dump())
    if body.assigned_to and body.assigned_to != ctx.uid:
        await notify(ctx.db, body.assigned_to, "team", f"New task: {body.title}", body.details or "", "/admin/workforce")
    await ctx.audit("staff.task_created", target=("staff_task", row["id"]))
    return row


class TaskStatus(In):
    status: Literal["open", "in_progress", "done", "cancelled"]


@router.post("/tasks/{tid}/status")
async def task_status(tid: UUID, body: TaskStatus, ctx: User):
    await ctx.require_staff("workforce.read")
    if not await ctx.db.update("staff_tasks", {"id": tid}, {"status": body.status, "done_at": datetime.now(UTC) if body.status == "done" else None}, "id"):
        raise not_found("This task")
    await ctx.audit("staff.task_updated", target=("staff_task", tid), changes={"status": body.status})
    return {"ok": True}


class AnnounceIn(In):
    title: Short
    body: Text
    office_id: UUID | None = None
    expires_on: date | None = None


@router.get("/announcements")
async def announcements(ctx: User):
    await ctx.require_staff("workforce.read")
    return await ctx.db.all("select a.*, p.display_name as author, o.name as office from staff_announcements a left join people p on p.id = a.created_by left join offices o on o.id = a.office_id where a.expires_on is null or a.expires_on >= current_date order by a.created_at desc limit 30")


@router.post("/announcements", status_code=201)
async def announce(body: AnnounceIn, ctx: User):
    await ctx.require_staff("workforce.manage")
    if not await ctx.db.val("select app.staff_office('workforce.manage', %(o)s)", o=body.office_id):
        raise forbidden("You can write to your own office only.")
    row = await ctx.db.insert("staff_announcements", created_by=ctx.uid, **body.model_dump())
    await ctx.audit("staff.announced", target=("announcement", row["id"]))
    return row


# ---------- Partnerships ----------
class PartnerIn(In):
    name: Short
    kind: Literal["data", "government", "chamber", "funder", "training", "technology", "corporate", "community"]
    country_code: str | None = None
    website: Url | None = None
    summary: str | None = None
    contact_name: str | None = None
    contact_email: EmailStr | None = None
    office_id: UUID | None = None
    stage: Literal["prospect", "in_discussion", "agreement_sent", "signed", "ended"] = "prospect"
    agreement_reference: str | None = None
    signed_on: date | None = None
    ends_on: date | None = None
    next_step: str | None = None
    next_step_on: date | None = None
    notes: str | None = None
    is_public: bool = False


async def _partner_ok(ctx: Ctx, b: PartnerIn) -> None:
    if not await ctx.db.val("select app.staff_office('partners.manage', %(o)s)", o=b.office_id):
        raise forbidden("You can manage partners for your own office only.")
    if b.stage == "signed" and not (b.signed_on and b.agreement_reference):
        raise invalid("signed_on", "A signed partnership needs its date and agreement reference.")
    if b.is_public and b.stage != "signed":
        raise invalid("is_public", "A partner is shown publicly only after the agreement is signed.")


@router.get("/partners")
async def partners(ctx: User):
    await ctx.require_staff("partners.manage")
    return await ctx.db.all("select r.*, o.name as office, p.display_name as owner from partners r left join offices o on o.id = r.office_id left join people p on p.id = r.owner_user order by r.next_step_on nulls last, r.name")


@router.post("/partners", status_code=201)
async def add_partner(body: PartnerIn, ctx: User):
    await ctx.require_staff("partners.manage")
    await _partner_ok(ctx, body)
    row = await ctx.db.insert("partners", owner_user=ctx.uid, **body.model_dump())
    await ctx.audit("partner.created", target=("partner", row["id"]), changes={"name": body.name, "stage": body.stage})
    return row


@router.put("/partners/{pid}")
async def edit_partner(pid: UUID, body: PartnerIn, ctx: User):
    await ctx.require_staff("partners.manage")
    await _partner_ok(ctx, body)
    if not await ctx.db.update("partners", {"id": pid}, body.model_dump(), "id"):
        raise not_found("This partner")
    await ctx.audit("partner.edited", target=("partner", pid), changes={"stage": body.stage, "is_public": body.is_public})
    return {"ok": True}
