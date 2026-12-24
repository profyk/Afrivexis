"""Organisations, their members, invitations and join requests."""
import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import EmailStr

from ..context import Ctx, User
from ..errors import ApiError, conflict, forbidden, invalid, not_found
from ..notify import notify, notify_org, queue_email
from ..projects import banned
from .common import AFRICA, In, Page, Reason, Short, Size, Url, entitlement, region_ok
from .companies import TYPES

router = APIRouter(tags=["organisations"])
Role = Literal["owner", "admin", "procurement", "sales", "finance", "programme_manager", "readonly"]


class OrgIn(In):
    name: Short
    kind: Literal["individual", "informal", "registered", "institution"]
    institution_type: Literal["government", "ngo", "chamber", "funder", "university", "support_organisation", "corporate", "bank", "insurer", "telecom"] | None = None
    buys: bool = False
    supplies: bool = False
    country_code: str
    region_id: UUID | None = None
    city: Short | None = None
    registration_number: str | None = None
    official_url: Url | None = None
    sectors: list[UUID] = []
    company_types: list[TYPES] = []


class OrgEdit(In):
    name: Short | None = None
    kind: Literal["individual", "informal", "registered"] | None = None
    buys: bool | None = None
    supplies: bool | None = None
    registration_number: str | None = None
    official_url: Url | None = None


BANNED = "This cannot be used right now, because of an earlier decision about unfinished work. Write to us if you think that is wrong."


@router.post("/organisations", status_code=201)
async def create(body: OrgIn, ctx: User):
    await ctx.limit("org_create", 5, 86400)
    if body.kind == "institution" and not (body.institution_type and body.official_url):
        raise invalid("official_url", "Institutions need a type and an official web page.")
    if body.kind in ("individual", "informal") and body.registration_number:
        raise invalid("registration_number", "Choose “Registered business” if you have a registration number.")
    if await banned(ctx.db, ctx.uid, body.registration_number):
        raise forbidden(BANNED)
    async with ctx.db.system() as db:
        place = await db.one("select status, may_sell from country_config where code = %(c)s", c=body.country_code)
        abroad = bool(place and place["may_sell"] and await ctx.on("international_sellers"))
        if not abroad and (body.country_code not in AFRICA or not place or place["status"] == "paused"):
            raise invalid("country_code", "We can’t open accounts in this country now.")
        await region_ok(db, body.country_code, body.region_id)
        vals = body.model_dump(exclude={"sectors", "company_types", "region_id", "city"})
        if abroad:  # a seller outside Africa is a registered company that sells, and gives us something to check it by
            if body.kind != "registered":
                raise invalid("kind", "Only registered companies can sell from outside Africa.")
            if not (body.registration_number or "").strip():
                raise invalid("registration_number", "Give the number in your country’s company register. We check it.")
            if not body.official_url:
                raise invalid("official_url", "Give your company’s official website. We check it.")
            vals |= {"international": True, "supplies": True, "buys": False}
        org = await db.insert("organisations", "*", **vals, created_by=ctx.uid, institution_status="pending" if body.kind == "institution" else "not_applicable")
        m = await db.insert("organisation_members", organisation_id=org["id"], user_id=ctx.uid)
        await db.run("insert into member_roles values (%(m)s, 'owner')", m=m["id"])
        slug = "".join(c if c.isalnum() else "-" for c in body.name.lower()).strip("-")[:60] or "company"
        while "--" in slug:
            slug = slug.replace("--", "-")
        if await db.val("select 1 from company_profiles where slug = %(s)s", s=slug):
            slug = f"{slug}-{secrets.token_hex(3)}"
        await db.insert("company_profiles", "slug", organisation_id=org["id"], slug=slug, operating_countries=[] if abroad else [body.country_code], company_types=list(body.company_types), region_id=body.region_id, city=body.city)
        await db.run("insert into company_sectors select %(o)s, id from sectors where id = any(%(s)s)", o=org["id"], s=body.sectors)
        if body.kind == "institution":
            await db.insert("admin_cases", kind="institution_approval", organisation_id=org["id"], opened_by=ctx.uid, details=body.official_url)
    await ctx.audit("organisation.created", org=org["id"], target=("organisation", org["id"]))
    return org


@router.get("/organisations/similar")
async def similar(name: str, ctx: User, registration_number: str | None = None):
    """Shown while creating an organisation, so people join an existing one instead of repeating it. The account of one person is never suggested to others."""
    await ctx.limit("org_similar", 60, 60)
    async with ctx.db.system() as db:
        return await db.all(
            """select id, name, country_code, verification_level from organisations where status = 'active' and kind <> 'individual'
               and (extensions.similarity(name, %(n)s) > 0.45 or (%(r)s::text is not null and registration_number = %(r)s)) order by extensions.similarity(name, %(n)s) desc limit 5""", n=name, r=registration_number)


@router.get("/organisations/{org}")
async def get(org: UUID, ctx: User):
    await ctx.require(org, "org.read")
    o = await ctx.db.one("select * from organisations where id = %(o)s", o=org)
    assert o
    o["permissions"] = [r["permission_code"] for r in await ctx.db.all(
        """select distinct rp.permission_code from organisation_members m join member_roles r on r.membership_id = m.id join role_permissions rp on rp.role_code = r.role_code join permissions p on p.code = rp.permission_code
           where (p.international or not %(abroad)s) and m.organisation_id = %(o)s and m.user_id = %(u)s and m.status = 'active'""", o=org, u=ctx.uid, abroad=o["international"])]
    async with ctx.db.system() as db:
        o["plan"] = await db.one("select p.code, p.name from subscriptions s join subscription_plans p on p.code = s.plan_code where s.organisation_id = %(o)s and s.status = 'active'", o=org) or ({"code": None, "name": "No plan yet"} if o["international"] else {"code": "business_free", "name": "Business starter"})
        o["owners"] = await db.val("select count(*) from organisation_members m join member_roles r on r.membership_id = m.id where m.organisation_id = %(o)s and m.status = 'active' and r.role_code = 'owner'", o=org)
    return o


@router.patch("/organisations/{org}")
async def edit(org: UUID, body: OrgEdit, ctx: User):
    await ctx.require(org, "org.edit")
    old = await ctx.db.one("select * from organisations where id = %(o)s", o=org)
    vals = {k: v for k, v in body.given().items() if v is not None or k in ("registration_number", "official_url")}
    assert old
    if old["kind"] == "institution" and vals.get("kind"):
        raise conflict("institution", "An institution stays an institution. Open another account for a business.")
    if old["international"]:
        if vals.get("kind", "registered") != "registered" or vals.get("buys") or vals.get("supplies") is False:
            raise conflict("international", "A seller outside Africa stays a registered company that sells.")
        if any(k in vals and not vals[k] for k in ("registration_number", "official_url")):
            raise conflict("international", "We need the registration number and the official website to check your company.")
        if old["verification_level"] >= 2 and vals.get("official_url", old["official_url"]) != old["official_url"]:
            raise conflict("verified_details", "This website was checked. Ask for a new check to change it.")
    if old["verification_level"] >= 2 and any(k in vals and vals[k] != old[k] for k in ("name", "registration_number", "kind")):
        raise conflict("verified_details", "This name and number were checked. Ask for a new check to change them.")
    if vals.get("registration_number") and vals["registration_number"] != old["registration_number"] and await banned(ctx.db, ctx.uid, vals["registration_number"]):
        raise forbidden(BANNED)
    row = await ctx.db.update("organisations", {"id": org}, vals)
    await ctx.audit("organisation.edited", org=org, target=("organisation", org), changes={k: [old[k], v] for k, v in vals.items() if old[k] != v})
    return row


@router.get("/organisations/{org}/activity")
async def activity(org: UUID, ctx: User, page: Page = 1, size: Size = 30):
    await ctx.require(org, "activity.read")
    data = await ctx.db.page("select l.id, l.created_at, l.actor_id, l.actor_kind, l.action, l.target_type, l.target_id, l.changes, count(*) over() as total_ from audit_logs l where organisation_id = %(o)s order by l.id desc", page, size, o=org)
    async with ctx.db.system() as db:
        names = {r["id"]: r["display_name"] for r in await db.all("select id, display_name from users where id = any(%(i)s)", i=[r["actor_id"] for r in data["items"] if r["actor_id"]])}
    for r in data["items"]:
        r["actor"] = "Afrivexis staff" if r["actor_kind"] == "staff" else names.get(r["actor_id"], "Afrivexis")
        if r["actor_kind"] == "staff":
            r["actor_id"] = None
    return data


class CloseIn(In):
    confirm_name: str


@router.post("/organisations/{org}/close")
async def close(org: UUID, body: CloseIn, ctx: User):
    await ctx.require(org, "org.close")
    ctx.require_recent_sign_in()
    name = await ctx.db.val("select name from organisations where id = %(o)s", o=org)
    if body.confirm_name.strip() != name:
        raise invalid("confirm_name", "Type the organisation’s name exactly.")
    async with ctx.db.system() as db:
        if await db.val("select 1 from organisations where id = %(o)s and work_hold_at is not null union all select 1 from project_cases c left join projects p on p.id = c.project_id where c.status in ('open','second','appealed') and %(o)s in (c.organisation_id, p.contractor_org, p.client_org) limit 1", o=org):
            raise conflict("open_case", "This organisation has an open case about a job. It can close once our team has decided.")
    await notify_org(ctx.db, org, "org.read", "team", f"{name} is being closed", "It is hidden now. An Owner can undo this for 30 days.", f"/orgs/{org}/settings")
    async with ctx.db.system() as db:
        await db.run("update organisations set status = 'closing', close_after = now() + interval '30 days' where id = %(o)s", o=org)
        await db.run("update company_profiles set published = false where organisation_id = %(o)s", o=org)
        await db.run("update rfqs set status = 'cancelled' where organisation_id = %(o)s and status in ('draft','open')", o=org)
        await db.run("update api_keys set revoked_at = now() where organisation_id = %(o)s and revoked_at is null", o=org)
    await ctx.audit("organisation.closing", org=org, target=("organisation", org))
    return {"ok": True}


@router.post("/organisations/{org}/reopen")
async def reopen(org: UUID, ctx: User):
    await ctx.require(org, "org.close")
    async with ctx.db.system() as db:
        if not await db.run("update organisations set status = 'active', close_after = null where id = %(o)s and status = 'closing'", o=org):
            raise conflict("not_closing", "This organisation is not being closed.")
    await ctx.audit("organisation.reopened", org=org, target=("organisation", org))
    return {"ok": True}


# ---------- Members ----------
@router.get("/organisations/{org}/members")
async def members(org: UUID, ctx: User):
    await ctx.require(org, "members.read")
    rows = await ctx.db.all(
        """select m.id, m.user_id, u.display_name, u.email, m.started_at, array_agg(r.role_code) as roles from organisation_members m
           join users u on u.id = m.user_id join member_roles r on r.membership_id = m.id where m.organisation_id = %(o)s and m.status = 'active' group by m.id, u.id order by u.display_name""", o=org)
    out: dict = {"members": rows, "invitations": [], "join_requests": []}
    if await ctx.can(org, "members.invite"):
        out["invitations"] = await ctx.db.all("select id, email, role_codes, expires_at, created_at from invitations where organisation_id = %(o)s and status = 'open' and expires_at > now() order by created_at desc", o=org)
        async with ctx.db.system() as db:
            out["join_requests"] = await db.all("select j.id, j.message, j.created_at, u.display_name from join_requests j join users u on u.id = j.user_id where organisation_id = %(o)s and j.status = 'open' order by j.created_at", o=org)
    return out


async def _may_grant(ctx: Ctx, org: UUID, roles: list[str]) -> None:
    if {"owner", "admin"} & set(roles) and not await ctx.can(org, "owners.manage"):
        raise forbidden("Only an Owner can appoint Owners and Administrators.")


async def _seat_free(ctx: Ctx, org: UUID, *, counting_invites: bool) -> None:
    async with ctx.db.system() as db:
        used = await db.val("select count(*) from organisation_members where organisation_id = %(o)s and status = 'active'", o=org)
        if counting_invites:
            used += await db.val("select count(*) from invitations where organisation_id = %(o)s and status = 'open' and expires_at > now()", o=org)
    if used >= await entitlement(ctx.db, "members", org=org):
        raise ApiError(402, "plan_limit", "Your plan has no free team places. Remove someone or ask us about a larger plan.")


class RolesIn(In):
    roles: list[Role]


class InviteIn(In):
    email: EmailStr
    roles: list[Role]


@router.post("/organisations/{org}/invitations", status_code=201)
async def invite(org: UUID, body: InviteIn, ctx: User):
    await ctx.require(org, "members.invite")
    if not body.roles:
        raise invalid("roles", "Choose at least one role.")
    await _may_grant(ctx, org, body.roles)
    await _seat_free(ctx, org, counting_invites=True)
    token = secrets.token_urlsafe(32)
    async with ctx.db.system() as db:
        if await db.val("select count(*) from invitations where organisation_id = %(o)s and status = 'open' and expires_at > now()", o=org) >= 20:
            raise conflict("too_many_invitations", "You have 20 open invitations. Cancel one first.")
        if await db.val("select 1 from organisation_members m join users u on u.id = m.user_id where m.organisation_id = %(o)s and m.status = 'active' and lower(u.email) = lower(%(e)s)", o=org, e=body.email):
            raise conflict("already_member", "This person is already in the team.")
        await db.run("update invitations set status = 'cancelled' where organisation_id = %(o)s and lower(email) = lower(%(e)s) and status = 'open'", o=org, e=body.email)
        row = await db.insert("invitations", "id, email, role_codes, expires_at", organisation_id=org, email=body.email, role_codes=body.roles, invited_by=ctx.uid, token_hash=hashlib.sha256(token.encode()).hexdigest())
        name = await db.val("select name from organisations where id = %(o)s", o=org)
    from ..config import settings
    await queue_email(ctx.db, body.email, "team", f"{ctx.user['display_name']} invited you to {name} on Afrivexis",
                      f"You have been invited to join {name} as {', '.join(body.roles)}. The invitation lasts 7 days and works for this email address only.", f"{settings().web_url}/invitations/{token}")
    await ctx.audit("member.invited", org=org, target=("invitation", row["id"]), changes={"roles": body.roles})
    return row


@router.delete("/organisations/{org}/invitations/{iid}")
async def cancel_invite(org: UUID, iid: UUID, ctx: User):
    await ctx.require(org, "members.invite")
    async with ctx.db.system() as db:
        if not await db.run("update invitations set status = 'cancelled' where id = %(i)s and organisation_id = %(o)s and status = 'open'", i=iid, o=org):
            raise not_found("This invitation")
    await ctx.audit("invitation.cancelled", org=org, target=("invitation", iid))
    return {"ok": True}


class AnswerIn(In):
    accept: bool
    token: str | None = None
    id: UUID | None = None


@router.post("/invitations/answer")
async def answer_invite(body: AnswerIn, ctx: User):
    await ctx.limit("invite_answer", 20, 600)
    async with ctx.db.system() as db:
        inv = await db.one("select * from invitations where (token_hash = %(h)s or id = %(i)s) for update", h=hashlib.sha256((body.token or "").encode()).hexdigest(), i=body.id)
        if not inv or (not body.token and inv["email"].lower() != ctx.user["email"].lower()):
            raise not_found("This invitation")
        if inv["status"] != "open" or inv["expires_at"] < datetime.now(UTC):
            raise conflict("invitation_closed", "This invitation has expired or was already used. Ask for a new one.")
        if inv["email"].lower() != ctx.user["email"].lower():
            raise ApiError(403, "wrong_email", "This invitation was sent to a different email address. Sign in with that address or ask for a new invitation.")
        org = inv["organisation_id"]
        if not body.accept:
            await db.run("update invitations set status = 'declined' where id = %(i)s", i=inv["id"])
            return {"status": "declined"}
        need = "owners.manage" if {"owner", "admin"} & set(inv["role_codes"]) else "members.invite"
        if not await db.val(
            """select 1 from organisation_members m join organisations o on o.id = m.organisation_id and o.status = 'active' join member_roles r on r.membership_id = m.id
               join role_permissions p on p.role_code = r.role_code and p.permission_code = %(p)s where m.organisation_id = %(o)s and m.user_id = %(u)s and m.status = 'active'""", p=need, o=org, u=inv["invited_by"]):
            raise conflict("inviter_left", "The person who invited you can no longer do so. Ask for a new invitation.")
        if not await db.val("select 1 from organisation_members where organisation_id = %(o)s and user_id = %(u)s and status = 'active'", o=org, u=ctx.uid):
            await _seat_free(ctx, org, counting_invites=False)
            m = await db.insert("organisation_members", organisation_id=org, user_id=ctx.uid)
            await db.run("insert into member_roles select %(m)s, unnest(%(r)s::text[])", m=m["id"], r=inv["role_codes"])
        await db.run("update invitations set status = 'accepted' where id = %(i)s", i=inv["id"])
    await ctx.audit("member.joined", org=org, target=("user", ctx.uid), changes={"roles": inv["role_codes"]})
    await notify(ctx.db, inv["invited_by"], "team", f"{ctx.user['display_name']} joined your team", link=f"/orgs/{org}/team")
    return {"status": "accepted", "organisation_id": org}


async def _member(ctx: Ctx, org: UUID, mid: UUID) -> dict:
    row = await ctx.db.one(
        "select m.id, m.user_id, array_agg(r.role_code) as roles from organisation_members m join member_roles r on r.membership_id = m.id where m.id = %(m)s and m.organisation_id = %(o)s and m.status = 'active' group by m.id", m=mid, o=org)
    if not row:
        raise not_found("This member")
    return row


@router.put("/organisations/{org}/members/{mid}/roles")
async def set_roles(org: UUID, mid: UUID, body: RolesIn, ctx: User):
    await ctx.require(org, "members.manage")
    m = await _member(ctx, org, mid)
    if not body.roles:
        raise invalid("roles", "Choose at least one role.")
    await _may_grant(ctx, org, [*body.roles, *m["roles"]])
    if {"owner"} & (set(body.roles) ^ set(m["roles"])):
        ctx.require_recent_sign_in()
    async with ctx.db.system() as db:
        await db.run("delete from member_roles where membership_id = %(m)s and role_code <> all(%(r)s)", m=mid, r=body.roles)
        await db.run("insert into member_roles select %(m)s, unnest(%(r)s::text[]) on conflict do nothing", m=mid, r=body.roles)
        await db.run("set constraints all immediate")
        # Open invitations this person may no longer make are cancelled.
        if not {"owner", "admin"} & set(body.roles):
            await db.run("update invitations set status = 'cancelled' where organisation_id = %(o)s and invited_by = %(u)s and status = 'open'", o=org, u=m["user_id"])
    await ctx.audit("member.roles_changed", org=org, target=("user", m["user_id"]), changes={"roles": [m["roles"], body.roles]})
    if m["user_id"] != ctx.uid:
        await notify(ctx.db, m["user_id"], "team", "Your role in an organisation changed", f"You are now: {', '.join(body.roles)}.", f"/orgs/{org}")
    return {"ok": True}


@router.delete("/organisations/{org}/members/{mid}")
async def remove_member(org: UUID, mid: UUID, ctx: User):
    await ctx.require(org, "members.read")
    m = await _member(ctx, org, mid)
    leaving = m["user_id"] == ctx.uid
    if not leaving:
        await ctx.require(org, "members.manage")
        await _may_grant(ctx, org, m["roles"])
    async with ctx.db.system() as db:
        await db.run("update organisation_members set status = 'ended', ended_at = now() where id = %(m)s", m=mid)
        await db.run("set constraints all immediate")
        await db.run("update invitations set status = 'cancelled' where organisation_id = %(o)s and invited_by = %(u)s and status = 'open'", o=org, u=m["user_id"])
    # The person may just have left, so write the entry before their access is recalculated.
    async with ctx.db.system():
        await ctx.audit("member.left" if leaving else "member.removed", org=org, target=("user", m["user_id"]))
    if not leaving:
        await notify(ctx.db, m["user_id"], "team", "You were removed from an organisation", "Your personal account is not affected.")
    return {"ok": True}


# ---------- Join requests ----------
class JoinIn(In):
    message: str | None = None


@router.post("/organisations/{org}/join-requests", status_code=201)
async def ask_to_join(org: UUID, body: JoinIn, ctx: User):
    await ctx.limit("join", 10, 86400)
    async with ctx.db.system() as db:
        name = await db.val("select name from organisations where id = %(o)s and status = 'active'", o=org)
        if not name:
            raise not_found("This organisation")
        if await db.val("select 1 from organisation_members where organisation_id = %(o)s and user_id = %(u)s and status = 'active'", o=org, u=ctx.uid):
            raise conflict("already_member", "You are already in this organisation.")
        if await db.val("select 1 from join_requests where organisation_id = %(o)s and user_id = %(u)s and status = 'open'", o=org, u=ctx.uid):
            raise conflict("already_asked", "You have already asked to join. An Owner will answer.")
        row = await db.insert("join_requests", organisation_id=org, user_id=ctx.uid, message=(body.message or "")[:1000] or None)
    await notify_org(ctx.db, org, "members.invite", "team", f"{ctx.user['display_name']} asked to join {name}", body.message or "", f"/orgs/{org}/team")
    return row


class DecideJoin(In):
    approve: bool
    roles: list[Role] = []


@router.post("/organisations/{org}/join-requests/{rid}")
async def decide_join(org: UUID, rid: UUID, body: DecideJoin, ctx: User):
    await ctx.require(org, "members.invite")
    if body.approve:
        if not body.roles:
            raise invalid("roles", "Choose at least one role.")
        await _may_grant(ctx, org, body.roles)
        await _seat_free(ctx, org, counting_invites=False)
    async with ctx.db.system() as db:
        j = await db.one("update join_requests set status = %(s)s, decided_by = %(u)s, decided_at = now() where id = %(i)s and organisation_id = %(o)s and status = 'open' returning user_id", s="approved" if body.approve else "declined", u=ctx.uid, i=rid, o=org)
        if not j:
            raise not_found("This request")
        if body.approve:
            m = await db.insert("organisation_members", organisation_id=org, user_id=j["user_id"])
            await db.run("insert into member_roles select %(m)s, unnest(%(r)s::text[])", m=m["id"], r=body.roles)
    await ctx.audit("join_request.approved" if body.approve else "join_request.declined", org=org, target=("user", j["user_id"]), changes={"roles": body.roles})
    await notify(ctx.db, j["user_id"], "team", "Your request to join was " + ("approved" if body.approve else "declined"), link=f"/orgs/{org}" if body.approve else None)
    return {"ok": True}


# ---------- Support access and recovery ----------
@router.get("/organisations/{org}/support-access")
async def support_list(org: UUID, ctx: User):
    await ctx.require(org, "org.read")
    return await ctx.db.all("select id, reason, status, starts_at, ends_at, created_at from support_access where organisation_id = %(o)s order by created_at desc limit 20", o=org)


class SupportDecision(In):
    approve: bool


@router.post("/organisations/{org}/support-access/{sid}")
async def support_decide(org: UUID, sid: UUID, body: SupportDecision, ctx: User):
    await ctx.require(org, "support.approve")
    start = datetime.now(UTC)
    row = await ctx.db.one(
        """update support_access set status = %(s)s, approved_by = %(u)s, starts_at = %(a)s, ends_at = %(e)s
           where id = %(i)s and organisation_id = %(o)s and (status = 'requested' or (status = 'approved' and %(s)s = 'ended')) returning staff_id""",
        s="approved" if body.approve else "refused", u=ctx.uid, a=start if body.approve else None, e=start + timedelta(minutes=60) if body.approve else None, i=sid, o=org)
    if not row:
        # Refusing an already approved request ends it early.
        if body.approve or not await ctx.db.run("update support_access set status = 'ended', ends_at = now() where id = %(i)s and organisation_id = %(o)s and status = 'approved'", i=sid, o=org):
            raise not_found("This request")
    await ctx.audit("support_access.approved" if body.approve else "support_access.refused", org=org, target=("support_access", sid))
    return {"ok": True}


class RecoveryIn(In):
    details: Reason


@router.post("/organisations/{org}/recovery", status_code=201)
async def recovery(org: UUID, body: RecoveryIn, ctx: User):
    """A member asks for ownership because every Owner is unreachable. Owners are told and have 14 days to object."""
    await ctx.require(org, "org.read")
    async with ctx.db.system() as db:
        if await db.val("select 1 from admin_cases where organisation_id = %(o)s and kind = 'recovery' and status = 'open'", o=org):
            raise conflict("already_open", "A recovery request is already open.")
        row = await db.insert("admin_cases", kind="recovery", organisation_id=org, user_id=ctx.uid, opened_by=ctx.uid, details=body.details)
    await notify_org(ctx.db, org, "owners.manage", "account", "Someone asked to become an Owner of your organisation", "If this is wrong, contact support within 14 days.", f"/orgs/{org}/team")
    await ctx.audit("recovery.requested", org=org, target=("case", row["id"]))
    return row
