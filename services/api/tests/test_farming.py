"""Farmers: crops are public at once, animals and prepared food only after a person confirmed the papers, and nothing stays up after it is sold or out of date."""
from datetime import date, timedelta

import pytest

from app import jobs
from app.db import transaction

from .conftest import member, organisation, sign_up, sql, staff

TODAY = date.today()
YEAR = str(TODAY + timedelta(days=300))


def harvest(**kw) -> dict:
    return {"kind": "vegetables", "name": "Spinach", "description": "Washed and tied in the morning.", "quality": "class_1", "quantity": 400, "unit": "bunch", "how_often": "weekly", "available_from": str(TODAY), "available_until": str(TODAY + timedelta(days=60)),
            "town": "Tzaneen", "handover": "collect", "promise": True, **kw}


def cattle(**kw) -> dict:
    return harvest(kind="livestock", name="Bonsmara heifers", description=None, quality=None, quantity=12, unit="head", how_often="once", **{"healthy": True, **kw})


async def farmer(name: str = "Green Hill Farm", publish: bool = True):
    p = await sign_up()
    org = await organisation(p, name)
    sector = (await sql("select id from sectors where code = 'agriculture'"))[0]["id"]
    await p.patch(f"/organisations/{org}/company", {"tagline": "Fresh every week", "description": "We grow vegetables.", "sectors": [str(sector)], "company_types": ["producer"]})
    if publish:
        await p.post(f"/organisations/{org}/company/publish", {"published": True})
    return p, org


async def confirm(p, reviewer, org: str, *codes: str, **kw) -> None:
    for c in codes:
        await p.put(f"/organisations/{org}/farming/papers/{c}", {"details": "See the number on the letter.", "number": "ZA-88", **kw})
    for x in await reviewer.get("/desk/farming"):
        if x["organisation_id"] == org:
            await reviewer.post(f"/desk/farming/{x['id']}", {"approve": True, "note": "Confirmed by phone", "source": "The register", "confirmed_until": YEAR, "version": x["created_at"]})


async def fields(p, method: str, path: str, body: dict) -> set[str]:
    r = await p.call(method, path, body)
    assert r.status_code == 422, r.text
    return set(r.json()["error"]["fields"])


@pytest.fixture
async def reviewer():
    return await staff("reviewer")


async def test_crops_are_public_at_once_and_buyers_find_them(anon):
    p, org = await farmer()
    make = f"/organisations/{org}/farming/produce"
    f = await p.post(make, harvest(exports_to=["BW", "ZA"], price_from=12, currency="ZAR", price_unit="bunch"))
    later = await p.post(make, harvest(name="Butternut", unit="bag", available_from=str(TODAY + timedelta(days=30)), town="Letaba", handover="deliver"))
    assert f["live"] and later["live"]
    seen = await anon.get(f"/farming/{f['id']}")
    assert seen["company"] == "Green Hill Farm" and seen["quantity"] == 400 and seen["exports_to"] == ["BW"] and seen["papers"] == []
    assert "farm_za_vegetables" in [r["code"] for r in seen["rules"]] and "farm_za_meat" not in [r["code"] for r in seen["rules"]]

    async def found(q: str) -> list[str]:
        return [x["id"] for x in (await anon.get(f"/farming?{q}"))["items"] if x["id"] in (f["id"], later["id"])]
    assert await found("kind=vegetables") == [f["id"], later["id"]]  # what is ready first comes first
    assert await found("q=butternut") == [later["id"]] and await found("town=tzan") == [f["id"]] and await found("kind=fruit") == [] == await found("town=%25")
    assert await found(f"on={TODAY + timedelta(days=5)}") == [f["id"]] and await found("handover=deliver") == [later["id"]] and await found("exports_to=BW") == [f["id"]]
    slug = (await sql("select slug from company_profiles where organisation_id = %(o)s", o=org))[0]["slug"]
    assert [x["name"] for x in (await anon.get(f"/companies/{slug}"))["farming"]["produce"]] == ["Spinach", "Butternut"]
    assert any(x["path"] == f"/farmers/{f['id']}" for x in await anon.get("/meta/sitemap/farmers"))


async def test_one_tap_says_what_is_left_and_takes_it_down(anon):
    p, org = await farmer("Tap Farm")
    f = (await p.post(f"/organisations/{org}/farming/produce", harvest()))["id"]
    one = f"/organisations/{org}/farming/produce/{f}"
    assert (await p.patch(one, {"quantity": 35}))["live"] and (await anon.get(f"/farming/{f}"))["quantity"] == 35
    assert (await p.patch(one, {"sold_out": True}))["live"] is False and (await anon.call("GET", f"/farming/{f}")).status_code == 404
    assert (await p.get(f"/organisations/{org}/posts"))["items"][0]["status"] == "sold_out"
    assert (await p.patch(one, {"sold_out": False}))["live"] is True
    assert await fields(p, "PATCH", one, {"healthy": True}) == {"healthy"} and await fields(p, "PATCH", one, {"quantity": 0}) == {"quantity"}
    await sql("update farm_produce set available_from = current_date - 9, available_until = current_date - 1 where id = %(f)s returning id", f=f)
    assert (await anon.call("GET", f"/farming/{f}")).status_code == 404 and (await p.get(f"/organisations/{org}/farming"))["produce"][0]["past"] is True


async def test_animals_wait_for_the_mark_and_a_monthly_word_on_their_health(anon, reviewer):
    p, org = await farmer("Cattle Farm")
    make = f"/organisations/{org}/farming/produce"
    assert await fields(p, "POST", make, cattle(healthy=False)) == {"healthy"}
    f = await p.post(make, cattle())
    assert f["live"] is False
    mine = await p.get(f"/organisations/{org}/farming")
    assert mine["produce"][0]["missing"] == ["za_farm_mark"] and [n["code"] for n in mine["needs"] if n["used"]] == ["za_farm_mark"]
    assert await fields(p, "PUT", f"/organisations/{org}/farming/papers/za_farm_mark", {"details": "Not for us", "applies": False}) == {"applies"}
    await confirm(p, reviewer, org, "za_farm_mark")
    seen = await anon.get(f"/farming/{f['id']}")
    assert seen["papers"][0]["source"] == "The register" and seen["healthy_on"] == str(TODAY) and "ZA-88" not in str(seen)
    await sql("update farm_produce set healthy_at = now() - interval '26 days' where id = %(f)s returning id", f=f["id"])
    await jobs.reminders()
    assert any("still healthy" in n["title"] for n in (await p.get("/me/notifications"))["items"])
    await sql("update farm_produce set healthy_at = now() - interval '31 days' where id = %(f)s returning id", f=f["id"])
    assert (await anon.call("GET", f"/farming/{f['id']}")).status_code == 404 and (await p.get(f"/organisations/{org}/farming"))["produce"][0]["ask_health"] is True
    assert (await p.patch(f"{make}/{f['id']}", {"healthy": True}))["live"] is True


async def test_each_kind_asks_for_its_own_papers(anon, reviewer):
    p, org = await farmer("Mixed Farm")
    make = f"/organisations/{org}/farming/produce"
    for kind, unit in (("meat", "kg"), ("dairy", "litre"), ("processed", "each"), ("poultry", "head"), ("eggs", "tray"), ("honey", "kg")):
        await p.post(make, harvest(kind=kind, name=kind, unit=unit))
    rows = {x["kind"]: x for x in (await p.get(f"/organisations/{org}/farming"))["produce"]}
    assert {k: x["missing"] for k, x in rows.items()} == {"meat": ["za_farm_abattoir", "za_farm_premises"], "dairy": ["za_farm_premises", "za_farm_milk"], "processed": ["za_farm_premises"], "poultry": [], "eggs": [], "honey": []}
    await confirm(p, reviewer, org, "za_farm_premises")
    await confirm(p, reviewer, org, "za_farm_milk", applies=False, details="We sell only to one dairy.")
    rows = {x["kind"]: x["live"] for x in (await p.get(f"/organisations/{org}/farming"))["produce"]}
    assert rows == {"meat": False, "dairy": True, "processed": True, "poultry": True, "eggs": True, "honey": True}


async def test_claims_dates_prices_and_the_promise_are_checked():
    p, org = await farmer("Careful Farm")
    make = f"/organisations/{org}/farming/produce"
    assert await fields(p, "POST", make, harvest(name="Organic spinach")) == {"claim_proof"} == await fields(p, "POST", make, harvest(description="From free-range hens."))
    assert (await p.post(make, harvest(name="Organic spinach", claim_proof="Certified under a registered scheme, number 12")))["live"]
    assert await fields(p, "POST", make, harvest(promise=False)) == {"promise"}
    assert await fields(p, "POST", make, harvest(available_from=str(TODAY - timedelta(days=9)), available_until=str(TODAY - timedelta(days=1)))) == {"available_until"}
    assert await fields(p, "POST", make, harvest(available_until=str(TODAY + timedelta(days=400)))) == {"available_until"}
    assert await fields(p, "POST", make, harvest(exports_to=["FR"])) == {"exports_to"} and await fields(p, "POST", make, harvest(price_from=5)) == {"currency"}
    assert await fields(p, "POST", make, harvest(region_id=org)) == {"region_id"}
    hidden = await p.post(make, harvest(promise=False, is_public=False))
    assert hidden["live"] is False


async def test_only_the_farm_changes_its_harvest_and_only_a_public_page_shows_it(anon):
    p, org = await farmer("Private Farm", publish=False)
    make = f"/organisations/{org}/farming/produce"
    f = await p.post(make, harvest())
    assert f["live"] is False
    await p.post(f"/organisations/{org}/company/publish", {"published": True})
    assert (await anon.get(f"/farming/{f['id']}"))["town"] == "Tzaneen"
    stranger, other = await farmer("Other Farm")
    assert (await stranger.call("PUT", f"{make}/{f['id']}", harvest())).status_code in (403, 404)
    for method, body in (("PUT", harvest()), ("PATCH", {"sold_out": True}), ("DELETE", None)):  # through their own farm
        assert (await stranger.call(method, f"/organisations/{other}/farming/produce/{f['id']}", body)).status_code == 404
    helper = await member(p, org, "readonly")
    assert (await helper.call("POST", make, harvest())).status_code == 403 and (await helper.get(f"/organisations/{org}/farming"))["produce"] == []
    await p.delete(f"{make}/{f['id']}")
    assert (await anon.call("GET", f"/farming/{f['id']}")).status_code == 404
    async with transaction() as db:
        await db.run("update feature_flags set enabled = false where key = 'farming'")
    try:
        assert (await anon.call("GET", "/farming")).status_code == 404
    finally:
        async with transaction() as db:
            await db.run("update feature_flags set enabled = true where key = 'farming'")


async def test_farmers_see_who_is_buying_and_the_rules_for_their_kind(anon):
    p, org = await farmer("Looking Farm")
    buyer, shop = await farmer("Corner Shop")
    sector = (await sql("select id from sectors where code = 'agriculture'"))[0]["id"]
    for title, seen in (("Weekly cabbages wanted", "public"), ("Only for people we asked", "invited")):
        r = (await sql("""insert into rfqs (organisation_id, title, description, visibility, status, country_code, currency, closes_at, created_by) select %(o)s, %(t)s, 'x', %(v)s, 'open', 'ZA', 'ZAR', now() + interval '9 days', user_id from organisation_members where organisation_id = %(o)s limit 1 returning id""", o=shop, t=title, v=seen))[0]["id"]
        await sql("insert into rfq_sectors (rfq_id, sector_id) values (%(r)s, %(s)s) returning rfq_id", r=r, s=sector)
    titles = [b["title"] for b in (await p.get(f"/organisations/{org}/farming"))["buyers"]]
    assert "Weekly cabbages wanted" in titles and "Only for people we asked" not in titles
    assert "Weekly cabbages wanted" not in [b["title"] for b in (await buyer.get(f"/organisations/{shop}/farming"))["buyers"]]
    r = await anon.get("/farming/rules?kind=eggs")
    codes = [x["code"] for x in r["rules"]]
    assert {"farm_za_eggs", "farm_za_eggs_register", "farm_za_claims"} <= set(codes) and "farm_za_milk" not in codes and r["papers"] == [] and "farm_help_money" in [x["code"] for x in r["help"]]
    async with transaction() as db:
        await db.run("update trade_rules set checked_on = current_date - 9, check_again_on = current_date - 1 where code = 'farm_za_eggs'")
    try:
        assert "farm_za_eggs" not in [x["code"] for x in (await anon.get("/farming/rules?kind=eggs"))["rules"]]
    finally:
        async with transaction() as db:
            await db.run("update trade_rules set checked_on = '2026-12-23', check_again_on = '2027-06-23' where code = 'farm_za_eggs'")
