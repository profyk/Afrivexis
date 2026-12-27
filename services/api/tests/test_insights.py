"""The charts count real records, and show each role only its own part."""
from .conftest import grant, member, organisation, sign_up, sql, staff
from .test_staff import make_office


async def test_charts_count_new_people_and_leave_out_what_a_role_may_not_see():
    await sign_up()
    owner = await sign_up()
    await owner.get("/me")
    await organisation(owner)
    boss = await staff("super_admin")
    for days, points in (("30", 30), ("90", 13), ("365", 12)):
        d = await boss.get(f"/admin/insights?days={days}")
        assert len(d["people"]["points"]) == points and d["people"]["total"] == sum(x["n"] for x in d["people"]["points"]) >= 1
        assert len(d["tickets"]["points"]) == points and d["organisations"]["total"] >= 1 and {"money", "plans", "steps"} <= d.keys()
    assert (await boss.call("GET", "/admin/insights?days=7")).status_code == 422
    analyst = await (await staff("data_analyst")).get("/admin/insights")
    assert {"people", "organisations", "tickets", "opportunities"} <= analyst.keys() and not {"money", "plans"} & analyst.keys()
    trade = await (await staff("trade_officer")).get("/admin/insights")
    assert "opportunities" in trade and not {"people", "organisations", "tickets", "money", "plans", "steps"} & trade.keys()
    kenya = await (await staff("country_manager", office=await make_office("KE"))).get("/admin/insights")
    assert not [x for x in kenya["people_by_country"] if x["code"] != "KE"] and "money" not in kenya


async def test_test_payments_are_never_shown_as_money():
    d = await (await staff("finance_manager")).get("/admin/insights?days=365")
    real = {r["currency"] for r in await sql("select distinct currency from payments where status = 'paid' and not test")}
    assert {m["currency"] for m in d["money"]} == real


async def test_a_business_sees_its_own_movement_and_a_stranger_sees_nothing():
    owner = await sign_up()
    org = await organisation(owner)
    await grant(org, "business")
    d = await owner.get(f"/organisations/{org}/pulse")
    assert len(d["quotes"]["points"]) == 12 and d["quotes"]["waiting"] == 0 and d["requests"] == {"open": 0, "answers": 0} and d["sales"] == [] and d["contacts"] == {"waiting": 0, "made": 0}
    assert (await (await sign_up()).call("GET", f"/organisations/{org}/pulse")).status_code == 404
    reader = await member(owner, org, "readonly")
    assert "requests" not in await reader.get(f"/organisations/{org}/pulse")
