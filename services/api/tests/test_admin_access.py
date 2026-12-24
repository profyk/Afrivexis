"""One owner, invitations only, and no way into anything outside a person's own role and region."""
import ast
import re
import uuid
from pathlib import Path

import psycopg
import pytest

from app import files
from app.db import transaction
from app.main import app

from .conftest import Person, listing, organisation, sign_up, signed_in, sql, staff
from .test_staff import make_office


def link(r: dict) -> str:
    return r["link"].rsplit("/", 1)[1]


@pytest.fixture
def sign_ins(monkeypatch):
    """Stands in for the Supabase sign-in service."""
    async def make(email: str, password: str, name: str) -> str:
        p = await sign_up(name)
        await sql("update auth.users set email = %(e)s where id = %(i)s returning id", e=email, i=p.id)
        return p.id
    monkeypatch.setattr(files, "make_sign_in", make)


async def invite(boss: Person, email: str = "", role: str = "chief_executive", ok: int | None = 201, **kw):
    body = {"email": email or f"{uuid.uuid4().hex[:8]}@example.com", "display_name": "New Colleague", "job_title": "CEO", "roles": [role], **kw}
    r = await boss.call("POST", "/admin/staff-invitations", body)
    assert ok is None or r.status_code == ok, r.text
    return r.json()


JOIN = {"password": "a long enough pass phrase", "adult": True, "accept_terms": True, "keep_private": True}


# ---------- Every address ----------
PATHS = {(m.upper(), p): op["operationId"] for p, ops in app.openapi()["paths"].items() for m, op in ops.items() if re.match(r"/api/v1/(admin|desk|research)(/|$)", p)}
ROUTES = sorted(PATHS)


def asks_for_a_role(operation: str) -> bool:
    """Whether the code behind an address, or a helper it calls in the same file, checks the role."""
    for f in Path("app/routers").glob("*.py"):
        tree = {n.name: n for n in ast.walk(ast.parse(f.read_text())) if isinstance(n, (ast.AsyncFunctionDef, ast.FunctionDef))}
        for name, node in tree.items():
            if operation.startswith(f"{name}_api_v1_") and any(isinstance(d, ast.Call) for d in node.decorator_list):
                called = {c.func.id for c in ast.walk(node) if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)}
                if any("require_staff" in ast.unparse(tree[n]) for n in called | {name} if n in tree):
                    return True
    return False


def test_there_are_staff_routes():
    assert len(ROUTES) > 120


@pytest.mark.parametrize("method,address", ROUTES, ids=[f"{m} {p}" for m, p in ROUTES])
async def test_every_staff_address_refuses_staff_without_the_role(method, address, nobody):
    """A colleague with a role that opens nothing gets "not allowed" or "not found" from every staff address, also when the request is filled in properly."""
    path = re.sub(r"\{(\w+)\}", lambda m: {"code": "ZA", "slug": "terms", "key": "home.title", "what": "mentors", "status": "ended"}.get(m[1], str(uuid.uuid4())), address)
    r = await nobody.call(method, path, {} if method != "GET" else None)
    if r.status_code == 422:  # the form is checked before the role: then the code itself must ask for the role
        assert asks_for_a_role(PATHS[method, address]), f"{method} {address} never asks for a role"
    else:
        assert r.status_code in (403, 404, 409), f"{method} {address}: {r.status_code} {r.text[:200]}"


@pytest.fixture(scope="module")
async def nobody():
    async with transaction() as db:
        await db.run("insert into roles (code, scope, name, description, built_in) values ('custom_nothing', 'staff', 'Nothing', 'Opens nothing', false) on conflict do nothing")
    return await staff("custom_nothing")


# ---------- One owner ----------
async def test_there_is_one_owner_and_nobody_can_be_given_that_role():
    boss = await staff("super_admin")
    other = await staff("support")
    assert (await invite(boss, role="super_admin", ok=409))["error"]["code"] == "one_owner"
    assert (await boss.call("POST", "/admin/staff-roles", {"user_id": other.id, "role": "super_admin", "reason": "Please promote"})).status_code == 409
    with pytest.raises(psycopg.Error):
        await sql("insert into staff_roles (user_id, role_code) values (%(u)s, 'super_admin') returning id", u=other.id)
    mine = (await sql("select id from staff_roles where user_id = %(u)s and ended_at is null", u=boss.id))[0]["id"]
    assert (await boss.call("POST", f"/admin/staff-roles/{mine}/end", {"reason": "Leaving now"})).status_code == 409


async def test_the_owner_holds_every_permission_also_new_ones():
    async with transaction() as db:
        await db.run("insert into permissions (code, scope, description) values ('test.later', 'staff', 'Added later')")
        try:
            assert not await db.all("select code from permissions p where scope = 'staff' and not exists (select 1 from role_permissions where role_code = 'super_admin' and permission_code = p.code)")
        finally:
            await db.run("set local session_replication_role = replica")
            await db.run("delete from role_permissions where permission_code = 'test.later'")
            await db.run("delete from permissions where code = 'test.later'")
    for q in ("delete from role_permissions where role_code = 'super_admin' returning 1", "insert into role_permissions values ('support', 'staff.manage') returning 1"):
        with pytest.raises(psycopg.Error):
            await sql(q)


# ---------- Invitations ----------
async def test_ceo_joins_by_invitation_and_must_set_up_two_steps(sign_ins, anon):
    boss = await staff("super_admin")
    assert (await boss.get("/admin/staff-invitations"))["no_ceo"] in (True, False)
    email = f"ceo-{uuid.uuid4().hex[:6]}@example.com"
    made = await invite(boss, email)
    token = link(made)
    mail = (await sql("select subject, body_text, link from email_outbox where to_email = %(e)s", e=email))[0]
    assert "Chief Executive" in mail["body_text"] and token in mail["link"]
    seen = await anon.get(f"/staff-invitations/{token}")
    assert seen["job_title"] == "CEO" and not seen["has_account"]
    assert (await anon.call("POST", f"/staff-invitations/{token}/accept", {**JOIN, "password": "short"})).status_code == 422
    assert (await anon.call("POST", f"/staff-invitations/{token}/accept", {**JOIN, "keep_private": False})).status_code == 422
    await anon.post(f"/staff-invitations/{token}/accept", JOIN)
    assert (await anon.call("GET", f"/staff-invitations/{token}")).status_code == 404  # works once
    uid = str((await sql("select id from users where email = %(e)s", e=email))[0]["id"])
    first, full = Person(uid, email), Person(uid, email, aal="aal2")
    me = await first.get("/me")
    assert me["staff"]["two_step_needed"] and not me["staff"]["active"]
    assert (await first.call("GET", "/admin/dashboard")).json()["error"]["code"] == "two_step_required"
    await full.get("/admin/finance")
    assert (await full.call("GET", "/admin/flags")).status_code == 403
    assert (await full.call("POST", "/admin/staff-invitations", {"email": "x@example.com", "display_name": "X", "job_title": "Y", "roles": ["auditor"]})).status_code == 403


async def test_invitation_to_an_existing_account_needs_that_account(anon):
    boss, person, other = await staff("super_admin"), await sign_up(), await sign_up()
    await person.get("/me"), await other.get("/me")
    token = link(await invite(boss, person.email, "support"))
    assert (await anon.call("POST", f"/staff-invitations/{token}/accept", JOIN)).json()["error"]["code"] == "sign_in_as_them"
    assert (await other.call("POST", f"/staff-invitations/{token}/accept", JOIN)).status_code == 401
    await person.post(f"/staff-invitations/{token}/accept", {"keep_private": True})
    assert (await person.get("/me"))["staff"]["roles"][0]["role_code"] == "support"


async def test_invitations_stop_when_cancelled_replaced_old_or_the_sender_left(anon):
    boss = await staff("super_admin")
    one = await invite(boss)
    await boss.post(f"/admin/staff-invitations/{one['id']}/cancel")
    two = await invite(boss)
    again = await boss.post(f"/admin/staff-invitations/{two['id']}/send")
    three = await invite(boss)
    await sql("update staff_invitations set expires_at = now() - interval '1 minute' where id = %(i)s returning id", i=three["id"])
    for old in (one, two, three):
        assert (await anon.call("GET", f"/staff-invitations/{link(old)}")).status_code == 404
    await anon.get(f"/staff-invitations/{link(again)}")
    await staff("super_admin")  # someone else is the owner now
    assert (await anon.call("GET", f"/staff-invitations/{link(again)}")).status_code == 404


async def test_customers_and_colleagues_are_not_invited():
    boss, member, colleague = await staff("super_admin"), await sign_up(), await staff("support")
    await organisation(member)
    assert (await invite(boss, member.email, ok=409))["error"]["code"] == "belongs_to_organisation"
    assert (await invite(boss, colleague.email, ok=409))["error"]["code"] == "already_staff"
    assert (await invite(boss, role="country_manager", ok=422))["error"]["fields"]["office_id"]


async def test_someone_trusted_with_invitations_can_only_pass_on_what_they_hold():
    boss = await staff("super_admin")
    base = next(r for r in (await boss.get("/admin/roles"))["roles"] if r["code"] == "chief_executive")
    body = {"name": base["name"], "description": base["description"], "reason": "The CEO may invite now"}
    ceo = await staff("chief_executive")
    try:
        await boss.put("/admin/roles/chief_executive", {**body, "permissions": [*base["permissions"], "staff.invite"]})
        await invite(ceo, role="finance_manager")
        for closed in ("support", "chief_executive", "moderator"):
            await invite(ceo, role=closed, ok=403)
        assert (await ceo.call("POST", "/admin/staff-roles", {"user_id": ceo.id, "role": "support", "reason": "More for me"})).status_code == 403
    finally:
        await boss.put("/admin/roles/chief_executive", {**body, "permissions": base["permissions"]})


async def test_work_addresses_only():
    boss = await staff("super_admin")
    rules = (await boss.get("/admin/security"))["rules"]
    await boss.put("/admin/security", {**rules, "email_domains": ["afrivexis.example"]})
    await invite(boss, "someone@gmail.example", ok=422)
    await invite(boss, f"{uuid.uuid4().hex[:6]}@afrivexis.example")
    await boss.put("/admin/security", {**rules, "email_domains": []})


# ---------- Roles ----------
async def test_owner_makes_and_retires_a_role():
    boss, p = await staff("super_admin"), await staff("auditor")
    body = {"name": f"Night team {uuid.uuid4().hex[:4]}", "description": "Answers at night", "permissions": ["tickets.handle"], "reason": "New shift"}
    assert (await boss.call("POST", "/admin/roles", {**body, "permissions": ["staff.manage"]})).status_code == 403
    code = (await boss.post("/admin/roles", body))["code"]
    assert (await p.call("GET", "/desk/support")).status_code == 403
    await boss.post("/admin/staff-roles", {"user_id": p.id, "role": code, "reason": "Joins the night team"})
    await p.get("/desk/support")
    assert (await boss.call("POST", f"/admin/roles/{code}/retire", {"reason": "No longer needed"})).status_code == 409
    rid = (await sql("select id from staff_roles where user_id = %(u)s and role_code = %(c)s", u=p.id, c=code))[0]["id"]
    await boss.post(f"/admin/staff-roles/{rid}/end", {"reason": "Night team ends"})
    await boss.post(f"/admin/roles/{code}/retire", {"reason": "No longer needed"})
    assert (await p.call("GET", "/desk/support")).status_code == 403
    assert (await boss.call("PUT", "/admin/roles/super_admin", body)).status_code == 409


# ---------- Money, people and regions stay apart ----------
async def test_support_never_sees_money_and_finance_never_sees_people():
    helper, money, owner = await staff("support"), await staff("finance_manager"), await sign_up()
    org = await organisation(owner)
    assert "plan" not in await helper.get(f"/admin/organisations/{org}")
    assert "plan" in await money.get(f"/admin/organisations/{org}")
    for path in ("/admin/finance", "/admin/finance/subscriptions", "/admin/pricing", "/admin/sponsored"):
        assert (await helper.call("GET", path)).status_code == 403
    for path in ("/admin/users", "/admin/cases", "/desk/site/inbox", "/research/verification"):
        assert (await money.call("GET", path)).status_code == 403


async def test_the_dashboard_sends_only_what_the_role_opens():
    d = await (await staff("trade_officer")).get("/admin/dashboard")
    assert "people" not in d["numbers"] and not d["trend"] and not d["health"] and "tickets" not in d["queues"] and "cases" not in d["queues"]
    full = await (await staff("super_admin")).get("/admin/dashboard")
    assert {"people", "organisations"} <= full["numbers"].keys() and full["health"] and "tickets" in full["queues"]


async def test_office_roles_stop_at_the_region():
    za, ke = await make_office("ZA"), await make_office("KE")
    manager, abroad, reviewer_ke = await staff("country_manager", office=ke), await staff("support", office=za), await staff("reviewer", office=ke)
    member = await sign_up()  # in South Africa
    org = await organisation(member)
    await member.post(f"/organisations/{org}/verification", {"level": 1, "statement": "Call us"})
    case = (await sql("select id from verification_cases where organisation_id = %(o)s", o=org))[0]["id"]
    assert (await manager.get("/admin/dashboard"))["numbers"]["organisations"] == 0
    assert not [c for c in await reviewer_ke.get("/research/verification") if c["organisation_id"] == org]
    assert (await reviewer_ke.call("GET", f"/research/verification/{case}")).status_code == 404
    for path in ("/desk/content", "/admin/audit", "/desk/site/inbox"):  # these have no region, so a role for one office doesn't open them
        assert (await reviewer_ke.call("GET", path)).status_code == 403
    names = [p["id"] for p in (await manager.get("/admin/staff"))["items"]]
    assert manager.id in names and reviewer_ke.id in names and abroad.id not in names
    assert {c["code"] for r in (await manager.get("/admin/regions"))["regions"] for c in r["countries"]} == {"KE"}
    helper_ke = await staff("support", office=ke)
    assert (await helper_ke.call("POST", f"/admin/organisations/{org}/support-access", {"reason": "Wants to look around"})).status_code == 404
    await sql("update offices set status = 'closed' where id = %(o)s returning id", o=ke)
    assert (await manager.call("GET", "/admin/staff")).status_code == 403


async def test_offices_stay_inside_their_region():
    boss = await staff("super_admin")
    base = {"region": "East Africa", "country_code": "KE", "city": "Nairobi"}
    top = (await boss.post("/admin/offices", {**base, "name": "East", "slug": uuid.uuid4().hex, "covers": ["KE"], "status": "open"}))["id"]
    child = {**base, "name": "Kenya", "slug": uuid.uuid4().hex, "kind": "country", "parent_id": top, "covers": ["KE"], "status": "open"}
    kid = (await boss.post("/admin/offices", child))["id"]
    assert (await boss.call("POST", "/admin/offices", {**child, "slug": uuid.uuid4().hex, "covers": ["KE", "ZA"]})).status_code == 422
    assert (await boss.call("PUT", f"/admin/offices/{top}", {**base, "name": "East", "slug": uuid.uuid4().hex, "covers": ["KE"], "parent_id": kid})).status_code == 422
    assert (await boss.call("POST", "/admin/offices", {"name": "Nowhere", "slug": uuid.uuid4().hex, "region": "East Africa", "status": "open"})).status_code == 422
    lead = await staff("regional_manager", office=top)
    await lead.get(f"/admin/offices/{kid}")  # the region sees its country offices


async def test_a_region_is_set_up_with_one_press():
    boss = await staff("super_admin")
    await boss.post("/admin/regions", {"region": "North Africa"})
    assert (await boss.call("POST", "/admin/regions", {"region": "North Africa"})).status_code == 409
    north = next(r for r in (await boss.get("/admin/regions"))["regions"] if r["region"] == "North Africa")
    assert len(north["countries"]) == 7 and north["office"]["status"] == "planned" and not any(c["covered"] for c in north["countries"])
    await sql("delete from offices where region = 'North Africa' returning id")


async def test_all_55_member_states_are_listed():
    from app.africa import AFRICA
    codes = [c for r in AFRICA.values() for c in r]
    assert len(codes) == len(set(codes)) == 55


# ---------- Locks, sessions and the way back in ----------
async def test_a_locked_account_closes_at_once():
    boss, p, ceo = await staff("super_admin"), await staff("support"), await staff("chief_executive")
    await ceo.post(f"/admin/staff/{p.id}/lock", {"reason": "Lost laptop"})
    assert (await p.call("GET", "/me")).status_code == 401  # signed out on every device, at once
    await signed_in(p)
    assert (await p.call("GET", "/desk/support")).json()["error"]["code"] == "staff_locked"
    assert (await p.get("/me"))["staff"]["locked"]
    assert (await ceo.call("POST", f"/admin/staff/{boss.id}/lock", {"reason": "Take over"})).status_code == 403
    assert (await ceo.call("POST", f"/admin/staff/{p.id}/unlock", {"reason": "Found it"})).status_code == 403
    await boss.post(f"/admin/staff/{p.id}/unlock", {"reason": "Found it"})
    await p.get("/desk/support")


async def test_a_manager_cannot_bring_back_or_change_the_owner():
    boss, hr, p = await staff("super_admin"), await staff("people_manager"), await staff("support")
    body = {"job_title": "Helper", "status": "left"}
    await hr.put(f"/admin/staff/{p.id}", body)
    assert (await p.call("GET", "/desk/support")).status_code == 401
    await signed_in(p)
    assert (await p.call("GET", "/desk/support")).status_code == 403
    assert (await hr.call("PUT", f"/admin/staff/{p.id}", {**body, "status": "active"})).status_code == 403
    assert (await hr.call("PUT", f"/admin/staff/{boss.id}", {"job_title": "Nobody"})).status_code == 403


async def test_a_work_session_ends():
    p = await staff("support")
    p.ago = 13 * 3600
    assert (await p.call("GET", "/desk/support")).json()["error"]["code"] == "confirm_sign_in"
    assert (await p.get("/me"))["staff"]["expired"]


async def factor(uid: str) -> None:
    async with transaction() as db:
        await db.run("insert into auth.mfa_factors (id, user_id, factor_type, status, created_at, updated_at) values (gen_random_uuid(), %(u)s, 'totp', 'verified', now(), now())", u=uid)


async def test_recovery_code_works_once_and_two_steps_are_needed_again():
    boss = await staff("super_admin")
    await factor(boss.id)
    weak = Person(boss.id, boss.email)  # password only, as after losing the phone
    assert (await weak.call("POST", "/me/recovery-codes")).status_code == 403
    codes = (await boss.post("/me/recovery-codes"))["codes"]
    assert len(codes) == 8 and not await sql("select 1 from recovery_codes where code_hash = any(%(c)s)", c=codes)
    assert (await weak.call("POST", "/me/recover", {"code": "AAAA-BBBB-CCCC-DDDD"})).status_code == 422
    await weak.post("/me/recover", {"code": codes[0].lower().replace("-", " ")})
    assert not await sql("select 1 from auth.mfa_factors where user_id = %(u)s", u=boss.id)
    assert (await weak.call("GET", "/admin/dashboard")).json()["error"]["code"] == "two_step_required"
    for c in codes[:2]:
        assert (await weak.call("POST", "/me/recover", {"code": c})).status_code == 422
    assert await sql("select 1 from email_outbox where user_id = %(u)s and template = 'security_alert' and subject ilike '%%recovery code was used%%'", u=boss.id)
    assert await sql("select 1 from audit_logs where actor_id = %(u)s and action = 'account.recovery_refused'", u=boss.id)


async def test_guessing_recovery_codes_is_limited():
    p = await sign_up()
    await p.get("/me")
    assert [(await p.call("POST", "/me/recover", {"code": f"WRONG{i}"})).status_code for i in range(6)] == [422] * 5 + [429]


async def test_only_the_owner_resets_a_colleague():
    boss, p, tech = await staff("super_admin"), await staff("support"), await staff("technical_admin")
    await factor(p.id)
    assert (await tech.call("POST", f"/admin/staff/{p.id}/reset-two-step", {"reason": "Lost phone"})).status_code == 403
    await boss.post(f"/admin/staff/{p.id}/reset-two-step", {"reason": "Lost phone"})
    assert not await sql("select 1 from auth.mfa_factors where user_id = %(u)s", u=p.id)


async def test_access_is_checked_every_90_days():
    boss, p = await staff("super_admin"), await staff("support")
    rid = (await sql("update staff_roles set created_at = now() - interval '100 days' where user_id = %(u)s returning id", u=p.id))[0]["id"]
    find = lambda d: next(r for r in d["items"] if r["id"] == str(rid))  # noqa: E731
    assert find(await boss.get("/admin/access-review"))["due"]
    await boss.post(f"/admin/staff-roles/{rid}/keep")
    assert not find(await boss.get("/admin/access-review"))["due"]


async def test_owner_script():
    from scripts.owner import recover, set_owner, transfer
    a, b = await sign_up(), await sign_up()
    await a.get("/me"), await b.get("/me")
    await sql("update staff_roles set ended_at = now() where role_code = 'super_admin' and ended_at is null returning id")
    with pytest.raises(SystemExit, match="two-step"):
        await set_owner(a.email)
    await factor(a.id), await factor(b.id)
    assert "Done" in await set_owner(a.email)
    with pytest.raises(SystemExit, match="already"):
        await set_owner(b.email)
    with pytest.raises(SystemExit, match="only for the owner"):
        await recover(b.email)
    assert "Done" in await transfer(a.email, b.email)
    assert "Done" in await recover(b.email)
    a.aal = "aal2"
    assert not (await (await signed_in(a)).get("/me"))["staff"]


async def test_research_still_works_for_an_office():
    ke = await make_office("KE")
    local = await staff("researcher", office=ke)
    oid = await listing(local, country_code="KE")
    await local.get(f"/research/opportunities/{oid}")
    await local.get("/research/sources")
    assert (await local.call("GET", f"/research/sources/{uuid.uuid4()}/runs")).status_code == 403


async def test_nobody_reads_recovery_codes_or_invitation_keys():
    async with transaction() as db:
        p = await db.val("select user_id from staff_roles where ended_at is null limit 1")
        await db.become_user(str(p), True)
        assert await db.val("select count(*) from app.recovery_codes") == 0
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            await db.run("update app.role_permissions set permission_code = permission_code")


