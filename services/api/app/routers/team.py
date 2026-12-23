"""Who may work in the admin panel: invitations, roles, locks, access checks and sign-in rules.

There is one owner. Everybody else comes in by invitation, with roles the owner (or someone the owner trusts with invitations) chose.
"""
import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter
from pydantic import EmailStr, Field, StringConstraints

from .. import files, mail
from ..config import settings
from ..context import Ctx, Public, User, create_account, write_audit
from ..db import Db
from ..errors import ApiError, conflict, forbidden, invalid, not_found
from ..notify import notify, security_mail, tell_owner
from .common import In, Page, Reason, Short, Size

router = APIRouter(prefix="/admin", tags=["staff access"])
join = APIRouter(prefix="/staff-invitations", tags=["joining the team"])
OWNER = "super_admin"
ROLES = "select code, name, description, needs_office from roles where scope = 'staff' and retired_at is null and code = any(%(c)s)"


# ---------- Rules shared by invitations and roles ----------
async def _may_give(ctx: Ctx, codes: list[str], office: UUID | None) -> list[dict[str, Any]]:
    """The owner may give any role but their own. Anyone else may only give roles that hold no more than they hold themselves."""
    codes = sorted(set(codes))
    if OWNER in codes:
        raise conflict("one_owner", "Afrivexis has one owner. Nobody can be invited or appointed to this role.")
    everything = await ctx.staff_can("staff.manage")
    async with ctx.db.system() as db:
        roles = await db.all(ROLES, c=codes)
        if len(roles) != len(codes):
            raise invalid("roles", "Choose staff roles from the list.")
        if office and not await db.val("select 1 from offices where id = %(o)s and status <> 'closed'", o=office):
            raise invalid("office_id", "Choose an office that is not closed.")
        if any(r["needs_office"] for r in roles) and not office:
            raise invalid("office_id", f"“{next(r['name'] for r in roles if r['needs_office'])}” works for one office. Choose it.")
        if not everything:
            too_much = await db.val("""select string_agg(distinct x.name, ', ') from role_permissions rp join roles x on x.code = rp.role_code where rp.role_code = any(%(c)s)
                and (rp.permission_code = 'staff.invite' or not app.staff_can(rp.permission_code))""", c=codes)
            if too_much:
                raise forbidden(f"Only the owner can give this role: {too_much}.")
    return roles


async def _give(db: Db, uid: UUID, roles: list[str], office: UUID | None, by: UUID | None, title: str | None = None, manager: UUID | None = None) -> None:
    await db.run("update users set account_kind = 'staff' where id = %(u)s", u=uid)
    for role in roles:
        await db.run("insert into staff_roles (user_id, role_code, office_id, granted_by) values (%(u)s, %(r)s, %(o)s, %(b)s) on conflict do nothing", u=uid, r=role, o=office, b=by)
    await db.run("""insert into staff_profiles (user_id, job_title, office_id, manager_id, started_on) select %(u)s, coalesce(%(t)s, name), %(o)s, %(m)s, current_date from roles where code = %(r)s
        on conflict (user_id) do update set status = 'active', locked_at = null, locked_by = null, lock_reason = null, job_title = excluded.job_title, office_id = excluded.office_id, manager_id = excluded.manager_id where staff_profiles.status = 'left'""", u=uid, t=title, o=office, m=manager, r=roles[0])


async def _colleague(db: Db, uid: UUID) -> dict[str, Any]:
    u = await db.one("select id, display_name, email, exists (select 1 from staff_roles where user_id = users.id and role_code = 'super_admin' and ended_at is null) as owner from users where id = %(u)s and account_kind = 'staff' and status = 'active'", u=uid)
    if not u:
        raise not_found("This staff member")
    return u


# ---------- Invitations ----------
class InviteIn(In):
    email: EmailStr
    display_name: Short
    job_title: Short
    roles: Annotated[list[Short], Field(min_length=1, max_length=6)]
    office_id: UUID | None = None
    manager_id: UUID | None = None
    message: Annotated[str, StringConstraints(strip_whitespace=True, max_length=600)] | None = None


INVITATIONS = """select i.id, i.email, i.display_name, i.job_title, i.role_codes, i.message, case when i.status = 'open' and i.expires_at < now() then 'expired' else i.status end as status, i.expires_at, i.sent_at, i.sent_count, i.created_at, i.answered_at, o.name as office, p.display_name as invited_by,
    (select array_agg(name order by sort) from roles where code = any(i.role_codes)) as roles from staff_invitations i left join offices o on o.id = i.office_id join users p on p.id = i.invited_by"""


@router.get("/staff-invitations")
async def invitations(ctx: User):
    await ctx.require_staff("staff.manage", "staff.invite")
    async with ctx.db.system() as db:
        rows = await db.all(f"select * from ({INVITATIONS}) x order by (status = 'open') desc, created_at desc limit 200")  # noqa: S608
        return {"items": rows, "no_ceo": not await db.val("select 1 from staff_roles where role_code = 'chief_executive' and ended_at is null union all select 1 from staff_invitations where 'chief_executive' = any(role_codes) and status = 'open' and expires_at > now()"),
                "email_connected": bool(settings().resend_api_key)}


async def _send(ctx: Ctx, inv: dict[str, Any], token: str) -> str | None:
    """Emails the link. Only while no email service is connected does the inviter see the link, to pass it on in person."""
    roles = await ctx.db.val("select string_agg(name, ', ' order by sort) from roles where code = any(%(c)s)", c=inv["role_codes"])
    office = await ctx.db.val("select name from offices where id = %(o)s", o=inv["office_id"]) if inv["office_id"] else None
    link = mail.admin(f"/join/{token}")
    await mail.send_template(ctx.db, "staff_invitation", inv["email"], {
        "inviter": ctx.user["display_name"], "name": inv["display_name"], "job": inv["job_title"], "roles": roles, "office": office or "for every office", "message": f"\n{inv['message']}\n" if inv["message"] else "",
        "expires": f"{inv['expires_at']:%d %B %Y}"}, link=link, stream="security")
    return None if settings().resend_api_key else link


@router.post("/staff-invitations", status_code=201)
async def invite(body: InviteIn, ctx: User):
    await ctx.require_staff("staff.manage", "staff.invite")
    ctx.require_recent_sign_in()
    await ctx.limit("staff_invite", 40, 3600)
    await _may_give(ctx, body.roles, body.office_id)
    email = body.email.lower()
    async with ctx.db.system() as db:
        domains = (await db.val("select value from system_settings where key = 'staff_security'"))["email_domains"]
        if domains and email.split("@")[1] not in domains:
            raise invalid("email", "Staff use a work address: " + ", ".join(f"@{d}" for d in domains) + ".")
        u = await db.one("select id, account_kind, status from users where lower(email) = %(e)s", e=email)
        if u and u["status"] != "active":
            raise conflict("not_active", "This account is suspended or closed.")
        if u and u["account_kind"] == "staff":
            raise conflict("already_staff", "This person is on the team already. Give them a role in the staff list.")
        if u and await db.val("select 1 from organisation_members where user_id = %(u)s and status = 'active'", u=u["id"]):
            raise conflict("belongs_to_organisation", "This person belongs to a customer organisation. Staff work from a separate account, so nobody is on both sides.")
        await db.run("update staff_invitations set status = 'expired' where lower(email) = %(e)s and status = 'open' and expires_at < now()", e=email)
        if await db.val("select 1 from staff_invitations where lower(email) = %(e)s and status = 'open'", e=email):
            raise conflict("already_invited", "This person has an open invitation. Send it again or cancel it.")
        if body.manager_id:
            await _colleague(db, body.manager_id)
        token = secrets.token_urlsafe(32)
        row = await db.insert("staff_invitations", "*", **body.model_dump(exclude={"roles", "email"}), email=email, role_codes=sorted(set(body.roles)), token_hash=hashlib.sha256(token.encode()).hexdigest(), invited_by=ctx.uid)
    link = await _send(ctx, row, token)
    await ctx.audit("staff.invited", target=("staff_invitation", row["id"]), changes={"roles": row["role_codes"], "office": body.office_id})
    await tell_owner(ctx.db, f"{ctx.user['display_name']} invited {body.display_name} to the team", f"As {body.job_title}.", skip=ctx.uid)
    return {"id": row["id"], "expires_at": row["expires_at"], "link": link}


@router.post("/staff-invitations/{iid}/send")
async def send_again(iid: UUID, ctx: User):
    """A new link, with seven new days. The old link stops working."""
    await ctx.require_staff("staff.manage", "staff.invite")
    ctx.require_recent_sign_in()
    await ctx.limit("staff_invite", 40, 3600)
    async with ctx.db.system() as db:
        i = await db.one("select * from staff_invitations where id = %(i)s and status in ('open','expired') for update", i=iid)
        if not i:
            raise not_found("This invitation")
        await _may_give(ctx, i["role_codes"], i["office_id"])
        token = secrets.token_urlsafe(32)
        i = await db.update("staff_invitations", {"id": iid}, {"token_hash": hashlib.sha256(token.encode()).hexdigest(), "status": "open", "expires_at": datetime.now(UTC) + timedelta(days=7), "sent_at": datetime.now(UTC), "sent_count": i["sent_count"] + 1, "invited_by": ctx.uid})
    assert i
    link = await _send(ctx, i, token)
    await ctx.audit("staff.invitation_sent_again", target=("staff_invitation", iid))
    return {"id": iid, "expires_at": i["expires_at"], "link": link}


@router.post("/staff-invitations/{iid}/cancel")
async def cancel(iid: UUID, ctx: User):
    await ctx.require_staff("staff.manage", "staff.invite")
    async with ctx.db.system() as db:
        if not await db.run("update staff_invitations set status = 'cancelled', answered_at = now() where id = %(i)s and status = 'open'", i=iid):
            raise not_found("This invitation")
    await ctx.audit("staff.invitation_cancelled", target=("staff_invitation", iid))
    return {"ok": True}


# ---------- The invited person ----------
async def _open(ctx: Ctx, token: str, lock: bool = False) -> dict[str, Any]:
    await ctx.limit("staff_join", 30, 3600)
    async with ctx.db.system() as db:
        i = await db.one(f"select * from staff_invitations where token_hash = %(h)s and status = 'open' and expires_at > now() {'for update' if lock else ''}", h=hashlib.sha256(token.encode()).hexdigest())  # noqa: S608
        # An invitation is only as good as the person who sent it: it dies when they leave.
        if i and not await db.val("""select 1 from staff_roles s join users u on u.id = s.user_id and u.status = 'active' join role_permissions rp on rp.role_code = s.role_code and rp.permission_code in ('staff.manage','staff.invite')
                left join staff_profiles p on p.user_id = u.id where s.user_id = %(u)s and s.ended_at is null and p.locked_at is null""", u=i["invited_by"]):
            i = None
    if not i:
        raise ApiError(404, "invitation_over", "This invitation was used, cancelled or is older than 7 days. Ask the person who invited you for a new one.")
    return i


@join.get("/{token}")
async def see_invitation(token: str, ctx: Public):
    i = await _open(ctx, token)
    async with ctx.db.system() as db:
        return {"email": i["email"], "display_name": i["display_name"], "job_title": i["job_title"], "message": i["message"], "expires_at": i["expires_at"], "roles": await db.all(ROLES, c=i["role_codes"]),
                "office": await db.val("select name from offices where id = %(o)s", o=i["office_id"]) if i["office_id"] else None, "invited_by": await db.val("select display_name from users where id = %(u)s", u=i["invited_by"]),
                "has_account": bool(await db.val("select 1 from auth.users where lower(email) = %(e)s", e=i["email"])), "signed_in_as_them": bool(ctx.maybe_user and ctx.maybe_user["email"].lower() == i["email"])}


class JoinIn(In):
    display_name: Short | None = None
    password: Annotated[str, StringConstraints(min_length=12, max_length=72)] | None = None
    adult: bool = False
    accept_terms: bool = False
    keep_private: bool  # confidentiality, POPIA section 20


@join.post("/{token}/accept")
async def accept(token: str, body: JoinIn, ctx: Public):
    if not body.keep_private:
        raise invalid("keep_private", "Please agree to keep members’ information confidential.")
    i = await _open(ctx, token, lock=True)
    made = None
    async with ctx.db.system() as db:
        if await db.val("select 1 from auth.users where lower(email) = %(e)s", e=i["email"]):
            if not ctx.maybe_user or ctx.maybe_user["email"].lower() != i["email"]:
                raise ApiError(401, "sign_in_as_them", f"You have an account already. Sign in as {i['email']} first, then open the link again.")
            uid = ctx.uid
            if ctx.user["status"] != "active" or await db.val("select 1 from organisation_members where user_id = %(u)s and status = 'active'", u=uid):
                raise conflict("belongs_to_organisation", "This account belongs to a customer organisation or is not active. Ask for an invitation to another email address.")
        else:
            if not body.password:
                raise invalid("password", "Choose a password of at least 12 characters.")
            if not (body.adult and body.accept_terms):
                raise invalid("accept_terms", "Please confirm your age and accept the terms and privacy notice.")
            name = body.display_name or i["display_name"]
            made = await files.make_sign_in(i["email"], body.password, name)
            uid = UUID(str(made))
        try:
            if made:
                await create_account(db, uid, i["email"], name, None, False, await db.val("select value from system_settings where key = 'legal_versions'"))
            await _give(db, uid, i["role_codes"], i["office_id"], i["invited_by"], i["job_title"], i["manager_id"])
            await db.run("insert into user_consents (user_id, document, version, granted) values (%(u)s, 'staff_confidentiality', '1', true)", u=uid)
            await db.run("update staff_invitations set status = 'accepted', accepted_by = %(u)s, answered_at = now() where id = %(i)s", u=uid, i=i["id"])
            await write_audit(db, {"id": uid, "account_kind": "staff"}, None, "staff.joined", target=("staff_invitation", i["id"]), changes={"roles": i["role_codes"], "office": i["office_id"], "invited_by": i["invited_by"]}, request_id=ctx.request_id)
        except Exception:
            if made:  # leave no half-made account behind
                await files.delete_sign_in(made)
            raise
    await notify(ctx.db, i["invited_by"], "team", f"{i['display_name']} joined the team", f"As {i['job_title']}. They must set up two-step sign-in before anything opens.", "/admin/workforce")
    await tell_owner(ctx.db, f"{i['display_name']} joined the team", f"As {i['job_title']}.", skip=i["invited_by"])
    return {"ok": True, "email": i["email"], "new_account": bool(made)}


@join.post("/{token}/decline")
async def decline(token: str, ctx: Public):
    i = await _open(ctx, token, lock=True)
    async with ctx.db.system() as db:
        await db.run("update staff_invitations set status = 'declined', answered_at = now() where id = %(i)s", i=i["id"])
        await write_audit(db, None, None, "staff.invitation_declined", target=("staff_invitation", i["id"]))
    await notify(ctx.db, i["invited_by"], "team", f"{i['display_name']} declined the invitation", "", "/admin/workforce")
    return {"ok": True}


# ---------- Roles people hold ----------
class GrantIn(In):
    user_id: UUID
    role: Short
    office_id: UUID | None = None
    reason: Reason


@router.post("/staff-roles", status_code=201)
async def grant(body: GrantIn, ctx: User):
    """Only for people who are on the team already. New people are invited."""
    await ctx.require_staff("staff.manage")
    ctx.require_recent_sign_in()
    await _may_give(ctx, [body.role], body.office_id)
    async with ctx.db.system() as db:
        u = await _colleague(db, body.user_id)
        if u["owner"]:
            raise conflict("one_owner", "The owner holds every permission already.")
        if await db.val("select 1 from staff_roles where user_id = %(u)s and role_code = %(r)s and office_id is not distinct from %(o)s and ended_at is null", u=u["id"], r=body.role, o=body.office_id):
            raise conflict("already_has_role", "This person already has this role.")
        await _give(db, u["id"], [body.role], body.office_id, ctx.uid)
    await ctx.audit("staff.role_granted", target=("user", u["id"]), changes={"role": body.role, "office": body.office_id}, reason=body.reason)
    await security_mail(ctx.db, u["id"], "You have a new role at Afrivexis", "It works from now on. Your other roles stay as they are.", "/admin")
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
        if r["role_code"] == OWNER:
            raise conflict("one_owner", "Afrivexis always has its owner. Ownership is handed over on the server, see the admin guide.")
        await db.run("update staff_roles set ended_at = now() where id = %(r)s", r=rid)
        last = not await db.val("select 1 from staff_roles where user_id = %(u)s and ended_at is null", u=r["user_id"])
        if last:
            await db.run("update users set account_kind = 'customer' where id = %(u)s", u=r["user_id"])
            await db.run("update staff_profiles set status = 'left' where user_id = %(u)s", u=r["user_id"])
            await db.run("update staff_tasks set assigned_to = null where assigned_to = %(u)s and status in ('open','in_progress')", u=r["user_id"])
            await db.run("update support_tickets set assigned_to = null where assigned_to = %(u)s and status in ('open','waiting')", u=r["user_id"])
            await db.run("update staff_invitations set status = 'cancelled' where invited_by = %(u)s and status = 'open'", u=r["user_id"])
            await db.run("delete from auth.sessions where user_id = %(u)s", u=r["user_id"])
    await ctx.audit("staff.role_ended", target=("user", r["user_id"]), changes={"role": r["role_code"]}, reason=body.reason)
    return {"ok": True, "left_the_team": last}


@router.get("/access-review")
async def access_review(ctx: User):
    """Every role that has to be looked at again. Access nobody checks is access nobody notices."""
    await ctx.require_staff("staff.manage", "audit.read")
    async with ctx.db.system() as db:
        days = (await db.val("select value from system_settings where key = 'staff_security'"))["review_days"]
        return {"review_days": days, "items": await db.all("""select s.id, s.user_id, u.display_name, u.last_seen_at, x.name as role, o.name as office, s.created_at, s.reviewed_at, b.display_name as granted_by,
            coalesce(s.reviewed_at, s.created_at) + make_interval(days => %(d)s) as due_at, coalesce(s.reviewed_at, s.created_at) < now() - make_interval(days => %(d)s) as due
            from staff_roles s join users u on u.id = s.user_id join roles x on x.code = s.role_code left join offices o on o.id = s.office_id left join users b on b.id = s.granted_by where s.ended_at is null and s.role_code <> 'super_admin' order by due_at, u.display_name""", d=days)}


@router.post("/staff-roles/{rid}/keep")
async def keep_role(rid: UUID, ctx: User):
    await ctx.require_staff("staff.manage")
    async with ctx.db.system() as db:
        r = await db.one("update staff_roles set reviewed_at = now(), reviewed_by = %(u)s where id = %(r)s and ended_at is null returning user_id, role_code", r=rid, u=ctx.uid)
    if not r:
        raise not_found("This role")
    await ctx.audit("staff.role_checked", target=("user", r["user_id"]), changes={"role": r["role_code"]})
    return {"ok": True}


# ---------- What each role opens ----------
@router.get("/roles")
async def roles(ctx: User):
    await ctx.require_staff("workforce.read")
    db = ctx.db
    return {"areas": await db.all("select * from access_areas order by sort"), "permissions": await db.all("select code, description, area, regional, owner_only from permissions where scope = 'staff' order by area, description"),
            "roles": await db.all("""select r.code, r.name, r.description, r.built_in, r.needs_office, r.code = 'super_admin' as owner, (select coalesce(array_agg(permission_code order by permission_code), '{}') from role_permissions where role_code = r.code) as permissions
                from roles r where r.scope = 'staff' and r.retired_at is null order by r.sort, r.name"""), "can_edit": await ctx.staff_can("roles.manage")}


class RoleIn(In):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=60)]
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=200)]
    needs_office: bool = False
    permissions: Annotated[list[Short], Field(min_length=1, max_length=80)]
    reason: Reason


async def _set_role(ctx: Ctx, code: str, body: RoleIn) -> list[str]:
    async with ctx.db.system() as db:
        known = {p["code"]: p for p in await db.all("select code, description, regional, owner_only from permissions where scope = 'staff'")}
        want = set(body.permissions)
        if want - known.keys():
            raise invalid("permissions", "Choose from the list.")
        if closed := [known[p]["description"] for p in want if known[p]["owner_only"]]:
            raise forbidden(f"This stays with the owner: {', '.join(closed)}.")
        if await db.val("select 1 from roles where scope = 'staff' and retired_at is null and lower(name) = lower(%(n)s) and code <> %(c)s", n=body.name, c=code):
            raise invalid("name", "Another role has this name.")
        had = {r["permission_code"] for r in await db.all("select permission_code from role_permissions where role_code = %(c)s", c=code)}
        await db.run("delete from role_permissions where role_code = %(c)s and permission_code = any(%(p)s)", c=code, p=sorted(had - want))
        for p in sorted(want - had):
            await db.run("insert into role_permissions (role_code, permission_code) values (%(c)s, %(p)s)", c=code, p=p)
    await ctx.audit("staff.role_changed", target=("role", code), changes={"name": body.name, "added": sorted(want - had), "removed": sorted(had - want)}, reason=body.reason)
    return [known[p]["description"] for p in sorted(want) if body.needs_office and not known[p]["regional"]]


@router.post("/roles", status_code=201)
async def add_role(body: RoleIn, ctx: User):
    await ctx.require_staff("roles.manage")
    ctx.require_recent_sign_in()
    code = f"custom_{secrets.token_hex(4)}"
    async with ctx.db.system() as db:
        await db.insert("roles", "code", code=code, scope="staff", name=body.name, description=body.description, needs_office=body.needs_office, built_in=False, sort=90)
    return {"code": code, "no_effect_in_an_office": await _set_role(ctx, code, body)}


@router.put("/roles/{code}")
async def edit_role(code: str, body: RoleIn, ctx: User):
    await ctx.require_staff("roles.manage")
    ctx.require_recent_sign_in()
    if code == OWNER:
        raise conflict("one_owner", "The owner’s role can’t be changed.")
    async with ctx.db.system() as db:
        if not await db.run("update roles set name = %(n)s, description = %(d)s, needs_office = %(o)s where code = %(c)s and scope = 'staff' and retired_at is null", n=body.name, d=body.description, o=body.needs_office, c=code):
            raise not_found("This role")
        if body.needs_office and await db.val("select 1 from staff_roles where role_code = %(c)s and ended_at is null and office_id is null", c=code):
            raise conflict("used_without_office", "Someone holds this role for every office. End that role first.")
    return {"code": code, "no_effect_in_an_office": await _set_role(ctx, code, body)}


@router.post("/roles/{code}/retire")
async def retire_role(code: str, body: EndIn, ctx: User):
    await ctx.require_staff("roles.manage")
    ctx.require_recent_sign_in()
    async with ctx.db.system() as db:
        if await db.val("select 1 from staff_roles where role_code = %(c)s and ended_at is null union all select 1 from staff_invitations where %(c)s = any(role_codes) and status = 'open'", c=code):
            raise conflict("role_in_use", "Someone holds this role or is invited to it.")
        if not await db.run("update roles set retired_at = now() where code = %(c)s and scope = 'staff' and not built_in and retired_at is null", c=code):
            raise not_found("A role you made")
    await ctx.audit("staff.role_retired", target=("role", code), reason=body.reason)
    return {"ok": True}


# ---------- Sign-in security of the team ----------
@router.get("/security")
async def security(ctx: User):
    await ctx.require_staff("security.read")
    async with ctx.db.system() as db:
        return {"rules": await db.val("select value from system_settings where key = 'staff_security'"), "can_change": await ctx.staff_can("security.manage"), "can_lock": await ctx.staff_can("staff.lock"), "can_reset": await ctx.staff_can("staff.manage"),
                "people": await db.all("""select u.id, u.display_name, s.job_title, o.name as office, u.last_seen_at, s.locked_at, s.lock_reason, coalesce(s.status, 'active') as status, x.owner,
                    (select count(*) from auth.mfa_factors f where f.user_id = u.id and f.status = 'verified') as steps, (select count(*) from auth.sessions e where e.user_id = u.id) as devices,
                    case when x.owner then (select count(*) from recovery_codes c where c.user_id = u.id and c.used_at is null) end as recovery_codes
                    from users u left join staff_profiles s on s.user_id = u.id left join offices o on o.id = s.office_id cross join lateral (select exists (select 1 from staff_roles r where r.user_id = u.id and r.role_code = 'super_admin' and r.ended_at is null) as owner) x
                    where u.account_kind = 'staff' and u.status = 'active' order by x.owner desc, u.display_name"""),
                "refused": await db.all("""select a.actor_id, p.display_name, count(*) as times, max(a.created_at) as last_at, array_agg(distinct a.action) as actions from audit_logs a left join users p on p.id = a.actor_id
                    where a.result <> 'ok' and a.created_at > now() - interval '30 days' and a.actor_kind = 'staff' group by a.actor_id, p.display_name order by times desc limit 20""")}


class RulesIn(In):
    session_hours: Annotated[int, Field(ge=1, le=24)]
    idle_minutes: Annotated[int, Field(ge=5, le=60)]
    review_days: Annotated[int, Field(ge=30, le=365)]
    email_domains: Annotated[list[Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, pattern=r"^([A-Za-z0-9-]+\.)+[A-Za-z]{2,}$")]], Field(max_length=10)] = []


@router.put("/security")
async def set_rules(body: RulesIn, ctx: User):
    await ctx.require_staff("security.manage")
    ctx.require_recent_sign_in()
    async with ctx.db.system() as db:
        await db.run("update system_settings set value = %(v)s, updated_by = %(u)s, updated_at = now() where key = 'staff_security'", v=body.model_dump(), u=ctx.uid)
    await ctx.audit("staff.sign_in_rules", target=("setting", "staff_security"), changes=body.model_dump())
    return {"ok": True}


@router.post("/staff/{uid}/lock")
async def lock(uid: UUID, body: EndIn, ctx: User):
    """Closes every staff tool for this person at once and signs them out everywhere. Their roles stay, so unlocking is quick."""
    await ctx.require_staff("staff.lock")
    ctx.require_recent_sign_in()
    async with ctx.db.system() as db:
        u = await _colleague(db, uid)
        if u["owner"] or uid == ctx.uid:
            raise forbidden("The owner and your own account can’t be locked here.")
        await db.run("""insert into staff_profiles (user_id, job_title, locked_at, locked_by, lock_reason) values (%(u)s, 'Staff', now(), %(b)s, %(r)s)
            on conflict (user_id) do update set locked_at = now(), locked_by = excluded.locked_by, lock_reason = excluded.lock_reason""", u=uid, b=ctx.uid, r=body.reason)
        await db.run("delete from auth.sessions where user_id = %(u)s", u=uid)
    await ctx.audit("staff.locked", target=("user", uid), reason=body.reason)
    await tell_owner(ctx.db, f"{ctx.user['display_name']} locked the account of {u['display_name']}", body.reason, "/admin/security", skip=ctx.uid)
    return {"ok": True}


@router.post("/staff/{uid}/unlock")
async def unlock(uid: UUID, body: EndIn, ctx: User):
    await ctx.require_staff("staff.manage")
    ctx.require_recent_sign_in()
    async with ctx.db.system() as db:
        await _colleague(db, uid)
        if not await db.run("update staff_profiles set locked_at = null, locked_by = null, lock_reason = null where user_id = %(u)s and locked_at is not null", u=uid):
            raise conflict("not_locked", "This account is not locked.")
    await ctx.audit("staff.unlocked", target=("user", uid), reason=body.reason)
    return {"ok": True}


@router.post("/staff/{uid}/reset-two-step")
async def reset_two_step(uid: UUID, body: EndIn, ctx: User):
    """For a colleague who lost their phone. Speak to them first. They set up a new authenticator at the next sign-in."""
    await ctx.require_staff("staff.manage")
    ctx.require_recent_sign_in()
    async with ctx.db.system() as db:
        await _colleague(db, uid)
        if uid == ctx.uid:
            raise forbidden("Use one of your recovery codes for your own account.")
        await db.run("delete from auth.mfa_factors where user_id = %(u)s", u=uid)
        await db.run("delete from auth.sessions where user_id = %(u)s", u=uid)
        await db.run("delete from recovery_codes where user_id = %(u)s", u=uid)
    await ctx.audit("staff.two_step_reset", target=("user", uid), reason=body.reason)
    await security_mail(ctx.db, uid, "Your two-step sign-in was reset", "Sign in with your password and set up a new authenticator. If you did not ask for this, tell the owner of Afrivexis at once.")
    return {"ok": True}


# ---------- Who did what ----------
@router.get("/staff/{uid}/activity")
async def activity(uid: UUID, ctx: User, page: Page = 1, size: Size = 50):
    await ctx.require_staff("audit.read")
    return await ctx.db.page("select id, action, target_type, target_id, reason, result, created_at, count(*) over() as total_ from audit_logs where actor_id = %(u)s order by id desc", page, size, u=uid)
