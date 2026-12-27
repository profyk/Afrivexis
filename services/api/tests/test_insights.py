"""The charts count real records, and show each role only its own part."""
from app import jobs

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
        assert len(d["tickets"]["points"]) == points and d["organisations"]["total"] >= 1 and {"money", "plans", "steps", "usage", "merchants", "investors", "security"} <= d.keys() | set(d["parts"])
    assert (await boss.call("GET", "/admin/insights?days=7")).status_code == 422
    analyst = await (await staff("data_analyst")).get("/admin/insights")
    assert {"people", "organisations", "tickets", "opportunities"} <= analyst.keys() and not {"money", "plans"} & analyst.keys()
    trade = await (await staff("trade_officer")).get("/admin/insights")
    assert "opportunities" in trade and not {"people", "organisations", "tickets", "money", "plans", "steps"} & trade.keys()
    kenya = await (await staff("country_manager", office=await make_office("KE"))).get("/admin/insights")
    assert not [x for x in kenya["people_by_country"] if x["code"] != "KE"] and "money" not in kenya


async def test_active_members_are_counted_once_a_day_and_never_counted_down():
    owner = await sign_up()
    await owner.get("/me")
    await organisation(owner)
    await jobs.counts()
    first = {r["key"]: r["n"] for r in await sql("select key, sum(n)::int as n from daily_numbers where day = current_date group by 1")}
    assert first["active"] >= first["merchants"] >= 1
    await jobs.counts()
    assert first == {r["key"]: r["n"] for r in await sql("select key, sum(n)::int as n from daily_numbers where day = current_date group by 1")}
    use = (await (await staff("data_analyst")).get("/admin/insights?part=app"))["usage"]
    assert use["points"][-1]["active"] == first["active"] and use["month"] >= use["week"] >= use["today"] >= 1 and use["since"]


async def test_each_role_gets_only_the_charts_of_its_work():
    parts = {"finance_manager": {"money"}, "data_analyst": {"growth", "app", "merchants", "investors", "help"}}
    for role, theirs in parts.items():
        d = await (await staff(role)).get("/admin/insights")
        assert theirs <= set(d["parts"]) and "security" not in d["parts"], role
        assert not {"refused", "watched", "safety"} & d.keys(), role
    analyst = await staff("data_analyst")
    asked = await analyst.get("/admin/insights?part=money&part=security")
    assert set(asked) == {"unit", "parts"}
    boss = await staff("super_admin")
    d = await boss.get("/admin/insights?part=security")
    assert {"refused", "refused_actions", "watched", "safety"} <= d.keys() and "people" not in d and d["safety"]["staff"] >= 1
    assert sum(x["staff"] + x["members"] for x in d["refused"]) >= 0 and (await boss.call("GET", "/admin/insights?part=names")).status_code == 422


async def test_merchants_and_investors_are_counted_from_their_records():
    owner = await sign_up()
    await organisation(owner)
    d = await (await staff("super_admin")).get("/admin/insights?part=merchants&part=investors")
    s = d["merchant_steps"]
    assert s["opened"] == sum(x["n"] for x in d["merchants_by_kind"]) >= 1 and max(s["published"], s["checked"], s["trading"], s["paying"]) <= s["opened"]
    assert d["investor_steps"]["pages"] == sum(x["n"] for x in d["investors_by_kind"]) and len(d["introductions"]) == 30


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
