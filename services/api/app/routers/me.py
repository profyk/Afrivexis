"""A person's own account: profile, consents, notices, privacy controls."""
import hashlib
import json
import secrets
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from .. import feed_personal
from ..context import BeforeTheCode, Public, User, create_account
from ..errors import ApiError, conflict, invalid, not_found
from ..notify import ALWAYS, CATEGORIES, NO_EMAIL, notify, security_mail, tell_owner
from ..privacy import delete_account
from ..publishing import legal_to_accept
from .common import In, Long, Page, Reason, Short, Size, region_ok

router = APIRouter(prefix="/me", tags=["me"])


class CompleteSignUp(In):
    display_name: Short
    country: str | None = None
    adult: bool
    accept_terms: bool
    marketing: bool = False


@router.post("/complete")
async def complete(body: CompleteSignUp, ctx: Public):
    if not ctx.claims:
        raise ApiError(401, "sign_in_required", "Please sign in.")
    if ctx.maybe_user:
        return {"ok": True}
    if not body.adult:
        raise invalid("adult", "Afrivexis is for people aged 18 and over.")
    if not body.accept_terms:
        raise invalid("accept_terms", "Please accept the terms and privacy notice to continue.")
    uid = UUID(ctx.claims["sub"])
    async with ctx.db.system() as db:
        email = await db.val("select email from auth.users where id = %(i)s", i=uid)
        versions = await db.val("select value from system_settings where key = 'legal_versions'")
        await create_account(db, uid, email, body.display_name, body.country, body.marketing, versions)
    return {"ok": True}


@router.get("")
async def me(ctx: Public):
    u = ctx.user
    db = ctx.db
    out = {k: u[k] for k in ("id", "email", "display_name", "account_kind", "status", "onboarded_at", "created_at")}
    out["profile"] = await db.one("select headline, bio, country_code, region_id, phone, languages, labels, interests, is_public, ui_language, low_data from user_profiles where user_id = %(u)s", u=u["id"])
    out["sectors"] = [r["sector_id"] for r in await db.all("select sector_id from user_sectors where user_id = %(u)s", u=u["id"])]
    async with db.system():
        out["organisations"] = await db.all(
            """select o.id, o.name, o.kind, o.status, o.buys, o.supplies, o.country_code, o.verification_level, o.institution_status, o.international, c.company_types,
                 array_agg(distinct r.role_code) as roles, array_agg(distinct rp.permission_code) as permissions
               from organisation_members m join organisations o on o.id = m.organisation_id join member_roles r on r.membership_id = m.id left join company_profiles c on c.organisation_id = o.id
               join role_permissions rp on rp.role_code = r.role_code join permissions p on p.code = rp.permission_code and (p.international or not o.international)
               where m.user_id = %(u)s and m.status = 'active' and o.status <> 'closed' group by o.id, c.organisation_id order by o.name""", u=u["id"])
        out["invitations"] = await db.all(
            """select i.id, o.name as organisation, i.role_codes, i.expires_at, p.display_name as invited_by from invitations i
               join organisations o on o.id = i.organisation_id join users p on p.id = i.invited_by
               where lower(i.email) = lower(%(e)s) and i.status = 'open' and i.expires_at > now()""", e=u["email"])
        out["cohort_invitations"] = await db.all(
            """select cm.id, c.name as cohort, p.name as programme, o.name as organisation from cohort_members cm join cohorts c on c.id = cm.cohort_id
               join programmes p on p.id = c.programme_id join organisations o on o.id = p.organisation_id where cm.user_id = %(u)s and cm.status = 'invited'""", u=u["id"])
        staff_roles = await db.all(
            """select s.role_code, x.name, s.office_id, o.name as office, array_agg(rp.permission_code) as permissions from staff_roles s join roles x on x.code = s.role_code left join offices o on o.id = s.office_id
               join role_permissions rp on rp.role_code = s.role_code join permissions p on p.code = rp.permission_code
               where s.user_id = %(u)s and s.ended_at is null and (s.office_id is null or (p.regional and o.status = 'open')) group by s.id, x.name, o.name""", u=u["id"]) if u["account_kind"] == "staff" else []
        idle = await db.val("select (value ->> 'idle_minutes')::int from system_settings where key = 'staff_security'") if staff_roles else None
    out["staff"] = {"active": ctx.staff, "two_step_needed": not ctx.two_step, "locked": ctx.staff_locked, "expired": ctx.staff_expired, "owner": any(r["role_code"] == "super_admin" for r in staff_roles),
                    "idle_minutes": idle, "roles": staff_roles,
                    "permissions": sorted({p for r in staff_roles for p in r["permissions"]})} if staff_roles else None
    out["unread"] = await db.val("select count(*) from notifications where user_id = %(u)s and read_at is null", u=u["id"])
    out["legal_to_accept"] = await legal_to_accept(db, u["id"])
    out["deletion"] = await db.one("select id, due_at from data_requests where user_id = %(u)s and organisation_id is null and kind = 'deletion' and status = 'scheduled'", u=u["id"])
    if u["status"] == "suspended":
        async with db.system():
            out["suspension"] = await db.one("select id, reason_code, decision_note, created_at from admin_cases where user_id = %(u)s and kind = 'suspension' and status = 'open' order by created_at desc limit 1", u=u["id"])
            out["appeal"] = await db.one("select id, status, created_at from admin_cases where user_id = %(u)s and kind = 'appeal' order by created_at desc limit 1", u=u["id"])
    return out


class AcceptIn(In):
    document: Literal["terms", "privacy"]
    version: Short


@router.post("/accept")
async def accept(body: AcceptIn, ctx: User):
    """Records agreement to the version the person was shown, with the time."""
    async with ctx.db.system() as db:
        current = (await db.val("select value from system_settings where key = 'legal_versions'"))[body.document]
    if body.version != current:
        raise conflict("newer_version", "A newer version was published. Please read it first.")
    await ctx.db.run("insert into user_consents (user_id, document, version, granted) values (%(u)s, %(d)s, %(v)s, true)", u=ctx.uid, d=body.document, v=current)
    return {"legal_to_accept": await legal_to_accept(ctx.db, ctx.uid)}


LABELS = Literal["entrepreneur", "youth_entrepreneur", "student", "professional", "job_seeker", "artisan", "informal_business", "sme", "supplier", "buyer", "exporter", "farmer", "investor", "mentor", "researcher", "ngo", "government"]


class ProfileIn(In):
    display_name: Short | None = None
    headline: str | None = None
    bio: Long | None = None
    country_code: str | None = None
    region_id: UUID | None = None
    phone: str | None = None
    languages: list[Short] | None = None
    labels: list[LABELS] | None = None
    interests: list[Short] | None = None
    ui_language: str | None = None
    low_data: bool | None = None
    is_public: bool | None = None
    sectors: list[UUID] | None = None
    onboarded: bool | None = None


@router.patch("")
async def edit(body: ProfileIn, ctx: User):
    vals = body.given("display_name", "sectors", "onboarded")
    for k in ("languages", "labels", "interests", "is_public", "ui_language", "low_data"):
        if k in vals and vals[k] is None:
            vals.pop(k)
    if "ui_language" in vals and not await ctx.db.val("select 1 from ui_languages where code = %(c)s and status <> 'off'", c=vals["ui_language"]):
        raise invalid("ui_language", "This language is not available.")
    if "country_code" in vals or "region_id" in vals:
        old = await ctx.db.one("select country_code, region_id from user_profiles where user_id = %(u)s", u=ctx.uid)
        assert old
        country = vals.get("country_code", old["country_code"])
        if country and not await ctx.db.val("select 1 from country_config where code = %(c)s", c=country):
            raise invalid("country_code", "Choose a country from the list.")
        if country != old["country_code"]:
            vals.setdefault("region_id", None)  # a new country leaves the old province behind
        await region_ok(ctx.db, country, vals.get("region_id"))
    if vals:
        await ctx.db.update("user_profiles", {"user_id": ctx.uid}, vals)
    if body.display_name:
        await ctx.db.run("update users set display_name = %(n)s where id = %(u)s", n=body.display_name, u=ctx.uid)
    if body.onboarded:
        await ctx.db.run("update users set onboarded_at = coalesce(onboarded_at, now()) where id = %(u)s", u=ctx.uid)
    if body.sectors is not None:
        await ctx.db.run("delete from user_sectors where user_id = %(u)s", u=ctx.uid)
        await ctx.db.run("insert into user_sectors select %(u)s, id from sectors where id = any(%(s)s)", u=ctx.uid, s=body.sectors)
    if body.sectors is not None or {"country_code", "region_id", "labels"} & set(vals):
        await feed_personal.changed(ctx.db, ctx.uid)
    return await me(ctx)


# ---------- Notices ----------
@router.get("/notifications")
async def notifications(ctx: User, page: Page = 1, size: Size = 20, unread: bool = False):
    return await ctx.db.page(
        f"select id, category, title, body, link, read_at, created_at, count(*) over() as total_ from notifications where user_id = %(u)s {'and read_at is null' if unread else ''} order by created_at desc", page, size, u=ctx.uid)  # noqa: S608


class ReadIn(In):
    ids: list[UUID] | None = None


@router.post("/notifications/read")
async def mark_read(body: ReadIn, ctx: User):
    await ctx.db.run("update notifications set read_at = now() where user_id = %(u)s and read_at is null and (%(i)s::uuid[] is null or id = any(%(i)s))", u=ctx.uid, i=body.ids)
    return {"ok": True}


@router.get("/preferences")
async def preferences(ctx: User):
    saved = {r["category"]: r for r in await ctx.db.all("select category, in_app, email, whatsapp, push from notification_preferences where user_id = %(u)s", u=ctx.uid)}
    marketing = await ctx.db.val("select granted from user_consents where user_id = %(u)s and document = 'marketing' order by id desc limit 1", u=ctx.uid)
    return {"categories": [{"category": c, "label": label, "locked": c in ALWAYS, "in_app": saved.get(c, {}).get("in_app", True), "email": saved.get(c, {}).get("email", c not in NO_EMAIL), "whatsapp": saved.get(c, {}).get("whatsapp", False), "push": saved.get(c, {}).get("push", True)} for c, label in CATEGORIES.items()],
            "marketing": bool(marketing), "phones": await ctx.db.val("select count(*) from push_devices where user_id = %(u)s", u=ctx.uid)}


class PrefIn(In):
    category: str
    in_app: bool
    email: bool
    whatsapp: bool = False
    push: bool | None = None  # left as it was when a page does not send it


class PrefsIn(In):
    categories: list[PrefIn] = []
    marketing: bool | None = None


@router.put("/preferences")
async def set_preferences(body: PrefsIn, ctx: User):
    for p in body.categories:
        if p.category in CATEGORIES and p.category not in ALWAYS:
            await ctx.db.run(
                """insert into notification_preferences (user_id, category, in_app, email, whatsapp, push) values (%(u)s, %(c)s, %(i)s, %(e)s, %(w)s, coalesce(%(p)s::boolean, true))
                   on conflict (user_id, category) do update set in_app = excluded.in_app, email = excluded.email, whatsapp = excluded.whatsapp, push = coalesce(%(p)s::boolean, notification_preferences.push)""", u=ctx.uid, c=p.category, i=p.in_app, e=p.email, w=p.whatsapp, p=p.push)
    if body.marketing is not None:
        await ctx.db.run("insert into user_consents (user_id, document, version, granted) values (%(u)s, 'marketing', '1', %(g)s)", u=ctx.uid, g=body.marketing)
    return await preferences(ctx)


# ---------- Calendar feed ----------
@router.post("/calendar")
async def calendar_link(ctx: User):
    """Makes a private address for a phone or desktop calendar. Making a new one stops the old one."""
    token = secrets.token_urlsafe(32)
    async with ctx.db.system() as db:
        await db.run("insert into calendar_feeds (user_id, token_hash) values (%(u)s, %(h)s) on conflict (user_id) do update set token_hash = excluded.token_hash, created_at = now()",
                     u=ctx.uid, h=hashlib.sha256(token.encode()).hexdigest())
    return {"path": f"/api/v1/calendar/{token}.ics"}


@router.delete("/calendar")
async def stop_calendar(ctx: User):
    async with ctx.db.system() as db:
        await db.run("delete from calendar_feeds where user_id = %(u)s", u=ctx.uid)
    return {"ok": True}


# ---------- Devices ----------
@router.get("/sessions")
async def sessions(ctx: Public):
    current = (ctx.claims or {}).get("session_id")
    async with ctx.db.system() as db:
        rows = await db.all("select id, created_at, coalesce(refreshed_at at time zone 'utc', updated_at, created_at) as last_used, user_agent from auth.sessions where user_id = %(u)s order by 3 desc", u=ctx.uid)
    return [{**r, "current": str(r["id"]) == current} for r in rows]


@router.delete("/sessions/{sid}")
async def end_session(sid: UUID, ctx: Public):
    async with ctx.db.system() as db:
        if not await db.run("delete from auth.sessions where id = %(i)s and user_id = %(u)s", i=sid, u=ctx.uid):
            raise not_found("This device")
    await ctx.audit("account.session_ended", target=("session", sid))
    return {"ok": True}


# ---------- A safe way back in ----------
LETTERS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # none that look alike


def _code_hash(code: str) -> str:
    return hashlib.sha256("".join(c for c in code.upper() if c.isalnum()).encode()).hexdigest()


@router.get("/recovery-codes")
async def recovery_codes(ctx: Public):
    async with ctx.db.system() as db:
        return await db.one("select count(*) as left, max(created_at) as made_at from recovery_codes where user_id = %(u)s and used_at is null", u=ctx.uid)


@router.post("/recovery-codes", status_code=201)
async def new_recovery_codes(ctx: Public):
    """Eight codes, shown once. Each works one time, when the phone with the authenticator is lost. New codes stop the old ones."""
    uid = ctx.uid
    if (ctx.claims or {}).get("aal") != "aal2":
        raise ApiError(403, "two_step_required", "Turn on two-step sign-in and enter your code first.")
    ctx.require_recent_sign_in()
    await ctx.limit("recovery_codes", 10, 3600)
    codes = ["-".join("".join(secrets.choice(LETTERS) for _ in range(4)) for _ in range(4)) for _ in range(8)]
    async with ctx.db.system() as db:
        await db.run("delete from recovery_codes where user_id = %(u)s", u=uid)
        for c in codes:
            await db.insert("recovery_codes", user_id=uid, code_hash=_code_hash(c))
    await ctx.audit("account.recovery_codes_made", target=("user", uid))
    await security_mail(ctx.db, uid, "New recovery codes were made", "Your earlier recovery codes no longer work.")
    return {"codes": codes}


class RecoverIn(In):
    code: Short


@router.post("/recover")
async def recover(body: RecoverIn, ctx: BeforeTheCode):
    """After the password, one recovery code removes the lost authenticator. The person then sets up a new one, so an admin still can't work without it."""
    uid = ctx.uid
    await ctx.limit("recover", 5, 3600)
    ctx.require_recent_sign_in()
    async with ctx.db.system() as db:
        good = await db.run("update recovery_codes set used_at = now() where user_id = %(u)s and code_hash = %(h)s and used_at is null", u=uid, h=_code_hash(body.code))
        if good:
            await db.run("delete from auth.mfa_factors where user_id = %(u)s", u=uid)
            await db.run("delete from auth.sessions where user_id = %(u)s and id::text <> %(s)s", u=uid, s=str((ctx.claims or {}).get("session_id")))
            await db.run("delete from recovery_codes where user_id = %(u)s", u=uid)
    if not good:
        ctx.refused("account.recovery_refused", target=("user", uid))
        raise invalid("code", "This code is not right, or it was used before.")
    await ctx.audit("account.recovered", target=("user", uid))
    await security_mail(ctx.db, uid, "A recovery code was used on your account", "Two-step sign-in was removed and every other device was signed out. Set up your new authenticator now, then make new recovery codes.")
    if ctx.user["account_kind"] == "staff":
        await tell_owner(ctx.db, f"{ctx.user['display_name']} used a recovery code", "They must set up a new authenticator before they can work. If you did not expect this, lock the account.", "/admin/security", skip=uid)
    return {"ok": True}


# ---------- Privacy ----------
class AppealIn(In):
    details: Reason


@router.post("/appeal")
async def appeal(body: AppealIn, ctx: Public):
    if ctx.user["status"] != "suspended":
        raise conflict("not_suspended", "Your account is not suspended.")
    async with ctx.db.system() as db:
        case = await db.one("select id from admin_cases where user_id = %(u)s and kind = 'suspension' and status = 'open' order by created_at desc limit 1", u=ctx.uid)
        if await db.val("select 1 from admin_cases where parent_id = %(c)s and kind = 'appeal'", c=case["id"] if case else None):
            raise conflict("already_appealed", "You have already appealed this decision.")
        row = await db.insert("admin_cases", kind="appeal", user_id=ctx.uid, parent_id=case["id"] if case else None, details=body.details, opened_by=ctx.uid)
    await ctx.audit("account.appealed", target=("case", row["id"]))
    return row


EXPORT = {
    "account": "select id, email, display_name, status, created_at from users where id = %(u)s",
    "profile": "select * from user_profiles where user_id = %(u)s",
    "consents": "select document, version, granted, created_at from user_consents where user_id = %(u)s order by id",
    "memberships": "select o.name, m.status, m.started_at, m.ended_at from organisation_members m join organisations o on o.id = m.organisation_id where m.user_id = %(u)s",
    "saved_opportunities": "select o.ref, o.title, s.stage, s.notes, s.created_at from saved_opportunities s join opportunities o on o.id = s.opportunity_id where s.user_id = %(u)s and s.organisation_id is null",
    "saved_searches": "select name, filters, frequency from saved_searches where user_id = %(u)s and organisation_id is null",
    "applications": "select o.title, a.message, a.status, a.created_at from applications a join opportunities o on o.id = a.opportunity_id where a.user_id = %(u)s",
    "skills_profile": "select * from skills_profiles where user_id = %(u)s",
    "skills_entries": "select * from skills_entries where user_id = %(u)s",
    "business_ideas": "select * from business_ideas where user_id = %(u)s",
    "journey": "select s.title, j.tasks_done, j.notes, j.completed_at from journey_progress j join journey_steps s on s.id = j.step_id where j.user_id = %(u)s",
    "lessons_completed": "select a.title, l.completed_at from learning_progress l join articles a on a.id = l.article_id where l.user_id = %(u)s",
    "messages_sent": "select body, created_at from messages where sender_id = %(u)s order by created_at",
    "group_posts": "select body, created_at from group_posts where user_id = %(u)s",
    "events": "select e.title, r.status from event_registrations r join events e on e.id = r.event_id where r.user_id = %(u)s",
    "assistant_questions": "select question, answer, created_at from assistant_queries where user_id = %(u)s",
    "questions_to_support": "select t.ref, t.subject, t.status, m.side, m.body, m.created_at from support_tickets t join support_messages m on m.ticket_id = t.id and not m.internal where t.user_id = %(u)s order by m.id",
    "invoice_details": "select name, address, vat_number, email, reference from billing_profiles where user_id = %(u)s",
    "invoices": "select kind, number, status, issued_on, due_on, paid_on, currency, lines, net_minor, vat_minor, total_minor, buyer from invoices where user_id = %(u)s and status <> 'draft' order by issued_on, number",
    "credit_reports": "select * from credit_reports where user_id = %(u)s order by created_at",
    "credit_steps": "select r.ref, e.step, e.kind, e.body, e.made_at, e.record, e.digest from credit_entries e join credit_reports r on r.id = e.report_id where r.user_id = %(u)s order by r.created_at, e.step",
    "credit_public": "select h.name, h.title, h.story, h.status, h.shown_at from credit_honours h join credit_reports r on r.id = h.report_id where r.user_id = %(u)s",
    "results": "select kind, happened_on, amount, currency, people, jobs_kind, title, note, helped, check_status, created_at from results where user_id = %(u)s order by created_at",
    "mentor_profile": "select headline, about, topics, country_code, availability, status, created_at from mentor_profiles where user_id = %(u)s",
    "mentor_requests": "select message, status, created_at from mentor_requests where user_id = %(u)s order by created_at",
    "investor_page": "select name, kind, about, offers, how_to_apply, apply_url, instruments, stages, country_codes, amount_min, amount_max, currency, facts, published, created_at from investor_profiles where user_id = %(u)s",
    "requests_to_join": "select o.name, j.message, j.status, j.created_at from join_requests j join organisations o on o.id = j.organisation_id where j.user_id = %(u)s order by j.created_at",
    "news_feed": "select kind, item_id, mark, created_at from feed_marks where user_id = %(u)s order by created_at",
    "feed_topics": "select f.name, t.created_at from user_topics t join feed_topics f on f.code = t.code where t.user_id = %(u)s order by t.created_at",
    "feed_learned": "select tag, score, at from feed_tastes where user_id = %(u)s order by score desc",
    "feed_posts_shown": "select kind, item_id, times, did, last_at from feed_shown where user_id = %(u)s order by last_at",
    "following": "select o.name, f.created_at from follows f join organisations o on o.id = f.organisation_id where f.user_id = %(u)s order by f.created_at",
    "messages_to_us": "select ref, topic, message, status, created_at from contact_messages where user_id = %(u)s order by created_at",
    "phones": "select platform, name, time_zone, created_at, last_seen_at from push_devices where user_id = %(u)s",
    "notification_choices": "select category, in_app, email, whatsapp, push from notification_preferences where user_id = %(u)s",
    "plans": "select plan_code, status, billing_interval, starts_at, ends_at, cancelled_at from subscriptions where user_id = %(u)s order by starts_at",
    "payments": "select reference, purpose, amount_minor, currency, status, paid_at, created_at from payments where user_id = %(u)s order by created_at",
    "cards": "select brand, last4, exp_month, exp_year, bank, created_at, removed_at from payment_cards where user_id = %(u)s",
    "staff_roles": "select role_code, created_at, ended_at from staff_roles where user_id = %(u)s order by created_at",
    "staff_access_to_your_details": "select action, reason, created_at from audit_logs where target_type = 'user' and target_id = %(u)s::text and action = 'staff.contact_revealed'",
}


@router.post("/export")
async def export(ctx: Public):
    ctx.require_recent_sign_in()
    await ctx.limit("export", 5, 3600)
    async with ctx.db.system() as db:
        data = {name: await db.all(sql, u=ctx.uid) for name, sql in EXPORT.items()}
        await db.run("insert into data_requests (user_id, kind, status, completed_at) values (%(u)s, 'export', 'done', now())", u=ctx.uid)
    await ctx.audit("account.exported", target=("user", ctx.uid))
    return JSONResponse(json.loads(json.dumps({"made_at": datetime.now(UTC), **data}, default=str)), headers={"content-disposition": 'attachment; filename="afrivexis-my-data.json"', "cache-control": "no-store"})


class DeleteIn(In):
    when: Literal["now", "in_30_days"]


@router.post("/delete")
async def delete(body: DeleteIn, ctx: Public):
    ctx.require_recent_sign_in()
    async with ctx.db.system() as db:
        sole = await db.all(
            """select o.name from organisation_members m join organisations o on o.id = m.organisation_id and o.status in ('active','suspended')
               join member_roles r on r.membership_id = m.id and r.role_code = 'owner' where m.user_id = %(u)s and m.status = 'active'
               and not exists (select 1 from organisation_members m2 join member_roles r2 on r2.membership_id = m2.id and r2.role_code = 'owner'
                 where m2.organisation_id = m.organisation_id and m2.status = 'active' and m2.user_id <> m.user_id)""", u=ctx.uid)
        if sole:
            raise conflict("last_owner", "You are the only Owner of " + ", ".join(r["name"] for r in sole) + ". Appoint another Owner or close it first.")
        if ctx.user["account_kind"] == "staff":
            raise conflict("staff_account", "The owner of Afrivexis must end your staff roles first." if not await db.val("select 1 from staff_roles where user_id = %(u)s and role_code = 'super_admin' and ended_at is null", u=ctx.uid) else "Hand Afrivexis to a new owner first. This is done on the server, see docs/ADMIN_PANEL_AND_MFA.md.")
        if body.when == "now":
            await ctx.audit("account.deleted", target=("user", ctx.uid))
            await delete_account(db, ctx.uid)
            return {"status": "deleted"}
        due = datetime.now(UTC) + timedelta(days=30)
        if not await db.val("select 1 from data_requests where user_id = %(u)s and organisation_id is null and kind = 'deletion' and status = 'scheduled'", u=ctx.uid):
            await db.insert("data_requests", user_id=ctx.uid, kind="deletion", due_at=due)
    await ctx.audit("account.deletion_scheduled", target=("user", ctx.uid))
    await notify(ctx.db, ctx.uid, "account", "Your account will be deleted in 30 days", "You can cancel this from your account page until then.", "/account/privacy")
    return {"status": "scheduled", "due_at": due}


@router.post("/delete/cancel")
async def cancel_delete(ctx: Public):
    if not await ctx.db.run("update data_requests set status = 'cancelled' where user_id = %(u)s and organisation_id is null and kind = 'deletion' and status = 'scheduled'", u=ctx.uid):
        raise not_found("A scheduled deletion")
    await ctx.audit("account.deletion_cancelled", target=("user", ctx.uid))
    return {"ok": True}


