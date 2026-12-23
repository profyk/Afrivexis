"""Prices live in the database. Extras are open to everyone until paid plans go on sale."""
from .conftest import organisation, sign_up, sql, staff


async def test_starting_prices_are_in_rand_and_marked_as_a_guide(anon):
    p = await anon.get("/meta/pricing")
    plans = {x["code"]: x for x in p["plans"]}
    assert (plans["professional"]["price_minor"], plans["business"]["price_minor"], plans["corporate"]["price_minor"]) == (9900, 39900, 250000)
    assert plans["corporate"]["price_from"] and plans["institution"]["price_minor"] is None and {x["currency"] for x in p["plans"] if x["audience"] != "international"} == {"ZAR"}
    assert plans["international"]["indicative"] and (plans["international"]["price_minor"], plans["international"]["currency"]) == (9900, "USD")
    assert plans["business"]["indicative"] and p["yearly_months_free"] == 2 and p["founding"]["limit"] == 500 and p["vat"] == "undecided"
    assert p["services"] == []  # the deeper check has no price yet, so it is not shown


async def test_staff_change_rules_and_a_service_needs_a_price_to_be_public(anon):
    boss, other = await staff("super_admin"), await staff("reviewer")
    assert (await other.call("GET", "/admin/pricing")).status_code == 403
    fee = {"name": "Deeper due diligence", "description": "A longer check", "is_public": True}
    assert (await boss.call("PUT", "/admin/services/deep_due_diligence", fee)).status_code == 422
    await boss.put("/admin/services/deep_due_diligence", {**fee, "price_minor": 450000})
    assert (await anon.get("/meta/pricing"))["services"][0]["price_minor"] == 450000
    await boss.put("/admin/services/deep_due_diligence", {**fee, "is_public": False})
    assert (await boss.call("PUT", "/admin/flags/billing", {"enabled": True, "reason": "Trying to sell"})).status_code == 409


async def test_extras_need_a_plan_only_once_plans_are_on_sale(anon):
    owner = await sign_up()
    org = await organisation(owner)
    await owner.get(f"/opportunities/matches?org={org}")
    await owner.get(f"/organisations/{org}/readiness")
    await sql("update feature_flags set enabled = true where key = 'billing' returning 1")
    try:
        assert (await owner.call("GET", f"/opportunities/matches?org={org}")).status_code == 402
        assert (await owner.call("GET", f"/organisations/{org}/readiness")).status_code == 402
        assert (await owner.call("POST", "/opportunities/searches", {"name": "Desks", "filters": {}, "frequency": "instant"})).status_code == 402
        await owner.post("/opportunities/searches", {"name": "Desks", "filters": {}, "frequency": "daily"})
        me = (await owner.get("/me"))["id"]
        await sql("insert into subscriptions (user_id, plan_code) values (%(u)s, 'professional') returning 1", u=me)
        await owner.get(f"/organisations/{org}/readiness")
        assert (await owner.call("GET", f"/opportunities/matches?org={org}")).status_code == 402
    finally:
        await sql("update feature_flags set enabled = false where key = 'billing' returning 1")


async def test_first_paying_members_keep_their_price():
    a, b = await sign_up(), await sign_up()
    ids = [(await x.get("/me"))["id"] for x in (a, b)]
    await sql("update system_settings set value = value || '{\"founding_limit\": 1}' where key = 'pricing' returning 1")
    try:
        for u in ids:
            await sql("insert into subscriptions (user_id, plan_code, origin) values (%(u)s, 'professional', 'payment') returning 1", u=u)
        rows = {str(r["user_id"]): r for r in await sql("select user_id, founding_number, locked_price_minor from subscriptions where user_id = any(%(u)s::uuid[])", u=ids)}
        assert (rows[ids[0]]["founding_number"], rows[ids[0]]["locked_price_minor"]) == (1, 9900)
        assert rows[ids[1]]["founding_number"] is None
    finally:
        await sql("delete from subscriptions where user_id = any(%(u)s::uuid[]) returning 1", u=ids)
        await sql("update system_settings set value = value || '{\"founding_limit\": 500}' where key = 'pricing' returning 1")
