import uuid

import psycopg
import pytest

from app.db import transaction

from .conftest import listing, organisation, sign_up, sql, staff


async def make_office(country: str) -> str:
    async with transaction() as db:
        return str((await db.insert("offices", name=f"Office {country}", slug=uuid.uuid4().hex, region="Test", country_code=country, city="City", covers=[country], status="open"))["id"])


async def test_staff_need_two_step_sign_in():
    p = await staff("super_admin", aal="aal1")
    assert (await p.call("GET", "/admin/dashboard")).json()["error"]["code"] == "two_step_required"


async def test_roles_limit_staff_and_refusals_are_logged():
    p = await staff("content_editor")
    assert (await p.call("GET", "/admin/users")).status_code == 403
    assert await sql("select 1 from audit_logs where actor_id = %(u)s and result = 'refused'", u=p.id)


async def test_regional_staff_see_only_their_countries():
    za, ke = await make_office("ZA"), await make_office("KE")
    world = await staff("researcher")
    in_za, in_ke = await listing(world, country_code="ZA"), await listing(world, country_code="KE")
    local = await staff("researcher", office=ke)
    assert (await local.call("GET", f"/research/opportunities/{in_za}")).status_code == 404
    await local.get(f"/research/opportunities/{in_ke}")
    manager = await staff("regional_manager", office=ke)
    owner = await sign_up()
    org = await organisation(owner)
    assert (await manager.call("GET", f"/admin/organisations/{org}")).status_code == 404
    assert (await manager.call("GET", f"/admin/offices/{za}")).status_code == 403
    assert (await manager.get(f"/admin/offices/{ke}"))["numbers"]["open_opportunities"] == 0
    assert (await manager.call("POST", "/admin/tasks", {"title": "Do this", "office_id": za})).status_code == 403
    await manager.post("/admin/tasks", {"title": "Call the chamber", "office_id": ke, "assigned_to": local.id})
    assert (await local.get("/admin/tasks"))["total"] == 1


async def test_super_admin_needs_two_people_and_two_must_remain():
    a, b, new = await staff("super_admin"), await staff("super_admin"), await sign_up()
    await new.get("/me")
    r = await a.post("/admin/staff-roles", {"email": new.email, "role": "super_admin", "reason": "Second in command"})
    assert r["status"] == "waiting_for_second_person"
    assert (await a.call("POST", f"/admin/staff-role-requests/{r['id']}", {"approve": True})).status_code == 403
    await b.post(f"/admin/staff-role-requests/{r['id']}", {"approve": True})
    async with transaction() as db:
        await db.run("update staff_roles set ended_at = now() where role_code = 'super_admin' and user_id <> all(%(k)s::uuid[])", k=[a.id, b.id])
    roles = await sql("select id, user_id from staff_roles where role_code = 'super_admin' and ended_at is null")
    mine, other = (next(str(r["id"]) for r in roles if str(r["user_id"]) == x.id) for x in (a, b))
    assert (await a.call("POST", f"/admin/staff-roles/{mine}/end", {"reason": "Leaving"})).status_code == 403
    assert (await a.call("POST", f"/admin/staff-roles/{other}/end", {"reason": "Leaving"})).json()["error"]["code"] == "two_super_admins"


async def test_staff_cannot_belong_to_a_customer_organisation():
    boss, p = await staff("super_admin"), await sign_up()
    await organisation(p)
    r = await boss.call("POST", "/admin/staff-roles", {"email": p.email, "role": "support", "reason": "New hire"})
    assert r.json()["error"]["code"] == "belongs_to_organisation"


async def test_contact_details_are_hidden_until_a_reason_is_given():
    s, p = await staff("support"), await sign_up()
    await p.get("/me")
    seen = await s.get(f"/admin/users/{p.id}")
    assert p.email not in str(seen)
    assert (await s.post(f"/admin/users/{p.id}/contact", {"reason": "Asked us to call back"}))["email"] == p.email
    assert await sql("select 1 from audit_logs where action = 'staff.contact_revealed' and target_id = %(u)s", u=p.id)


async def test_private_records_need_the_owner():
    s, boss, owner = await staff("support"), await staff("super_admin"), await sign_up()
    org = await organisation(owner)
    for who in (s, boss):
        assert (await who.call("GET", f"/admin/organisations/{org}/records")).status_code == 403
    ask = await s.post(f"/admin/organisations/{org}/support-access", {"reason": "Quotation will not open"})
    await owner.post(f"/organisations/{org}/support-access/{ask['id']}", {"approve": True})
    assert (await s.get(f"/admin/organisations/{org}/records"))["company"]
    assert (await boss.call("GET", f"/admin/organisations/{org}/records")).status_code == 403
    await owner.post(f"/organisations/{org}/support-access/{ask['id']}", {"approve": False})
    assert (await s.call("GET", f"/admin/organisations/{org}/records")).status_code == 403


async def test_audit_log_cannot_be_changed():
    for q in ("update audit_logs set action = 'x'", "delete from audit_logs"):
        with pytest.raises(psycopg.Error):
            await sql(q + " returning id")


async def test_ownership_recovery_takes_two_people_and_14_days():
    owner = await sign_up()
    org = await organisation(owner)
    from .conftest import member
    m = await member(owner, org, "admin")
    a, b = await staff("support"), await staff("support")
    case = (await m.post(f"/organisations/{org}/recovery", {"details": "The owner has died, papers attached."}))["id"]
    say = {"decision": "approve", "note": "Papers seen"}
    assert (await a.call("POST", f"/admin/cases/{case}", say)).json()["error"]["code"] == "too_early"
    await sql("update admin_cases set created_at = now() - interval '15 days' where id = %(c)s returning id", c=case)
    assert (await a.post(f"/admin/cases/{case}", say))["waiting_for_second_person"]
    assert (await a.call("POST", f"/admin/cases/{case}", say)).status_code == 403
    await b.post(f"/admin/cases/{case}", say)
    assert "owner" in (await m.get("/me"))["organisations"][0]["roles"]


async def test_every_admin_page_loads_for_a_super_admin():
    s = await staff("super_admin")
    for p in ("dashboard", "users", "organisations", "cases", "reviews", "sectors", "flags", "sponsored", "audit", "health", "offices", "staff", "tasks", "announcements", "partners"):
        await s.get(f"/admin/{p}")
    await s.put("/admin/flags/billing", {"enabled": False, "reason": "Still off"})
    await s.put("/admin/countries/KE", {"status": "preparing"})
    await s.post("/admin/offices", {"name": "Nairobi", "slug": uuid.uuid4().hex, "region": "East Africa", "country_code": "KE", "city": "Nairobi", "covers": ["KE"]})
    assert (await s.call("POST", "/admin/partners", {"name": "X", "kind": "chamber", "is_public": True})).status_code == 422
