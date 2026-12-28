"""Global admin panel. Staff see less here than people expect: contact details stay hidden until
someone gives a reason, and private organisation records need the Owner's approval."""
import re
from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Any, Literal
from uuid import UUID

import httpx
from fastapi import APIRouter
from pydantic import Field

from ..config import settings
from ..context import Ctx, User
from ..errors import conflict, forbidden, invalid, not_found
from ..invoices import missing
from ..invoices import rules as invoice_rules
from ..notify import notify, notify_org
from ..payments import can_sell
from .common import In, Page, Reason, Short, Size
from .integrations import CONNECTIONS
from .payments import LOOK
from .stories import WAITING

router = APIRouter(prefix="/admin", tags=["admin"])
REASONS = Literal["fraud", "false_information", "abuse", "spam", "illegal", "security", "other"]


OPEN = "status in ('verified_active','unverified_lead','upcoming') and coalesce(closes_at, 'infinity'::timestamptz) > now()"
# What the dashboard shows: name -> (permission that opens it, SQL). {c} limits it to the countries of the person asking.
NUMBERS = {
    "people": ("users.find", "select count(*) from users u where status = 'active' and account_kind = 'customer' and {c:app.user_country(u.id)}"),
    "new_people": ("users.find", "select count(*) from users u where created_at > now() - interval '7 days' and account_kind = 'customer' and {c:app.user_country(u.id)}"),
    "organisations": ("orgs.find", "select count(*) from organisations where status = 'active' and {c:country_code}"),
    "new_organisations": ("orgs.find", "select count(*) from organisations where created_at > now() - interval '7 days' and {c:country_code}"),
    "open_opportunities": ("dashboard.read", f"select count(*) from opportunities where {OPEN} and {{c:country_code}}"),  # noqa: S608
    "verified_opportunities": ("dashboard.read", f"select count(*) from opportunities where {OPEN} and status = 'verified_active' and {{c:country_code}}"),  # noqa: S608
    "stale_opportunities": ("opps.edit", "select count(*) from opportunities where status in ('verified_active','unverified_lead') and coalesce(last_checked_at, captured_at) < now() - interval '14 days' and (closes_at is null or closes_at > now()) and {c:country_code}"),
}
QUEUES = {
    "payments": ("invoices.manage", f"select count(*) from payments p where {LOOK}"),  # noqa: S608
    "invoices": ("invoices.manage", "select count(*) from invoices where status = 'draft' and hold is not null"),
    "opportunities": ("opps.publish", "select count(*) from opportunities where status = 'under_review' and {c:country_code}"),
    "verification": ("verify.decide", "select count(*) from verification_cases where status in ('submitted','in_review') and {c:app.org_country(organisation_id)}"),
    "reports": ("reports.handle|corrections.handle", "select count(*) from user_reports where status in ('open','investigating')"),
    "cases": ("cases.read", "select count(*) from admin_cases where status = 'open' and kind <> 'suspension' and {c:coalesce(app.org_country(organisation_id), app.user_country(user_id))}"),
    "pages": ("content.publish", "select count(*) from articles where status = 'in_review'"),
    "wording": ("site.publish", "select count(*) from site_changes where status = 'in_review'"),
    "events": ("content.publish", "select count(*) from events where status = 'in_review'"),
    "stories": ("content.publish", f"select (select count(*) from stories where status = 'in_review') + (select count(*) from media m left join stories s on s.id = m.story_id left join showcases w on w.id = m.showcase_id where {WAITING})"),  # noqa: S608
    "showcases": ("content.publish", "select count(*) from showcases where status = 'in_review'"),
    "projects": ("projects.check", "select count(*) from project_cases k left join projects j on j.id = k.project_id where k.status in ('open','second','appealed') and {c:coalesce(j.country_code, app.org_country(k.organisation_id))}"),
    "products": ("content.publish", "select count(*) from company_offerings f join organisations o on o.id = f.organisation_id and o.status = 'active' where f.review_status = 'waiting' and f.is_public"),
    "transport": ("verify.decide", "select count(*) from transport_papers p join organisations o on o.id = p.organisation_id and o.status = 'active' where p.status = 'waiting' and {c:o.country_code}"),
    "extractives": ("verify.decide", "select (select count(*) from extractives_papers p join organisations o on o.id = p.organisation_id and o.status = 'active' where p.status = 'waiting' and {c:o.country_code} ) + (select count(*) from extractives_adverts a join organisations o on o.id = a.organisation_id and o.status = 'active' where a.review_status = 'waiting' and a.is_public and {c:o.country_code} )"),
    "farming": ("verify.decide", "select count(*) from farm_papers p join organisations o on o.id = p.organisation_id and o.status = 'active' where p.status = 'waiting' and {c:o.country_code}"),
    "credit": ("credit.handle", "select count(*) from credit_reports r left join credit_honours h on h.report_id = r.id where (r.status in ('sent','reading') or h.status = 'waiting') and {c:r.country_code}"),
    "sources": ("sources.confirm", "select count(*) from data_sources where not inside and (state = 'waiting' or (state = 'confirmed' and confirm_again_on <= current_date))"),
    "mentors": ("content.publish", "select count(*) from mentor_profiles where status = 'pending'"),
    "tickets": ("tickets.handle|tickets.billing|compliance.manage", "select count(*) from support_tickets where status = 'open' and app.staff_ticket(category, country_code, office_id)"),
    "tickets_late": ("tickets.handle|tickets.billing|compliance.manage", "select count(*) from support_tickets where status = 'open' and first_replied_at is null and first_reply_due < now() and app.staff_ticket(category, country_code, office_id)"),
    "inbox": ("inbox.handle", "select count(*) from contact_messages where status = 'open'"),
    "inbox_late": ("inbox.handle", "select count(*) from contact_messages where status in ('open','in_progress') and due_on < current_date"),
    "diligence": ("diligence.do", "select count(*) from diligence_cases where status in ('waiting','in_progress','second_review')"),
}
HEALTH = {
    "failed_emails": ("integrations.read", "select count(*) from email_outbox where status = 'failed'"), "late_emails": ("integrations.read", "select count(*) from email_outbox where status = 'queued' and next_attempt_at < now() - interval '15 minutes'"),
    "failing_imports": ("integrations.read", "select count(*) from data_sources where import_enabled and last_failure_at > coalesce(last_success_at, 'epoch')"), "failed_webhooks": ("integrations.read", "select count(*) from webhook_deliveries where status = 'failed'"),
}


@router.get("/dashboard")
async def dashboard(ctx: User):
    """Only the numbers and queues the person's own role opens, for their own countries. The rest is left out, not hidden on screen."""
    await ctx.require_staff("dashboard.read")
    where: dict[str, list[str] | None] = {}
    for perm in {p for group in (NUMBERS, QUEUES, HEALTH) for p, _ in group.values()}:
        for one in perm.split("|"):
            if perm not in where and await ctx.staff_can(one):
                where[perm] = await ctx.staff_countries(one)

    async def count(group: dict[str, tuple[str, str]]) -> dict[str, int]:
        async with ctx.db.system() as db:
            return {k: await db.val(re.sub(r"\{c:(.+?)\}(?= |$)", r"(%(c)s::text[] is null or \1 = any(%(c)s))", sql), c=where[perm]) for k, (perm, sql) in group.items() if perm in where}

    trend = []
    if "users.find" in where and "orgs.find" in where:
        async with ctx.db.system() as db:
            trend = await db.all("""select d::date as day, (select count(*) from users u where created_at::date = d::date and account_kind = 'customer' and (%(u)s::text[] is null or app.user_country(u.id) = any(%(u)s))) as people,
                (select count(*) from organisations where created_at::date = d::date and (%(o)s::text[] is null or country_code = any(%(o)s))) as organisations from generate_series(current_date - 29, current_date, '1 day') d""", u=where["users.find"], o=where["orgs.find"])
    health = await count(HEALTH)
    if health:
        health["no_email_service"] = int(not settings().resend_api_key)
    return {"numbers": await count(NUMBERS), "queues": await count(QUEUES), "trend": trend, "health": health, "countries": where["dashboard.read"]}


# ---------- People ----------
def mask(email: str | None) -> str | None:
    if not email or "@" not in email:
        return None
    a, b = email.split("@", 1)
    return f"{a[0]}•••@{b}"


@router.get("/users")
async def users(ctx: User, q: str | None = None, status: str | None = None, page: Page = 1, size: Size = 30):
    await ctx.require_staff("users.find")
    data = await ctx.db.page("""select u.id, u.display_name, u.email, u.account_kind, u.status, u.created_at, u.last_seen_at, app.user_country(u.id) as country_code, count(*) over() as total_ from users u
        where app.staff_in('users.find', app.user_country(u.id)) and u.status <> 'deleted' and (%(s)s::text is null or u.status = %(s)s) and (%(q)s::text is null or u.display_name ilike '%%' || %(q)s || '%%' or lower(u.email) = lower(%(q)s) or u.id::text = %(q)s) order by u.created_at desc""", page, size, q=q, s=status)
    for u in data["items"]:
        u["email"] = mask(u["email"])
    return data


@router.get("/users/{uid}")
async def user(uid: UUID, ctx: User):
    await ctx.require_staff("users.find")
    u = await ctx.db.one("select id, display_name, email, account_kind, status, created_at, last_seen_at, onboarded_at, app.user_country(id) as country_code from users where id = %(u)s and app.staff_in('users.find', app.user_country(id))", u=uid)
    if not u:
        raise not_found("This person")
    u["email"] = mask(u["email"])
    async with ctx.db.system() as db:
        u["organisations"] = await db.all("select o.id, o.name, o.status, array_agg(r.role_code) as roles from organisation_members m join organisations o on o.id = m.organisation_id join member_roles r on r.membership_id = m.id where m.user_id = %(u)s and m.status = 'active' group by o.id", u=uid)
        u["two_step"] = bool(await db.val("select 1 from auth.mfa_factors where user_id = %(u)s and status = 'verified'", u=uid))
        u["reports_about"] = await db.val("select count(*) from user_reports where target_type = 'user' and target_id = %(u)s", u=uid)
        u["cases"] = await db.all("select id, kind, status, reason_code, created_at from admin_cases where user_id = %(u)s order by created_at desc", u=uid)
    return u


class RevealIn(In):
    reason: Reason


@router.post("/users/{uid}/contact")
async def reveal(uid: UUID, body: RevealIn, ctx: User):
    await ctx.require_staff("contacts.reveal")
    await ctx.limit("reveal", 30, 3600)
    u = await ctx.db.one("select id, email from users where id = %(u)s and app.staff_in('contacts.reveal', app.user_country(id))", u=uid)
    if not u:
        raise not_found("This person")
    async with ctx.db.system() as db:
        phone = await db.val("select phone from user_profiles where user_id = %(u)s", u=uid)
    await ctx.audit("staff.contact_revealed", target=("user", uid), reason=body.reason)
    return {"email": u["email"], "phone": phone}


class SuspendIn(In):
    reason_code: REASONS
    note: Reason


APPEAL = "You can still sign in to read the reason, appeal, export your data or delete your account."


@router.post("/users/{uid}/suspend", status_code=201)
async def suspend_user(uid: UUID, body: SuspendIn, ctx: User):
    await ctx.require_staff("suspend")
    async with ctx.db.system() as db:
        u = await db.one("select u.id, u.status, u.account_kind, app.user_country(u.id) as country from users u where id = %(u)s for update", u=uid)
        if not u or not await db.val("select app.staff_in('suspend', %(c)s)", c=u["country"]):
            raise not_found("This person")
        if uid == ctx.uid or u["account_kind"] == "staff":
            raise forbidden("End a staff member’s roles first.")
        if u["status"] != "active":
            raise conflict("not_active", "This account is not active.")
        await db.run("update users set status = 'suspended' where id = %(u)s", u=uid)
        row = await db.insert("admin_cases", kind="suspension", user_id=uid, reason_code=body.reason_code, decision_note=body.note, opened_by=ctx.uid)
        sole = await db.all("select o.id, o.name from organisation_members m join organisations o on o.id = m.organisation_id join member_roles r on r.membership_id = m.id and r.role_code = 'owner' where m.user_id = %(u)s and m.status = 'active' and not exists (select 1 from organisation_members m2 join member_roles r2 on r2.membership_id = m2.id and r2.role_code = 'owner' where m2.organisation_id = o.id and m2.status = 'active' and m2.user_id <> %(u)s)", u=uid)
    await ctx.audit("user.suspended", target=("user", uid), changes={"code": body.reason_code}, reason=body.note)
    await notify(ctx.db, uid, "account", "Your account has been suspended", f"Reason: {body.note}\n{APPEAL}", "/account")
    return {**row, "only_owner_of": sole}


@router.post("/organisations/{org}/suspend", status_code=201)
async def suspend_org(org: UUID, body: SuspendIn, ctx: User):
    await ctx.require_staff("suspend")
    async with ctx.db.system() as db:
        o = await db.one("select status, country_code from organisations where id = %(o)s for update", o=org)
        if not o or not await db.val("select app.staff_in('suspend', %(c)s)", c=o["country_code"]):
            raise not_found("This organisation")
        if o["status"] != "active":
            raise conflict("not_active", "This organisation is not active.")
        await db.run("update organisations set status = 'suspended' where id = %(o)s", o=org)
        row = await db.insert("admin_cases", kind="suspension", organisation_id=org, reason_code=body.reason_code, decision_note=body.note, opened_by=ctx.uid)
    await notify_org(ctx.db, org, "org.read", "account", "Your organisation has been suspended", f"Reason: {body.note}\nIts page is hidden and its workspace is read-only. An Owner can appeal by writing to us.", f"/orgs/{org}")
    await ctx.audit("organisation.suspended", org=org, target=("organisation", org), changes={"code": body.reason_code}, reason=body.note)
    return row


# ---------- Organisations ----------
@router.get("/organisations")
async def organisations(ctx: User, q: str | None = None, status: str | None = None, institution: Literal["pending", "approved", "refused"] | None = None, page: Page = 1, size: Size = 30):
    await ctx.require_staff("orgs.find")
    return await ctx.db.page("""select o.id, o.name, o.kind, o.institution_type, o.country_code, o.international, o.status, o.verification_level, o.institution_status, o.official_url, o.created_at, count(*) over() as total_ from organisations o
        where app.staff_in('orgs.find', o.country_code) and o.status <> 'closed' and (%(s)s::text is null or o.status = %(s)s) and (%(i)s::text is null or o.institution_status = %(i)s) and (%(q)s::text is null or o.name ilike '%%' || %(q)s || '%%' or o.registration_number = %(q)s) order by o.created_at desc""", page, size, q=q, s=status, i=institution)


@router.get("/organisations/{org}")
async def organisation(org: UUID, ctx: User):
    await ctx.require_staff("orgs.find")
    o = await ctx.db.one("select id, name, kind, institution_type, country_code, status, buys, supplies, registration_number, official_url, verification_level, verified_on, verification_expires_on, institution_status, created_at from organisations where id = %(o)s and app.staff_in('orgs.find', country_code)", o=org)
    if not o:
        raise not_found("This organisation")
    async with ctx.db.system() as db:
        o["members"] = await db.all("select u.id, u.display_name, array_agg(r.role_code) as roles from organisation_members m join users u on u.id = m.user_id join member_roles r on r.membership_id = m.id where m.organisation_id = %(o)s and m.status = 'active' group by u.id", o=org)
        if await ctx.staff_can("finance.read") or await ctx.staff_can("tickets.billing"):  # what a member pays is for the money team only
            o["plan"] = await db.one("select plan_code, starts_at, ends_at, origin from subscriptions where organisation_id = %(o)s and status = 'active'", o=org)
        o["cases"] = await db.all("select id, kind, status, reason_code, created_at from admin_cases where organisation_id = %(o)s order by created_at desc", o=org)
    o["support_access"] = await ctx.db.all("select id, status, reason, starts_at, ends_at, created_at from support_access where organisation_id = %(o)s and staff_id = %(u)s order by created_at desc limit 5", o=org, u=ctx.uid)
    o["access_open"] = await ctx.db.val("select app.support_open(%(o)s)", o=org)
    return o


@router.post("/organisations/{org}/support-access", status_code=201)
async def ask_access(org: UUID, body: RevealIn, ctx: User):
    await ctx.require_staff("support.request")
    if not await ctx.db.val("select app.staff_in('support.request', app.org_country(%(o)s))", o=org):
        raise not_found("This organisation")
    if await ctx.db.val("select 1 from support_access where organisation_id = %(o)s and staff_id = %(u)s and (status = 'requested' or (status = 'approved' and ends_at > now()))", o=org, u=ctx.uid):
        raise conflict("already_asked", "You already have an open request.")
    row = await ctx.db.insert("support_access", organisation_id=org, staff_id=ctx.uid, reason=body.reason, status="requested")
    await notify_org(ctx.db, org, "support.approve", "account", "Afrivexis support asks to view your records", f"Reason: {body.reason}\nIf you approve, one person can read your records for 60 minutes. They cannot change anything, and you can end it early.", f"/orgs/{org}/settings")
    await ctx.audit("support_access.requested", org=org, target=("support_access", row["id"]), reason=body.reason)
    return row


@router.get("/organisations/{org}/records")
async def records(org: UUID, ctx: User):
    """Read-only, only while an Owner's approval is running, and logged each time."""
    if not ctx.staff or not await ctx.db.val("select app.support_open(%(o)s)", o=org):
        raise forbidden("An Owner of this organisation has not approved access, or the 60 minutes are over.")
    ctx.role_checked = True
    await ctx.audit("support_access.viewed", org=org, target=("organisation", org))
    return {"company": await ctx.db.one("select * from company_profiles where organisation_id = %(o)s", o=org), "offerings": await ctx.db.all("select * from company_offerings where organisation_id = %(o)s", o=org),
            "rfqs": await ctx.db.all("select id, title, status, visibility, closes_at, created_at from rfqs where organisation_id = %(o)s order by created_at desc", o=org), "quotations": await ctx.db.all("select id, rfq_id, status, submitted_at from quotations where organisation_id = %(o)s order by created_at desc", o=org),
            "client_invoices": await ctx.db.all("select id, kind, number, status, coalesce(buyer ->> 'name', '') as client, currency, total_minor, issued_on from sales_invoices where organisation_id = %(o)s order by created_at desc limit 200", o=org)}


# ---------- Cases ----------
@router.get("/cases")
async def cases(ctx: User, status: Literal["open", "decided"] = "open", kind: str | None = None, page: Page = 1, size: Size = 30):
    await ctx.require_staff("cases.read", "institutions.approve")  # the second sees requests from public bodies only
    return await ctx.db.page("""select c.id, c.kind, c.status, c.reason_code, c.details, c.evidence, c.decision_note, c.created_at, c.decided_at, c.parent_id, c.opened_by, c.decided_by, c.user_id, c.organisation_id, app.case_names(c.id) as names, c.decided_by = %(u)s or (c.opened_by = %(u)s) as involved, count(*) over() as total_ from admin_cases c
        where (%(k)s::text is null or c.kind = %(k)s) and case when %(s)s = 'open' then c.status = 'open' else c.status <> 'open' end order by c.created_at""", page, size, s=status, k=kind, u=ctx.uid)


class CaseIn(In):
    decision: Literal["uphold", "overturn", "approve", "refuse", "lift"]
    note: Reason
    evidence: str | None = None


@router.post("/cases/{cid}")
async def decide(cid: UUID, body: CaseIn, ctx: User):
    c = await ctx.db.one("select * from admin_cases where id = %(c)s", c=cid)
    if not c:
        raise not_found("This case")
    if c["status"] != "open":
        raise conflict("decided", "This case has already been decided.")
    perm, allowed = {"suspension": ("suspend.lift", {"lift"}), "appeal": ("suspend.lift", {"uphold", "overturn"}), "recovery": ("recovery", {"approve", "refuse"}), "institution_approval": ("institutions.approve", {"approve", "refuse"})}.get(c["kind"], ("", set()))
    if body.decision not in allowed:
        raise invalid("decision", "This decision does not fit this case.")
    await ctx.require_staff(perm)
    if not await ctx.db.val("select app.staff_in(%(p)s, coalesce(app.org_country(%(o)s), app.user_country(%(u)s)))", p=perm, o=c["organisation_id"], u=c["user_id"]):
        raise not_found("This case")
    out: dict[str, Any] = {"ok": True}
    async with ctx.db.system() as db:
        done = {"decided_by": ctx.uid, "decided_at": datetime.now(UTC), "decision_note": body.note}
        if c["kind"] == "appeal":
            first = await db.val("select opened_by from admin_cases where id = %(p)s", p=c["parent_id"])
            if first == ctx.uid:
                raise forbidden("Someone other than the person who suspended the account must decide the appeal.")
            await db.update("admin_cases", {"id": cid}, done | {"status": "overturned" if body.decision == "overturn" else "upheld"}, "id")
            if body.decision == "overturn":
                await _lift(db, c, c["parent_id"])
        elif c["kind"] == "suspension":
            await _lift(db, c, cid)
        elif c["kind"] == "institution_approval":
            ok = body.decision == "approve"
            await db.update("admin_cases", {"id": cid}, done | {"status": "approved" if ok else "refused", "evidence": body.evidence}, "id")
            await db.run("update organisations set institution_status = %(s)s where id = %(o)s", s="approved" if ok else "refused", o=c["organisation_id"])
        else:
            out = await _recovery(db, ctx, c, body, done)
    if c["user_id"] and c["kind"] != "recovery":
        await notify(ctx.db, c["user_id"], "account", {"overturn": "Your appeal was accepted", "uphold": "Your appeal was not accepted", "lift": "Your account works again"}[body.decision], body.note, "/account")
    elif c["organisation_id"] and c["kind"] != "recovery":
        await notify_org(ctx.db, c["organisation_id"], "org.edit" if c["kind"] == "institution_approval" else "org.read", "account", "Your organisation is confirmed" if body.decision == "approve" else "Your organisation works again" if body.decision == "lift" else "We could not confirm your organisation", body.note, f"/orgs/{c['organisation_id']}")
    await ctx.audit(f"case.{body.decision}", org=c["organisation_id"], target=("case", cid), changes={"kind": c["kind"]}, reason=body.note)
    return out


async def _lift(db: Any, c: dict[str, Any], suspension: UUID) -> None:
    await db.run("update admin_cases set status = 'closed', decided_at = now() where id = %(i)s", i=suspension)
    if c["user_id"]:
        await db.run("update users set status = 'active' where id = %(u)s and status = 'suspended'", u=c["user_id"])
    else:
        await db.run("update organisations set status = 'active' where id = %(o)s and status = 'suspended'", o=c["organisation_id"])


async def _recovery(db: Any, ctx: Ctx, c: dict[str, Any], body: CaseIn, done: dict[str, Any]) -> dict[str, Any]:
    """Two staff members and a 14-day wait, so nobody can take over a business quietly."""
    if body.decision == "refuse":
        await db.update("admin_cases", {"id": c["id"]}, done | {"status": "refused"}, "id")
        await notify(db, c["user_id"], "account", "Your ownership request was refused", body.note)
        return {"ok": True}
    if c["created_at"] > datetime.now(UTC) - timedelta(days=14):
        raise conflict("too_early", "Owners have 14 days to object. This can be approved after that.")
    if not c["second_approver"]:
        await db.update("admin_cases", {"id": c["id"]}, {"second_approver": ctx.uid, "evidence": body.evidence or body.note}, "id")
        return {"ok": True, "waiting_for_second_person": True}
    if c["second_approver"] == ctx.uid:
        raise forbidden("A second staff member must approve this.")
    m = await db.val("select id from organisation_members where organisation_id = %(o)s and user_id = %(u)s and status = 'active'", o=c["organisation_id"], u=c["user_id"])
    if not m:
        raise conflict("not_a_member", "This person is no longer a member of the organisation.")
    await db.run("insert into member_roles values (%(m)s, 'owner') on conflict do nothing", m=m)
    await db.update("admin_cases", {"id": c["id"]}, done | {"status": "approved"}, "id")
    await notify(db, c["user_id"], "account", "You are now an Owner", body.note, f"/orgs/{c['organisation_id']}")
    return {"ok": True}


# ---------- Mentors and events waiting for review ----------
@router.get("/reviews")
async def reviews(ctx: User):
    await ctx.require_staff("content.publish")
    async with ctx.db.system() as db:
        return {"mentors": await db.all("select m.*, u.display_name from mentor_profiles m join users u on u.id = m.user_id where m.status = 'pending' order by m.updated_at"),
                "events": await db.all("select e.*, o.name as organisation from events e left join organisations o on o.id = e.organisation_id where e.status = 'in_review' order by e.starts_at")}


class ReviewIn(In):
    approve: bool
    note: Reason


@router.post("/reviews/{what}/{rid}")
async def review(what: Literal["mentors", "events"], rid: UUID, body: ReviewIn, ctx: User):
    await ctx.require_staff("content.publish")
    async with ctx.db.system() as db:
        if what == "mentors":
            r = await db.one("update mentor_profiles set status = %(s)s where user_id = %(i)s and status = 'pending' returning user_id", s="listed" if body.approve else "refused", i=rid)
        else:
            r = await db.one("update events set status = %(s)s where id = %(i)s and status = 'in_review' returning created_by as user_id", s="published" if body.approve else "draft", i=rid)
    if not r:
        raise not_found("This record")
    await notify(ctx.db, r["user_id"], "events", f"Your {'mentor profile' if what == 'mentors' else 'event'} {'is approved' if body.approve else 'needs changes'}", body.note, "/impact/mentors" if what == "mentors" else f"/events/{rid}")
    await ctx.audit(f"{what[:-1]}.{'approved' if body.approve else 'returned'}", target=(what[:-1], rid), reason=body.note)
    return {"ok": True}


# ---------- Settings ----------
class CountryIn(In):
    status: Literal["planned", "preparing", "active", "paused"]
    coverage_note: str | None = None
    privacy_notes: str | None = None


@router.put("/countries/{code}")
async def country(code: str, body: CountryIn, ctx: User):
    await ctx.require_staff("country.manage")
    if not await ctx.db.update("country_config", {"code": code.upper(), "continent": "Africa"}, body.model_dump(), "code"):
        raise not_found("This country")
    await ctx.audit("country.updated", target=("country", code.upper()), changes={"status": body.status})
    return {"ok": True}


@router.get("/seller-countries")
async def seller_countries(ctx: User):
    await ctx.require_staff("country.manage")
    async with ctx.db.system() as db:
        return await db.all("select c.code, c.name, c.continent, c.may_sell, (select count(*) from organisations o where o.country_code = c.code and o.international and o.status = 'active') as sellers from country_config c where c.continent <> 'Africa' order by c.name")


class SellerCountry(In):
    may_sell: bool
    note: Reason


@router.put("/seller-countries/{code}")
async def seller_country(code: str, body: SellerCountry, ctx: User):
    """Closing a country hides the products of every seller there at once."""
    await ctx.require_staff("country.manage")
    async with ctx.db.system() as db:
        if not await db.run("update country_config set may_sell = %(m)s where code = %(c)s and continent <> 'Africa'", m=body.may_sell, c=code.upper()):
            raise not_found("This country")
    await ctx.audit("country.selling", target=("country", code.upper()), changes={"may_sell": body.may_sell}, reason=body.note)
    return {"ok": True}


class SectorIn(In):
    name: Short
    keywords: list[Short] = []
    status: Literal["active", "retired"] = "active"


@router.put("/sectors/{sid}")
async def sector(sid: UUID, body: SectorIn, ctx: User):
    await ctx.require_staff("taxonomy.edit")
    if not await ctx.db.update("sectors", {"id": sid}, body.model_dump(), "id"):
        raise not_found("This industry")
    await ctx.audit("sector.updated", target=("sector", sid), changes=body.model_dump())
    return {"ok": True}


class NewSector(SectorIn):
    code: Annotated[str, Field(pattern="^[a-z][a-z0-9_]{1,40}$")]   # part of the page address
    parent_id: UUID | None = None


@router.post("/sectors", status_code=201)
async def add_sector(body: NewSector, ctx: User):
    await ctx.require_staff("taxonomy.edit")
    if await ctx.db.val("select 1 from sectors where code = %(c)s", c=body.code):
        raise conflict("exists", "This code is already used.")
    top = await ctx.db.one("select area, parent_id from sectors where id = %(p)s", p=body.parent_id) if body.parent_id else None
    if body.parent_id and (not top or top["parent_id"]):
        raise invalid("parent_id", "Choose one of the main industries.")
    row = await ctx.db.insert("sectors", **body.model_dump(), **({"area": top["area"]} if top else {}))
    await ctx.audit("sector.created", target=("sector", row["id"]), changes={"name": body.name})
    return row


@router.get("/sectors")
async def sectors(ctx: User):
    await ctx.require_staff("taxonomy.edit", "opps.edit")
    return await ctx.db.all("select * from sectors order by parent_id nulls first, sort, name")


@router.get("/flags")
async def flags(ctx: User):
    await ctx.require_staff("flags.manage")
    return await ctx.db.all("select key, enabled, staff_preview, area, description, before_on, updated_at from feature_flags order by area, key")


class FlagIn(In):
    enabled: bool
    staff_preview: bool = False
    reason: Reason


@router.put("/flags/{key}")
async def flag(key: str, body: FlagIn, ctx: User):
    await ctx.require_staff("flags.manage")
    if key == "whatsapp" and (body.enabled or body.staff_preview) and not settings().whatsapp_ready:
        raise conflict("not_set_up", "Add the WhatsApp settings to the server first.")
    if key == "push" and (body.enabled or body.staff_preview) and not settings().push_ready:
        raise conflict("not_set_up", "Add EXPO_ACCESS_TOKEN to the server first.")
    if key == "billing" and body.enabled:
        async with ctx.db.system() as db:
            if (await db.val("select value ->> 'vat' from system_settings where key = 'pricing'")) == "undecided":
                raise conflict("vat_undecided", "Decide first whether prices include VAT, on the plans page.")
            if gaps := missing(*await invoice_rules(ctx.db)):
                raise conflict("invoices_not_ready", "Members who pay need an invoice. On the invoices page, fill in " + ", ".join(gaps) + ".")
            if not settings().payments_ready:
                raise conflict("payments_not_ready", "Nobody could pay yet. The Payments page says what the server still needs.")
            if not any(can_sell(p) for p in await db.all("select * from subscription_plans")):
                raise conflict("no_plan_to_sell", "Every price is still marked as untested. Edit a plan on the plans page and take that mark away.")
    if not await ctx.db.update("feature_flags", {"key": key}, {"enabled": body.enabled, "staff_preview": body.staff_preview, "updated_by": ctx.uid}, "key"):
        raise not_found("This feature")
    await ctx.audit("feature.switched", target=("feature", key), changes={"enabled": body.enabled, "staff_preview": body.staff_preview}, reason=body.reason)
    return {"ok": True}


class PlanIn(In):
    name: Short
    description: Short
    price_minor: int | None = None
    currency: str = Field("ZAR", pattern="^[A-Z]{3}$")
    price_from: bool = False
    billing_interval: Literal["month", "year", "custom"] = "month"
    indicative: bool = True
    entitlements: dict[str, int] = {}


@router.put("/plans/{code}")
async def plan(code: str, body: PlanIn, ctx: User):
    await ctx.require_staff("plans.manage")
    if body.price_minor is not None and body.price_minor < 0:
        raise invalid("price_minor", "Enter a price of zero or more.")
    if not await ctx.db.update("subscription_plans", {"code": code}, body.model_dump(exclude={"entitlements"}), "code"):
        raise not_found("This plan")
    async with ctx.db.system() as db:
        for k, v in body.entitlements.items():
            await db.run("update plan_entitlements set value = %(v)s where plan_code = %(c)s and key = %(k)s", v=max(v, 0), c=code, k=k)
    await ctx.audit("plan.updated", target=("plan", code), changes=body.model_dump())
    return {"ok": True}


class PricingRules(In):
    yearly_months_free: int = Field(ge=0, le=6)
    founding_limit: int = Field(ge=0, le=100000)
    vat: Literal["undecided", "included", "excluded", "not_registered"]


@router.get("/pricing")
async def pricing_rules(ctx: User):
    await ctx.require_staff("plans.manage")
    async with ctx.db.system() as db:
        return {"rules": await db.val("select value from system_settings where key = 'pricing'"), "founding_taken": await db.val("select count(*) from subscriptions where founding_number is not null"), "services": await db.all("select * from service_fees order by name")}


@router.put("/pricing")
async def set_pricing_rules(body: PricingRules, ctx: User):
    await ctx.require_staff("plans.manage")
    async with ctx.db.system() as db:
        await db.run("update system_settings set value = %(v)s, updated_by = %(u)s, updated_at = now() where key = 'pricing'", v=body.model_dump(), u=ctx.uid)
    await ctx.audit("pricing.updated", target=("setting", "pricing"), changes=body.model_dump())
    return {"ok": True}


class FeeIn(In):
    name: Short
    description: Short
    price_minor: int | None = Field(None, ge=0)
    currency: str = Field("ZAR", pattern="^[A-Z]{3}$")
    is_public: bool = False


@router.put("/services/{code}")
async def service_fee(code: str, body: FeeIn, ctx: User):
    await ctx.require_staff("plans.manage")
    if body.is_public and body.price_minor is None:
        raise invalid("price_minor", "Set a price before you show this to the public.")
    if not await ctx.db.update("service_fees", {"code": code}, body.model_dump(), "code"):
        raise not_found("This service")
    await ctx.audit("service_fee.updated", target=("service", code), changes=body.model_dump())
    return {"ok": True}


class GrantPlan(In):
    plan_code: Short
    organisation_id: UUID | None = None
    user_id: UUID | None = None
    ends_at: datetime | None = None
    note: Reason


@router.post("/subscriptions", status_code=201)
async def grant_plan(body: GrantPlan, ctx: User):
    """Gives a plan without payment, for pilots. No money moves through Afrivexis yet."""
    await ctx.require_staff("plans.manage")
    if bool(body.organisation_id) == bool(body.user_id):
        raise invalid("organisation_id", "Choose one organisation or one person.")
    async with ctx.db.system() as db:
        audience = await db.val("select audience from subscription_plans where code = %(c)s", c=body.plan_code)
        abroad = await db.val("select international from organisations where id = %(o)s", o=body.organisation_id)
        if audience != ("international" if abroad else "organisation" if body.organisation_id else "person"):
            raise invalid("plan_code", "This plan is for someone else.")
        await db.run("update subscriptions set status = 'ended', ends_at = now() where status = 'active' and (organisation_id = %(o)s or user_id = %(u)s)", o=body.organisation_id, u=body.user_id)
        row = await db.insert("subscriptions", organisation_id=body.organisation_id, user_id=body.user_id, plan_code=body.plan_code, ends_at=body.ends_at, note=body.note, granted_by=ctx.uid)
    await ctx.audit("plan.granted", org=body.organisation_id, target=("subscription", row["id"]), changes={"plan": body.plan_code, "user": body.user_id}, reason=body.note)
    return row


class SponsorIn(In):
    organisation_id: UUID
    placement: Literal["home", "opportunities", "companies", "impact", "events", "feed"]
    title: Short
    body: Short
    url: Short
    starts_on: date
    ends_on: date


@router.get("/sponsored")
async def sponsored(ctx: User):
    await ctx.require_staff("sponsor.manage")
    return await ctx.db.all("select s.*, o.name as organisation from sponsored_placements s left join organisations o on o.id = s.organisation_id order by s.created_at desc limit 100")


@router.post("/sponsored", status_code=201)
async def add_sponsored(body: SponsorIn, ctx: User):
    await ctx.require_staff("sponsor.manage")
    if not body.url.startswith("https://"):
        raise invalid("url", "Use an https address.")
    row = await ctx.db.insert("sponsored_placements", **body.model_dump())
    await ctx.audit("sponsored.created", org=body.organisation_id, target=("sponsored", row["id"]))
    return row


@router.post("/sponsored/{sid}/{status}")
async def sponsored_status(sid: UUID, status: Literal["approved", "ended"], ctx: User):
    await ctx.require_staff("sponsor.manage")
    if not await ctx.db.update("sponsored_placements", {"id": sid}, {"status": status, "approved_by": ctx.uid}, "id"):
        raise not_found("This placement")
    await ctx.audit(f"sponsored.{status}", target=("sponsored", sid))
    return {"ok": True}


# ---------- Money ----------
@router.get("/finance")
async def finance(ctx: User):
    """What the plans are worth at list price. No payment runs through Afrivexis yet, so nothing here is income."""
    await ctx.require_staff("finance.read")
    async with ctx.db.system() as db:
        plans = await db.all("""select p.code, p.name, p.audience, p.price_minor, p.currency, p.billing_interval, count(s.id) as active, count(s.id) filter (where s.founding_number is not null) as founding, count(s.id) filter (where s.origin = 'staff_grant') as given,
            count(s.id) filter (where s.ends_at < now() + interval '30 days') as ending, (coalesce(sum(coalesce(s.locked_price_minor, p.price_minor, 0) * case when s.billing_interval = 'year' then (12 - (select (value ->> 'yearly_months_free')::int from system_settings where key = 'pricing')) / 12.0 else 1 end) filter (where s.id is not null), 0))::int as month_minor
            from subscription_plans p left join subscriptions s on s.plan_code = p.code and s.status = 'active' and (s.ends_at is null or s.ends_at > now()) group by p.code order by p.audience, p.sort""")
        return {"plans": plans, "selling": bool(await db.val("select enabled from feature_flags where key = 'billing'")), "months": await db.all("select to_char(d, 'YYYY-MM') as month, (select count(*) from subscriptions where date_trunc('month', starts_at) = d) as started, (select count(*) from subscriptions where status <> 'active' and date_trunc('month', ends_at) = d) as ended from generate_series(date_trunc('month', now()) - interval '11 months', date_trunc('month', now()), '1 month') d"),
                "questions": await db.val("select count(*) from support_tickets where category = 'billing' and status in ('open','waiting')")}


@router.get("/finance/subscriptions")
async def subscriptions(ctx: User, plan: str | None = None, status: Literal["active", "ended"] = "active", page: Page = 1, size: Size = 30):
    await ctx.require_staff("finance.read")
    async with ctx.db.system() as db:
        return await db.page("""select s.id, s.plan_code, p.name as plan, s.status, s.starts_at, s.ends_at, s.founding_number, s.origin, s.note, s.organisation_id, p.price_minor, coalesce(o.name, u.display_name) as holder, g.display_name as granted_by, count(*) over() as total_
            from subscriptions s join subscription_plans p on p.code = s.plan_code left join organisations o on o.id = s.organisation_id left join users u on u.id = s.user_id left join users g on g.id = s.granted_by
            where (s.status = 'active') = (%(s)s = 'active') and (%(p)s::text is null or s.plan_code = %(p)s) order by s.starts_at desc""", page, size, s=status, p=plan or None)


# ---------- Audit and health ----------
@router.get("/audit")
async def audit(ctx: User, action: str | None = None, target_id: str | None = None, actor_id: UUID | None = None, result: str | None = None, page: Page = 1, size: Size = 50):
    await ctx.require_staff("audit.read")
    return await ctx.db.page("""select a.*, p.display_name as actor, count(*) over() as total_ from audit_logs a left join people p on p.id = a.actor_id where (%(a)s::text is null or a.action like %(a)s || '%%') and (%(t)s::text is null or a.target_id = %(t)s) and (%(u)s::uuid is null or a.actor_id = %(u)s) and (%(r)s::text is null or a.result = %(r)s) order by a.id desc""",
                             page, size, a=action, t=target_id, u=actor_id, r=result)


@router.get("/health")
async def health(ctx: User):
    await ctx.require_staff("integrations.read")
    s = settings()
    checks = []
    for name, purpose, ready, setting in CONNECTIONS(s):
        checks.append({"name": name, "purpose": purpose, "connected": ready, "setting": setting})
    try:
        async with ctx.db.away(), httpx.AsyncClient(timeout=5) as c:
            auth_ok = (await c.get(f"{s.supabase_url}/auth/v1/health", headers={"apikey": s.supabase_secret_key})).status_code == 200
    except httpx.HTTPError:
        auth_ok = False
    async with ctx.db.system() as db:
        return {"services": checks, "sign_in_service": auth_ok, "jobs": await db.all("select name, last_run_at, last_ok, last_error, last_count from job_runs order by name"),
                "emails": await db.all("select status, count(*) as n from email_outbox group by status"), "imports": await db.all("select s.name, r.status, r.started_at, r.fetched, r.created, r.failed, r.error from source_import_runs r join data_sources s on s.id = r.source_id order by r.started_at desc limit 10")}
