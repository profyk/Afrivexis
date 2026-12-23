"""African trade rules: the right agreement for two countries, nothing out of date, and only staff with the job may change them."""
from datetime import date, timedelta

import pytest

from app.db import transaction
from app.jobs import reminders

from .conftest import organisation, sign_up, sql, staff
from .test_international import open_seller, sector

SOURCE = "https://www.sars.gov.za/customs-and-excise/rules-of-origin/"


def again(days=90):
    return str(date.today() + timedelta(days=days))


@pytest.fixture(autouse=True)
async def current():
    """The rules are read on the day the tests run, however old this file is."""
    async with transaction() as db:
        for t in ("trade_areas", "trade_area_members", "trade_rules"):
            await db.run(f"update {t} set checked_on = current_date, check_again_on = current_date + 90")
        await db.run("update trade_areas set active = true")


async def way(anon, a, b):
    r = await anon.get("/trade/route", params={"made_in": a, "to": b})
    return r["areas"][0]["code"] if r["areas"] else None


@pytest.mark.parametrize("a,b,expected", [("ZA", "BW", "SACU"), ("ZA", "ZM", "SADC"), ("ZA", "KE", "AfCFTA"), ("KE", "ZA", "AfCFTA"), ("ZA", "AO", None), ("ZA", "CD", None), ("ZA", "ER", None), ("IN", "ZA", None), ("ZA", "ZA", None)])
async def test_the_closest_agreement_between_two_countries(anon, a, b, expected):
    assert await way(anon, a, b) == expected


async def test_a_country_without_an_agreement_is_named(anon):
    r = await anon.get("/trade/route", params={"made_in": "ZA", "to": "AO"})
    assert r["none"] == ["AO"] and not r["rules"]
    assert (await anon.get("/trade/route", params={"made_in": "IN", "to": "ZA"}))["african"] is False
    assert (await anon.call("GET", "/trade/route", params={"made_in": "ZA", "to": "IN"})).status_code == 422


async def test_rules_fit_the_side_and_the_country(anon):
    titles = lambda r: {x["title"] for x in r["rules"]}  # noqa: E731
    out, back = await anon.get("/trade/route", params={"made_in": "ZA", "to": "KE"}), await anon.get("/trade/route", params={"made_in": "KE", "to": "ZA"})
    sars = "Register with SARS before your first AfCFTA shipment"
    assert sars in titles(out) and sars not in titles(back)
    assert all(x["source_url"].startswith("https://") for x in out["rules"])


@pytest.mark.parametrize("late", ["trade_areas where code = 'AfCFTA'", "trade_area_members where area_code = 'AfCFTA' and country_code = 'KE'"])
async def test_nothing_out_of_date_is_shown(anon, late):
    table, cond = late.split(" where ")
    async with transaction() as db:
        await db.run(f"update {table} set checked_on = current_date - 100, check_again_on = current_date - 1 where {cond}")
    assert await way(anon, "ZA", "KE") is None
    assert await way(anon, "ZA", "ZM") == "SADC"


async def test_product_page_shows_what_may_help(anon):
    owner = await sign_up()
    org = await organisation(owner, "Polokwane Mills")
    await owner.patch(f"/organisations/{org}/company", {"tagline": "Mills", "description": "We make mills.", "sectors": [await sector()]})
    await owner.post(f"/organisations/{org}/company/publish", {"published": True})
    body = {"name": "Maize mill", "delivers_to": ["BW", "KE", "AO", "ZA"], "origin_proof": ["AfCFTA"]}
    path = f"/organisations/{org}/offerings"
    assert (await owner.call("POST", path, body)).json()["error"]["fields"].get("made_in")
    assert (await owner.call("POST", path, {**body, "made_in": "IN"})).json()["error"]["fields"].get("origin_proof")
    assert (await owner.call("POST", path, {**body, "made_in": "ZA", "origin_proof": ["SACU"]})).status_code == 422  # a customs union has no such paper
    pid = (await owner.post(path, {**body, "made_in": "ZA"}))["id"]
    p = await anon.get(f"/products/{pid}")
    assert [(a["code"], a["countries"]) for a in p["trade"]["areas"]] == [("SACU", ["BW"]), ("AfCFTA", ["KE"])]
    assert p["trade"]["none"] == ["AO"] and p["origin_proof"] == ["AfCFTA"]


async def test_goods_from_outside_africa_get_no_african_agreement(anon):
    _, _, pid = await open_seller("Trade Rule Mills")
    t = (await anon.get(f"/products/{pid}"))["trade"]
    assert t["african"] is False and not t["areas"]


async def test_staff_keep_rules_current(anon):
    officer, member = await staff("compliance_officer"), await sign_up()
    area = {"lowers": "Customs duty on most goods is falling.", "needs": "Proof of origin from the exporter.", "source_url": SOURCE, "check_again_on": again(60), "note": "Compared with SARS"}
    assert (await member.call("PUT", "/desk/trade/areas/AfCFTA", area)).status_code == 404
    assert (await officer.call("PUT", "/desk/trade/areas/AfCFTA", {**area, "check_again_on": again(900)})).status_code == 422
    assert (await officer.call("PUT", "/desk/trade/areas/AfCFTA", {**area, "source_url": "http://example.com"})).status_code == 422
    await officer.put("/desk/trade/areas/AfCFTA", {**area, "members_too": True})
    assert {str(r["d"]) for r in await sql("select check_again_on as d from trade_area_members where area_code = 'AfCFTA'")} == {again(60)}
    change = {"status": "trading", "source_url": SOURCE, "check_again_on": again(), "note": "Started this month"}
    assert (await officer.call("PUT", "/desk/trade/areas/SADC/countries/IN", change)).status_code == 422
    await officer.put("/desk/trade/areas/SADC/countries/AO", change)
    assert await way(anon, "ZA", "AO") == "SADC"
    await officer.put("/desk/trade/areas/SADC/countries/AO", {**change, "status": "waiting"})
    assert await way(anon, "ZA", "AO") is None
    rule = {"audience": "both", "title": "A new rule", "body": "Something a buyer should know.", "source_url": SOURCE, "check_again_on": again(), "note": "New on the site"}
    rid = (await officer.post("/desk/trade/rules", rule))["id"]
    assert "A new rule" in {r["title"] for r in (await anon.get("/trade"))["rules"]}
    await officer.put(f"/desk/trade/rules/{rid}", {**rule, "active": False})
    assert "A new rule" not in {r["title"] for r in (await anon.get("/trade"))["rules"]}


async def test_transport_rules_stay_apart(anon):
    officer = await staff("compliance_officer")
    await officer.post("/desk/trade/rules", {"topic": "transport", "country_code": "ZA", "audience": "seller", "title": "A road rule", "body": "Something a carrier should know.", "source_url": SOURCE, "check_again_on": again(), "note": "From the department"})
    assert "A road rule" in {r["title"] for r in await anon.get("/trade/rules", params={"topic": "transport", "country_code": "ZA"})}
    assert "A road rule" not in {r["title"] for r in await anon.get("/trade/rules", params={"topic": "transport", "country_code": "KE"})}
    assert "A road rule" not in {r["title"] for r in (await anon.get("/trade"))["rules"]}


async def test_a_member_cannot_write_the_rules_directly():
    async with transaction() as db:
        await db.run("set local role app_user")
        with pytest.raises(Exception, match="permission denied"):
            await db.run("update trade_areas set active = false")


async def test_keepers_are_reminded_once():
    officer, other = await staff("compliance_officer"), await staff("reviewer")
    async with transaction() as db:
        await db.run("update trade_areas set check_again_on = current_date + 10 where code = 'SACU'")
    await reminders()
    await reminders()
    got = await sql("select user_id from notifications where dedupe_key like 'trade:area:SACU:%%' and user_id = any(%(u)s::uuid[])", u=[officer.id, other.id])
    assert [str(r["user_id"]) for r in got] == [str(officer.id)]


async def test_the_switch_hides_the_rules(anon):
    async with transaction() as db:
        await db.run("update feature_flags set enabled = false where key = 'trade_rules'")
    try:
        assert (await anon.call("GET", "/trade")).status_code == 404
    finally:
        async with transaction() as db:
            await db.run("update feature_flags set enabled = true where key = 'trade_rules'")
