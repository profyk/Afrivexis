"""Mining, oil and gas: nothing is public before a person confirmed the licences and looked at the advert, and some goods are never offered."""
from datetime import date, timedelta

import pytest

from app.db import transaction

from .conftest import member, organisation, sign_up, sql, staff
from .test_staff import make_office

YEAR = str(date.today() + timedelta(days=300))


def advert(**kw) -> dict:
    return {"activity": "traded_minerals", "title": "Washed coal for boilers", "description": "Screened and washed coal, loaded on your truck every weekday.", "offers": ["coal"], "place": "Emalahleni", "grade": "CV 26, ash 14%",
            "monthly_volume": 4000, "volume_unit": "tonnes", "delivery": "collect", "price_from": 1150, "currency": "ZAR", "price_unit": "tonne", "promise": True, **kw}


async def supplier(name: str, publish: bool = True, kind: str = "mining"):
    p = await sign_up()
    org = await organisation(p, name)
    sector = (await sql("select id from sectors where code = 'mining'"))[0]["id"]
    await p.patch(f"/organisations/{org}/company", {"tagline": "Minerals and services", "description": "We supply industry.", "sectors": [str(sector)], "company_types": [kind]})
    if publish:
        await p.post(f"/organisations/{org}/company/publish", {"published": True})
    return p, org


async def papers_for(activity: str) -> list[str]:
    return [r["code"] for r in await sql("select code from extractives_requirements where active and %(a)s = any(activities) order by sort", a=activity)]


async def send(p, org: str, *codes: str, **kw) -> None:
    for c in codes:
        await p.put(f"/organisations/{org}/extractives/papers/{c}", {"details": "See the number on the licence.", "number": "MP-77", **kw})


async def confirm(reviewer, org: str, **kw) -> None:
    for x in await reviewer.get("/desk/extractives"):
        if x["organisation_id"] == org:
            await reviewer.post(f"/desk/extractives/{x['id']}", {"approve": True, "note": "Confirmed by phone", "source": "The regional office", "confirmed_until": YEAR, "version": x["created_at"], **kw})


async def look(reviewer, org: str, approve: bool = True) -> None:
    for x in await reviewer.get("/desk/extractives/adverts"):
        if x["organisation_id"] == org:
            await reviewer.post(f"/desk/extractives/adverts/{x['id']}", {"approve": approve, "note": "Looked at by a person", "version": x["updated_at"]})


@pytest.fixture
async def reviewer():
    return await staff("reviewer")


async def live(anon, aid: str) -> bool:
    return (await anon.call("GET", f"/extractives/{aid}")).status_code == 200


async def test_papers_first_then_a_look_and_then_everybody_finds_it(anon, reviewer):
    p, org = await supplier("Ridge Minerals")
    a = await p.post(f"/organisations/{org}/extractives/adverts", advert())
    codes = await papers_for("traded_minerals")
    assert codes and a["live"] is False
    waiting = next(x for x in await reviewer.get("/desk/extractives/adverts") if x["id"] == a["id"])
    assert len(waiting["missing"]) == len(codes)
    early = {"approve": True, "note": "Looks fine", "version": waiting["updated_at"]}
    assert (await reviewer.call("POST", f"/desk/extractives/adverts/{a['id']}", early)).json()["error"]["code"] == "papers_first"
    await send(p, org, *codes)
    await confirm(reviewer, org)
    assert not await live(anon, a["id"])     # the papers alone are not enough
    await look(reviewer, org)
    seen = await anon.get(f"/extractives/{a['id']}")
    assert [x["code"] for x in seen["papers"]] == codes and seen["field"] == "mining"
    assert "MP-77" not in str(seen) and "number on the licence" not in str(seen) and "review_note" not in seen and "created_by" not in seen
    assert a["id"] in [x["id"] for x in (await anon.get("/extractives?field=mining&offers=coal&q=boilers"))["items"]]
    assert a["id"] not in [x["id"] for x in (await anon.get("/extractives?field=oil_gas"))["items"]]
    slug = (await sql("select slug from company_profiles where organisation_id = %(o)s", o=org))[0]["slug"]
    assert [x["id"] for x in (await anon.get(f"/companies/{slug}"))["extractives"]["adverts"]] == [a["id"]]
    assert (await p.get(f"/organisations/{org}/posts"))["items"][0]["status"] == "published"


async def test_an_open_advert_is_matched_with_needs_in_its_own_country(reviewer):
    p, org = await supplier("Matched Minerals")
    a = (await p.post(f"/organisations/{org}/extractives/adverts", advert()))["id"]
    assert await sql("select 1 from match_source where id = %(a)s", a=a) == []
    await send(p, org, *await papers_for("traded_minerals"))
    await confirm(reviewer, org)
    await look(reviewer, org)
    assert await sql("select kind, reach, unit from match_source where id = %(a)s", a=a) == [{"kind": "product", "reach": ["ZA"], "unit": "tonnes"}]
    assert await sql("select 1 as n from match_queue where kind = 'offer' and item_id = %(a)s", a=a) == [{"n": 1}]


async def test_new_words_are_looked_at_again_but_a_new_price_is_not(anon, reviewer):
    p, org = await supplier("Change Minerals")
    a = (await p.post(f"/organisations/{org}/extractives/adverts", advert()))["id"]
    await send(p, org, *await papers_for("traded_minerals"))
    await confirm(reviewer, org)
    await look(reviewer, org)
    path = f"/organisations/{org}/extractives/adverts/{a}"
    await p.put(path, advert(price_from=1200, monthly_volume=3000))
    assert await live(anon, a) and (await anon.get(f"/extractives/{a}"))["price_from"] == 1200
    for new in ({"description": "Something else entirely, written after the check."}, {"offers": ["chrome"]}, {"place": "Rustenburg"}):
        await p.put(path, advert(**new))
        assert not await live(anon, a), new
        await look(reviewer, org)
        assert await live(anon, a)
    x = next(x for x in await reviewer.get("/desk/extractives/adverts?status=approved") if x["id"] == a)
    await reviewer.post(f"/desk/extractives/adverts/{a}", {"approve": False, "note": "A buyer reported this", "version": x["updated_at"]})
    mine = (await p.get(f"/organisations/{org}/extractives"))["adverts"][0]
    assert not await live(anon, a) and mine["review_status"] == "refused" and mine["review_note"] == "A buyer reported this"


async def test_each_kind_of_work_asks_for_its_own_papers(reviewer):
    p, org = await supplier("Many Works", kind="oil_gas")
    make = f"/organisations/{org}/extractives/adverts"
    fuel = await p.post(make, advert(activity="fuel_bulk", offers=["diesel", "coal"], volume_unit="litres", title="Diesel for farms and sites", description="Diesel brought to your tank, from 1 500 litres."))
    gas = await p.post(make, advert(activity="lpg", offers=[], volume_unit="kilograms", title="Gas in cylinders", description="Full cylinders for homes and kitchens."))
    rows = {x["id"]: x for x in (await p.get(f"/organisations/{org}/extractives"))["adverts"]}
    assert rows[fuel["id"]]["offers"] == ["diesel"] and rows[gas["id"]]["offers"] == ["lpg"] and rows[fuel["id"]]["field"] == "oil_gas"
    assert set(rows[fuel["id"]]["missing"]) == set(await papers_for("fuel_bulk")) != set(rows[gas["id"]]["missing"]) == set(await papers_for("lpg"))
    needs = (await p.get(f"/organisations/{org}/extractives"))["needs"]
    assert {n["code"] for n in needs if n["used"]} == set(await papers_for("fuel_bulk")) | set(await papers_for("lpg"))
    must = (await sql("select code from extractives_requirements where not may_not_apply limit 1"))[0]["code"]
    assert (await p.call("PUT", f"/organisations/{org}/extractives/papers/{must}", {"details": "Not for us", "applies": False})).status_code == 422


async def test_what_the_form_refuses():
    p, org = await supplier("Strict Minerals")
    make = f"/organisations/{org}/extractives/adverts"
    region = (await sql("select id from country_regions where country_code <> 'ZA' limit 1"))
    bad = [({"promise": False}, "promise"), ({"offers": []}, "offers"), ({"offers": ["diesel"]}, "offers"), ({"delivery": None}, "delivery"), ({"volume_unit": None}, "volume_unit"), ({"currency": None}, "currency"),
           ({"title": "Gold bars from Ghana"}, "title"), ({"description": "Mining right for sale, 200 hectares, all papers ready."}, "description"), ({"grade": "Rough diamonds of 2 carats"}, "description")]
    if region:
        bad.append(({"region_id": str(region[0]["id"])}, "region_id"))
    for change, field in bad:
        r = await p.call("POST", make, advert(**change))
        assert r.status_code == 422 and list(r.json()["error"]["fields"]) == [field], (change, r.text)
    assert (await p.post(make, advert(promise=False, is_public=False)))["live"] is False


async def test_forbidden_goods_are_refused_in_products_and_requests_too():
    p, org = await supplier("Plain Trading")
    sector = str((await sql("select id from sectors where code = 'mining'"))[0]["id"])
    r = await p.call("POST", f"/organisations/{org}/offerings", {"kind": "product", "name": "Gold dore bars", "description": "Gold bars of 22 carat, ready for export today.", "sector_id": sector})
    assert r.status_code == 422 and "name" in r.json()["error"]["fields"], r.text
    rfq = {"title": "Rough diamonds wanted", "description": "We buy rough diamonds from anybody.", "items": [{"description": "Rough diamonds", "quantity": 1}], "sectors": [], "country_code": "ZA", "currency": "ZAR", "delivery": "supplier_delivers", "closes_at": f"{YEAR}T10:00:00Z", "visibility": "public"}
    r = await p.call("POST", f"/organisations/{org}/rfqs", rfq)
    assert r.status_code == 422 and "title" in r.json()["error"]["fields"], r.text


async def test_a_paper_that_ends_hides_the_advert_after_a_reminder(anon, reviewer):
    from app.jobs import reminders
    p, org = await supplier("Ending Minerals")
    a = (await p.post(f"/organisations/{org}/extractives/adverts", advert()))["id"]
    codes = await papers_for("traded_minerals")
    await send(p, org, *codes)
    await confirm(reviewer, org)
    await look(reviewer, org)
    title = (await sql("update extractives_papers p set confirmed_until = current_date + 9 from extractives_requirements r where r.code = p.requirement_code and organisation_id = %(o)s and requirement_code = %(c)s returning r.title", o=org, c=codes[0]))[0]["title"]
    await reminders()
    assert [n for n in await sql("select link from notifications where user_id = %(u)s and title like %(t)s", u=p.id, t=f"{title}: confirmed until%") if n["link"].endswith("/extractives")]
    assert await live(anon, a)
    await sql("update extractives_papers set confirmed_until = current_date - 1 where organisation_id = %(o)s and requirement_code = %(c)s returning id", o=org, c=codes[0])
    assert not await live(anon, a)


async def test_the_switch_and_an_unpublished_company_hide_it(anon, reviewer):
    p, org = await supplier("Quiet Minerals", publish=False)
    a = (await p.post(f"/organisations/{org}/extractives/adverts", advert()))["id"]
    await send(p, org, *await papers_for("traded_minerals"))
    await confirm(reviewer, org)
    await look(reviewer, org)
    assert not await live(anon, a)
    await p.post(f"/organisations/{org}/company/publish", {"published": True})
    assert await live(anon, a)
    async with transaction() as db:
        await db.run("update feature_flags set enabled = false where key = 'extractives'")
    try:
        assert not await live(anon, a) and (await anon.call("GET", "/extractives")).status_code == 404
    finally:
        async with transaction() as db:
            await db.run("update feature_flags set enabled = true where key = 'extractives'")


async def test_who_may_see_and_do_what(reviewer):
    p, org = await supplier("Private Minerals")
    a = await p.post(f"/organisations/{org}/extractives/adverts", advert())
    codes = await papers_for("traded_minerals")
    await send(p, org, codes[0])
    reader, stranger = await member(p, org, "readonly"), await sign_up()
    for method, path, body in (("GET", "", None), ("POST", "/adverts", advert()), ("PUT", f"/adverts/{a['id']}", advert()), ("DELETE", f"/adverts/{a['id']}", None), ("PUT", f"/papers/{codes[0]}", {"details": "Something else"})):
        assert (await stranger.call(method, f"/organisations/{org}/extractives{path}", body)).status_code == 404
        if method != "GET":
            assert (await reader.call(method, f"/organisations/{org}/extractives{path}", body)).status_code == 403
    async with transaction() as db:  # row-level security says the same when the code forgets to ask
        await db.become_user(stranger.id, False)
        assert not await db.all("select 1 from extractives_papers") and not await db.all("select 1 from extractives_adverts")
    async with transaction() as db:  # and a member can't approve their own advert behind the code's back
        await db.become_user(p.id, False)
        with pytest.raises(Exception, match="permission denied|policy|review"):
            await db.run("update extractives_adverts set review_status = 'approved' where id = %(a)s", a=a["id"])
            assert await db.val("select review_status from extractives_adverts where id = %(a)s", a=a["id"]) == "approved", "review kept"
    assert (await sql("select review_status from extractives_adverts where id = %(a)s", a=a["id"]))[0]["review_status"] == "waiting"
    here, away = await staff("reviewer", office=await make_office("ZA")), await staff("reviewer", office=await make_office("KE"))
    assert a["id"] in [x["id"] for x in await here.get("/desk/extractives/adverts")] and a["id"] not in [x["id"] for x in await away.get("/desk/extractives/adverts")]
    async with transaction() as db:
        await db.insert("organisation_members", organisation_id=org, user_id=reviewer.id)
    x = next(x for x in await reviewer.get("/desk/extractives/adverts") if x["id"] == a["id"])
    assert (await reviewer.call("POST", f"/desk/extractives/adverts/{a['id']}", {"approve": False, "note": "My own company", "version": x["updated_at"]})).status_code == 403


async def test_every_paper_has_a_current_rule_with_its_source(anon):
    r = await anon.get("/extractives/rules")
    codes = {x["code"] for x in r["rules"]}
    assert {x["rule_code"] for x in r["papers"]} <= codes and all(x["source_url"].startswith("https://") for x in r["rules"] + r["supply"] + r["frauds"])
    assert r["supply"] and r["frauds"] and (await anon.get("/extractives/rules?country_code=KE"))["papers"] == []
