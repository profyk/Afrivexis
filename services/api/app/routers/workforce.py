"""Afrivexis's own people: offices, staff roles by region, directory, tasks, announcements and partnerships."""
import secrets
from datetime import UTC, date, datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import EmailStr

from ..africa import AFRICA
from ..context import Ctx, User
from ..errors import conflict, forbidden, invalid, not_found
from ..notify import notify
from .common import In, Page, Short, Size, Text, Url

router = APIRouter(prefix="/admin", tags=["offices and workforce"])


# ---------- Offices ----------
class OfficeIn(In):
    name: Short
    slug: Short
    kind: Literal["head_office", "regional", "country"] = "regional"
    parent_id: UUID | None = None
    region: Short
    country_code: str | None = None
    city: Short | None = None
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
    goals: str | None = None


@router.get("/offices")
async def offices(ctx: User):
    await ctx.require_staff("workforce.read")
    return await ctx.db.all("""select o.*, p.display_name as lead, u.name as parent, (select count(*) from staff_profiles s where s.office_id = o.id and s.status <> 'left') as people,
        app.staff_office('workforce.manage', o.id) as can_manage, app.staff_office('office.dashboard', o.id) as can_see_numbers from offices o left join offices u on u.id = o.parent_id left join people p on p.id = o.lead_user
        order by array_position(array['head_office','regional','country'], o.kind), o.status = 'open' desc, o.region, o.name""")


async def _office_ok(ctx: Ctx, b: OfficeIn, oid: UUID | None = None) -> None:
    if b.is_public and b.status == "planned":
        raise invalid("is_public", "An office can only be shown publicly once it is open.")
    if b.status == "open" and not (b.country_code and b.city and b.covers):
        raise invalid("covers", "Before an office opens, add its country, its city and the countries it covers.")
    known = {r["code"] for r in await ctx.db.all("select code from country_config where continent = 'Africa'")}
    if unknown := set(b.covers) - known:
        raise invalid("covers", f"Add this country first: {', '.join(sorted(unknown))}.")
    if b.parent_id:
        up = await ctx.db.one("select id, name, kind, covers from offices where id = %(p)s", p=b.parent_id)
        if not up or b.kind == "head_office":
            raise invalid("parent_id", "Choose the office this one reports to. The head office reports to nobody.")
        if oid and await ctx.db.val("select app.office_within(%(p)s, %(o)s)", p=b.parent_id, o=oid):
            raise invalid("parent_id", "An office can’t report to itself or to an office below it.")
        if up["kind"] != "head_office" and (outside := set(b.covers) - set(up["covers"])):
            raise invalid("covers", f"{up['name']} doesn’t cover {', '.join(sorted(outside))}. An office stays inside the region it reports to.")
    if oid and b.kind != "head_office":
        for child in await ctx.db.all("select name, covers from offices where parent_id = %(o)s and status <> 'closed'", o=oid):
            if outside := set(child["covers"]) - set(b.covers):
                raise invalid("covers", f"{child['name']} covers {', '.join(sorted(outside))}. Change that office first.")


@router.post("/offices", status_code=201)
async def add_office(body: OfficeIn, ctx: User):
    await ctx.require_staff("offices.manage")
    await _office_ok(ctx, body)
    row = await ctx.db.insert("offices", **body.model_dump())
    await ctx.audit("office.created", target=("office", row["id"]), changes={"name": body.name, "covers": body.covers})
    return row


@router.put("/offices/{oid}")
async def edit_office(oid: UUID, body: OfficeIn, ctx: User):
    await ctx.require_staff("offices.manage")
    old = await ctx.db.one("select covers, status from offices where id = %(o)s", o=oid)
    if not old:
        raise not_found("This office")
    await _office_ok(ctx, body, oid)
    if (set(body.covers) - set(old["covers"]) or (body.status == "open" != old["status"])) and not await ctx.staff_can("staff.manage"):
        async with ctx.db.system() as db:  # more countries means more access, so it can't be used to widen one's own
            if await db.val("select 1 from staff_roles where office_id = %(o)s and user_id = %(u)s and ended_at is null", o=oid, u=ctx.uid):
                raise forbidden("Someone else must widen an office you hold a role in.")
    await ctx.db.update("offices", {"id": oid}, body.model_dump(), "id")
    await ctx.audit("office.edited", target=("office", oid), changes={"covers": body.covers, "status": body.status})
    return {"ok": True}


# ---------- Africa at a glance ----------
@router.get("/regions")
async def regions(ctx: User):
    """All 55 member states of the African Union, by region: what is open, who covers it and what happens there. Office staff see their own countries."""
    await ctx.require_staff("office.dashboard")
    mine = await ctx.staff_countries("office.dashboard")
    async with ctx.db.system() as db:
        config = {r["code"]: r for r in await db.all("select code, name, status from country_config where continent = 'Africa'")}
        numbers = {r["code"]: r for r in await db.all("""select c.code, (select count(*) from user_profiles p join users u on u.id = p.user_id and u.status = 'active' and u.account_kind = 'customer' where p.country_code = c.code) as people,
            (select count(*) from organisations where status = 'active' and country_code = c.code) as organisations,
            (select count(*) from opportunities where country_code = c.code and status in ('verified_active','unverified_lead','upcoming') and coalesce(closes_at, 'infinity') > now()) as opportunities,
            (select count(*) from support_tickets where country_code = c.code and status in ('open','waiting')) as questions from country_config c where continent = 'Africa'""")}
        offs = await db.all("select id, name, kind, status, region, covers from offices where status <> 'closed' order by kind desc, name")
    out = []
    for region, countries in AFRICA.items():
        rows = [{"code": c, "name": config.get(c, {}).get("name", n[0]), "status": config.get(c, {}).get("status", "not_added"), "offices": [o["name"] for o in offs if c in o["covers"] and o["kind"] != "head_office"], "covered": any(c in o["covers"] and o["status"] == "open" for o in offs),
                 **{k: numbers.get(c, {}).get(k, 0) for k in ("people", "organisations", "opportunities", "questions")}} for c, n in countries.items() if mine is None or c in mine]
        if rows:
            out.append({"region": region, "countries": rows, "office": next(({"id": o["id"], "name": o["name"], "status": o["status"]} for o in offs if o["kind"] == "regional" and o["region"] == region), None)})
    return {"regions": out, "can_set_up": await ctx.staff_can("offices.manage") and await ctx.staff_can("country.manage")}


class SetUpIn(In):
    region: Literal["Southern Africa", "East Africa", "West Africa", "Central Africa", "North Africa"]


@router.post("/regions", status_code=201)
async def set_up_region(body: SetUpIn, ctx: User):
    """Adds a region's countries as planned, and one planned regional office for them. Nothing opens to the public."""
    await ctx.require_staff("offices.manage")
    await ctx.require_staff("country.manage")
    countries = AFRICA[body.region]
    if await ctx.db.val("select 1 from offices where kind = 'regional' and region = %(r)s and status <> 'closed'", r=body.region):
        raise conflict("exists", "This region has its office already.")
    async with ctx.db.system() as db:
        for code, (name, currency, timezone) in countries.items():
            await db.run("insert into country_config (code, name, currency, timezone) values (%(c)s, %(n)s, %(m)s, %(t)s) on conflict (code) do nothing", c=code, n=name, m=currency, t=timezone)
        head = await db.val("select id from offices where kind = 'head_office' and status <> 'closed' limit 1")
        row = await db.insert("offices", name=f"{body.region} office", slug=f"{body.region.lower().replace(' ', '-')}-{secrets.token_hex(2)}", region=body.region, kind="regional", parent_id=head, covers=sorted(countries))
    await ctx.audit("office.region_set_up", target=("office", row["id"]), changes={"region": body.region})
    return row


@router.get("/offices/{oid}")
async def office(oid: UUID, ctx: User):
    """The office's own dashboard. Every number is counted from records in the countries it covers."""
    o = await ctx.db.one("select * from offices where id = %(o)s", o=oid)
    if not o:
        raise not_found("This office")
    if not await ctx.db.val("select app.staff_office('office.dashboard', %(o)s)", o=oid):
        raise forbidden("You can see numbers for your own office only.")
    ctx.role_checked = True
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
            (select count(*) from staff_tasks where office_id = %(o)s and status in ('open','in_progress') and due_on < current_date) as late_tasks,
            (select count(*) from support_tickets where (country_code = any(%(c)s) or office_id = %(o)s) and status in ('open','waiting')) as questions""", c=o["covers"], o=oid)
    o["people"] = await ctx.db.all("select s.user_id, p.display_name, s.job_title, s.status, s.away_until from staff_profiles s join people p on p.id = s.user_id where s.office_id = %(o)s and s.status <> 'left' order by p.display_name", o=oid)
    return o


# ---------- Directory ----------
@router.get("/staff")
async def directory(ctx: User, q: str | None = None, office: UUID | None = None, role: str | None = None, page: Page = 1, size: Size = 50):
    """Colleagues. Office staff see their own office and the offices below it. Email addresses and roles are for the people who manage the team."""
    await ctx.require_staff("workforce.read")
    owner = await ctx.staff_can("staff.manage")
    see = owner or await ctx.staff_can("workforce.manage")
    async with ctx.db.system() as db:
        data = await db.page("""select u.id, u.display_name, u.email, u.last_seen_at, s.job_title, s.office_id, o.name as office, s.manager_id, m.display_name as manager, s.employment, coalesce(s.status, 'active') as status, s.work_languages, s.started_on, s.away_until, s.locked_at is not null as locked,
              exists (select 1 from staff_roles r where r.user_id = u.id and r.role_code = 'super_admin' and r.ended_at is null) as owner, app.staff_office('workforce.manage', s.office_id) as can_manage,
              (select count(*) from staff_tasks t where t.assigned_to = u.id and t.status in ('open','in_progress')) as open_tasks,
              (select coalesce(json_agg(json_build_object('id', r.id, 'role', r.role_code, 'name', x.name, 'office_id', r.office_id, 'office', f.name)), '[]') from staff_roles r join roles x on x.code = r.role_code left join offices f on f.id = r.office_id where r.user_id = u.id and r.ended_at is null) as roles,
              count(*) over() as total_
            from users u left join staff_profiles s on s.user_id = u.id left join offices o on o.id = s.office_id left join users m on m.id = s.manager_id
            where u.account_kind = 'staff' and u.status <> 'deleted' and (u.id = %(me)s or app.staff_office('workforce.read', s.office_id)) and (%(q)s::text is null or u.display_name ilike '%%' || %(q)s || '%%' or s.job_title ilike '%%' || %(q)s || '%%')
              and (%(o)s::uuid is null or app.office_within(s.office_id, %(o)s)) and (%(r)s::text is null or exists (select 1 from staff_roles r where r.user_id = u.id and r.role_code = %(r)s and r.ended_at is null)) order by u.display_name""", page, size, me=ctx.uid, q=q or None, o=office, r=role or None)
    for r in data["items"]:
        if not (see and r["can_manage"]) and r["id"] != ctx.uid:
            for k in ("last_seen_at", "email", "roles", "locked", "employment"):
                r.pop(k)
    return data | {"can_give_roles": owner, "can_invite": owner or await ctx.staff_can("staff.invite")}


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
        u = await db.one("select coalesce(s.status, 'active') as status, exists (select 1 from staff_roles where user_id = u.id and role_code = 'super_admin' and ended_at is null) as owner from users u left join staff_profiles s on s.user_id = u.id where u.id = %(u)s and u.account_kind = 'staff'", u=uid)
        if not u:
            raise not_found("This staff member")
        if u["owner"] and uid != ctx.uid:
            raise forbidden("Only the owner can change their own details.")
        if (body.status == "left" and (u["owner"] or uid == ctx.uid)) or (u["status"] == "left" and body.status != "left" and not await ctx.staff_can("staff.manage")):
            raise forbidden("The owner decides when someone who left may work again, and nobody can mark themselves as gone.")
        cols = body.model_dump()
        await db.run("""insert into staff_profiles (user_id, job_title, office_id, manager_id, employment, status, work_languages, started_on, away_until) values (%(u)s, %(job_title)s, %(office_id)s, %(manager_id)s, %(employment)s, %(status)s, %(work_languages)s, %(started_on)s, %(away_until)s)
            on conflict (user_id) do update set job_title = excluded.job_title, office_id = excluded.office_id, manager_id = excluded.manager_id, employment = excluded.employment, status = excluded.status, work_languages = excluded.work_languages, started_on = excluded.started_on, away_until = excluded.away_until""", u=uid, **cols)
        if body.status == "left" != u["status"]:
            await db.run("delete from auth.sessions where user_id = %(u)s", u=uid)
    await ctx.audit("staff.profile_edited", target=("user", uid), changes=cols)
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
