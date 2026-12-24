"""Transport companies: nothing is public before a person confirmed the papers the law asks for."""
from datetime import date, timedelta

import pytest

from app.db import transaction

from .conftest import member, organisation, sign_up, sql, staff
from .test_staff import make_office

ROAD = ("za_operator", "za_drivers", "za_council", "za_injury")
RAIL = ("za_rail_permit", "za_rail_access", "za_rail_labour", "za_injury")
YEAR = str(date.today() + timedelta(days=300))


def advert(**kw) -> dict:
    return {"mode": "road", "title": "Durban to Johannesburg every day", "description": "Closed trucks for palletised goods, with a driver who calls ahead.", "from_place": "Durban", "from_country": "ZA", "to_place": "Johannesburg", "to_country": "ZA",
            "frequency": "daily", "goods": ["general"], "carried_by": "own", "promise": True, **kw}


async def hauler(name: str = "Zebra Haulage", publish: bool = True):
    p = await sign_up()
    org = await organisation(p, name)
    sector = (await sql("select id from sectors where code = 'logistics'"))[0]["id"]
    await p.patch(f"/organisations/{org}/company", {"tagline": "Trucks that arrive", "description": "We move goods by road.", "sectors": [str(sector)], "company_types": ["logistics"]})
    if publish:
        await p.post(f"/organisations/{org}/company/publish", {"published": True})
    return p, org


async def send(p, org: str, *codes: str, **kw) -> None:
    for c in codes:
        await p.put(f"/organisations/{org}/transport/papers/{c}", {"details": "See the number on the letter.", "number": "ZA-77", **kw})


async def confirm(reviewer, org: str, **kw) -> None:
    for x in await reviewer.get("/desk/transport"):
        if x["organisation_id"] == org:
            await reviewer.post(f"/desk/transport/{x['id']}", {"approve": True, "note": "Confirmed by phone", "source": "The register", "confirmed_until": YEAR, "version": x["created_at"], **kw})


@pytest.fixture
async def reviewer():
    return await staff("reviewer")


async def test_an_advert_waits_for_every_paper_and_then_everybody_finds_it(anon, reviewer):
    p, org = await hauler()
    t = await p.post(f"/organisations/{org}/transport/services", advert())
    assert t["live"] is False
    await send(p, org, *ROAD[:3])
    await confirm(reviewer, org)
    mine = await p.get(f"/organisations/{org}/transport")
    assert mine["services"][0]["missing"] == ["za_injury"] and (await anon.call("GET", f"/transport/{t['id']}")).status_code == 404
    page = await anon.get(f"/companies/{(await sql('select slug from company_profiles where organisation_id = %(o)s', o=org))[0]['slug']}")
    assert page["transport"]["services"] == [] and len(page["transport"]["papers"]) == 3
    await send(p, org, "za_injury", applies=False, details="I drive alone and employ nobody.")
    await confirm(reviewer, org)
    seen = await anon.get(f"/transport/{t['id']}")
    assert [x["code"] for x in seen["papers"]] == list(ROAD) and seen["papers"][3]["applies"] is False and "SATAWU" in seen["papers"][2]["law"]
    assert "ZA-77" not in str(seen) and "I drive alone" not in str(seen)  # what the company wrote stays private
    assert t["id"] in [x["id"] for x in (await anon.get("/transport?from=durban&to=johannes"))["items"]]
    assert (await p.get(f"/organisations/{org}/posts"))["items"][0]["status"] == "published"


async def test_search_by_route_load_and_goods(anon, reviewer):
    p, org = await hauler("Search Haulage")
    await send(p, org, *ROAD)
    await confirm(reviewer, org)
    one = (await p.post(f"/organisations/{org}/transport/services", advert(from_place="Upington", to_place="Kimberley", max_load_tonnes=12, goods=["refrigerated"])))["id"]
    both = (await p.post(f"/organisations/{org}/transport/services", advert(from_place="Upington", to_place="Kimberley", both_ways=True, max_load_tonnes=30)))["id"]

    async def found(q: str) -> set[str]:
        return {x["id"] for x in (await anon.get(f"/transport?{q}"))["items"]}
    assert await found("from=upington") == {one, both} and await found("from=Kimberley&to=Upington") == {both}
    assert await found("from=upington&tonnes=20") == {both} and await found("from=upington&goods=refrigerated") == {one}
    assert await found("from=upington&mode=rail") == set() == await found("from=upington&dangerous=true") and await found("from=%25%25") == set()
    assert (await anon.call("GET", "/transport?tonnes=NaN")).status_code == 422


async def test_borders_dangerous_goods_and_trains_ask_for_more(anon, reviewer):
    p, org = await hauler("Border Haulage")
    await send(p, org, *ROAD)
    await confirm(reviewer, org)
    make = f"/organisations/{org}/transport/services"
    await p.post(make, advert(to_place="Lusaka", to_country="ZM", through=["ZW", "ZA"]))
    await p.post(make, advert(dangerous_goods=True))
    await p.post(make, advert(mode="rail"))
    await p.post(make, advert(through=["LS"]))
    rows = (await p.get(f"/organisations/{org}/transport"))["services"]
    assert [x["missing"] for x in rows] == [["za_border", "za_bond"], ["za_dangerous_road"], ["za_rail_permit", "za_rail_access", "za_rail_labour"], ["za_border", "za_bond"]] and rows[0]["through"] == ["ZW"]
    assert not any(x["open"] for x in rows)
    await send(p, org, *RAIL[:2], "za_border")
    await send(p, org, "za_rail_labour", "za_bond", applies=False)
    await confirm(reviewer, org)
    assert [x["open"] for x in (await p.get(f"/organisations/{org}/transport"))["services"]] == [True, False, True, True]
    for code in ("za_rail_permit", "za_dangerous_road"):  # nobody may say that these do not apply
        assert (await p.call("PUT", f"/organisations/{org}/transport/papers/{code}", {"details": "Not for us", "applies": False})).status_code == 422
    # Goods between two places inside a foreign country.
    assert (await p.call("POST", make, advert(from_country="ZM", to_country="ZM"))).json()["error"]["fields"].keys() == {"to_country"}
    assert (await p.call("POST", make, advert(to_country="CN"))).status_code == 422


async def test_rules_must_be_agreed_to_and_the_page_must_be_public(anon, reviewer):
    p, org = await hauler("Quiet Haulage", publish=False)
    make = f"/organisations/{org}/transport/services"
    assert (await p.call("POST", make, advert(promise=False))).json()["error"]["fields"].keys() == {"promise"}
    await p.post(make, advert(promise=False, is_public=False))
    await send(p, org, *ROAD)
    await confirm(reviewer, org)
    t = await p.post(make, advert())
    assert t["live"] is False
    await p.post(f"/organisations/{org}/company/publish", {"published": True})
    assert (await anon.get(f"/transport/{t['id']}"))["company"] == "Quiet Haulage"
    async with transaction() as db:
        await db.run("update feature_flags set enabled = false where key = 'transport'")
    try:
        assert (await anon.call("GET", "/transport")).status_code == 404
    finally:
        async with transaction() as db:
            await db.run("update feature_flags set enabled = true where key = 'transport'")


async def test_a_renewal_keeps_the_advert_and_an_ended_or_withdrawn_paper_hides_it(anon, reviewer):
    from app.jobs import reminders
    p, org = await hauler("Renewal Haulage")
    await send(p, org, *ROAD)
    await confirm(reviewer, org)
    t = (await p.post(f"/organisations/{org}/transport/services", advert()))["id"]

    async def live() -> bool:
        return (await anon.call("GET", f"/transport/{t}")).status_code == 200
    await sql("update transport_papers set confirmed_until = current_date + 9 where organisation_id = %(o)s and requirement_code = 'za_council' returning id", o=org)
    await reminders()
    assert [n["title"] for n in await sql("select title from notifications where title like 'Registration with the road%%' and user_id = %(u)s", u=p.id)]
    await send(p, org, "za_council", number="ZA-78")
    await send(p, org, "za_council", number="ZA-79")  # a correction replaces the one that waits
    assert await live() and [x["number"] for x in await reviewer.get("/desk/transport") if x["organisation_id"] == org] == ["ZA-79"]
    await confirm(reviewer, org)
    assert await live() and len(await sql("select 1 from transport_papers where organisation_id = %(o)s and requirement_code = 'za_council' and status = 'replaced'", o=org)) == 1
    x = next(x for x in await reviewer.get("/desk/transport?status=confirmed") if x["organisation_id"] == org and x["number"] == "ZA-79")
    await reviewer.post(f"/desk/transport/{x['id']}", {"approve": False, "note": "The council says this ended", "version": x["created_at"]})
    assert not await live()
    await send(p, org, "za_council")
    await confirm(reviewer, org)
    assert await live()
    await sql("update transport_papers set confirmed_until = current_date - 1 where organisation_id = %(o)s and requirement_code = 'za_operator' returning id", o=org)
    assert not await live()


async def test_reviewers_need_a_source_a_date_and_the_newest_paper_and_never_check_themselves(reviewer):
    p, org = await hauler("Careful Haulage")
    await send(p, org, "za_operator", valid_until=str(date.today() + timedelta(days=20)))
    x = next(x for x in await reviewer.get("/desk/transport") if x["organisation_id"] == org)
    good = {"approve": True, "note": "Confirmed by phone", "source": "The register", "confirmed_until": str(date.today() + timedelta(days=20)), "version": x["created_at"]}
    for bad in ({"source": None}, {"confirmed_until": None}, {"confirmed_until": str(date.today())}, {"confirmed_until": YEAR}):
        assert (await reviewer.call("POST", f"/desk/transport/{x['id']}", good | bad)).status_code == 422, bad
    await send(p, org, "za_operator", valid_until=str(date.today() + timedelta(days=20)))
    assert (await reviewer.call("POST", f"/desk/transport/{x['id']}", good)).json()["error"]["code"] == "changed"
    x = next(x for x in await reviewer.get("/desk/transport") if x["organisation_id"] == org)
    async with transaction() as db:
        await db.insert("organisation_members", organisation_id=org, user_id=reviewer.id)
    assert (await reviewer.call("POST", f"/desk/transport/{x['id']}", good | {"version": x["created_at"]})).status_code == 403


async def test_who_may_see_and_do_what(reviewer):
    p, org = await hauler("Private Haulage")
    await send(p, org, "za_operator")
    reader, stranger = await member(p, org, "readonly"), await sign_up()
    can_read = (await sql("select 1 from role_permissions where role_code = 'readonly' and permission_code = 'docs.read'")) != []
    seen = await reader.get(f"/organisations/{org}/transport")
    assert (seen["needs"][0]["paper"] is not None) == can_read and not seen["can_edit"]
    for method, path, body in (("GET", "", None), ("POST", "/services", advert()), ("PUT", "/papers/za_operator", {"details": "Something else"})):
        assert (await stranger.call(method, f"/organisations/{org}/transport{path}", body)).status_code == 404
        if body:
            assert (await reader.call(method, f"/organisations/{org}/transport{path}", body)).status_code == 403
    async with transaction() as db:  # row-level security says the same when the code forgets to ask
        await db.become_user(stranger.id, False)
        assert not await db.all("select 1 from transport_papers") and not await db.all("select 1 from transport_services")


async def test_every_paper_has_a_current_rule_with_its_official_page(anon):
    r = await anon.get("/transport/rules")
    codes = {x["code"] for x in r["rules"]}
    assert {x["rule_code"] for x in r["papers"]} <= codes and all(x["source_url"].startswith("https://") for x in r["rules"])
    assert (await anon.get("/transport/rules?country_code=KE"))["papers"] == []


async def test_no_country_is_open_before_its_rules_are_written(anon, reviewer):
    p, org = await hauler("Lists Haulage")
    await send(p, org, *ROAD)
    await confirm(reviewer, org)
    t = (await p.post(f"/organisations/{org}/transport/services", advert()))["id"]
    async with transaction() as db:
        await db.run("update transport_requirements set active = false")
    try:
        assert (await anon.call("GET", f"/transport/{t}")).status_code == 404
    finally:
        async with transaction() as db:
            await db.run("update transport_requirements set active = true")


async def test_a_reviewer_for_one_office_sees_only_the_papers_of_its_countries(reviewer):
    p, org = await hauler("Region Haulage")
    await send(p, org, "za_operator")
    here, away = await staff("reviewer", office=await make_office("ZA")), await staff("reviewer", office=await make_office("KE"))
    paper = next(x for x in await here.get("/desk/transport") if x["organisation_id"] == org)
    assert not [x for x in await away.get("/desk/transport") if x["organisation_id"] == org] and (await away.get("/admin/dashboard"))["queues"]["transport"] == 0
    decision = {"approve": True, "note": "Confirmed by phone", "source": "The register", "confirmed_until": YEAR, "version": paper["created_at"]}
    assert (await away.call("POST", f"/desk/transport/{paper['id']}", decision)).status_code == 404
    async with transaction() as db:
        await db.become_user(away.id, True)
        assert not await db.val("select count(*) from transport_papers where organisation_id = %(o)s", o=org)
    await here.post(f"/desk/transport/{paper['id']}", decision)
    assert (await (await staff("support")).call("GET", "/desk/transport")).status_code == 403


async def test_air_cargo_needs_the_licence_for_its_own_kind_of_flight(anon, reviewer):
    p, org = await hauler("Sky Cargo")
    make = f"/organisations/{org}/transport/services"
    home = await p.post(make, advert(mode="air", title="Cargo flights to Cape Town", to_place="Cape Town"))
    away = await p.post(make, advert(mode="air", title="Cargo flights to Dubai", from_place="Johannesburg", to_place="Dubai", to_country="AE", dangerous_goods=True))
    every = ["za_injury", "za_air_certificate", "za_air_cargo", "za_air_labour"]
    rows = {x["id"]: x for x in (await p.get(f"/organisations/{org}/transport"))["services"]}
    assert set(rows[home["id"]]["missing"]) == {*every, "za_air_licence"} and set(rows[away["id"]]["missing"]) == {*every, "za_air_international", "za_air_dangerous", "za_air_reports"}
    needs = {n["code"]: n for n in (await p.get(f"/organisations/{org}/transport"))["needs"]}
    assert needs["za_air_licence"]["used"] and needs["za_air_reports"]["used"] and not needs["za_ship"]["used"] and not needs["za_operator"]["used"]
    await send(p, org, *every, "za_air_licence")
    await confirm(reviewer, org)
    assert (await anon.call("GET", f"/transport/{away['id']}")).status_code == 404  # the licence for flights at home does not open the border
    seen = await anon.get(f"/transport/{home['id']}")
    assert "za_air_licence" in [x["code"] for x in seen["papers"]] and [x["id"] for x in (await anon.get("/transport?mode=air"))["items"]] == [home["id"]]
    await send(p, org, "za_air_international", "za_air_dangerous", "za_air_reports")
    await confirm(reviewer, org)
    assert (await anon.get(f"/transport/{away['id']}"))["to_country"] == "AE"


async def test_ships_and_people_and_routes_that_do_not_fit(anon, reviewer):
    p, org = await hauler("Cape Lines")
    make = f"/organisations/{org}/transport/services"

    async def wrong(**kw) -> set[str]:
        r = await p.call("POST", make, advert(**kw))
        assert r.status_code == 422, kw
        return set(r.json()["error"]["fields"])
    assert await wrong(mode="sea", from_country="CN", to_country="IN") == {"to_country"}      # no end in Africa
    assert await wrong(mode="sea", from_country="AQ") == {"from_country"} == await wrong(mode="road", from_country="CN")
    assert await wrong(mode="sea", from_country="MZ", to_country="MZ") == {"to_country"}      # along the coast of another country
    assert await wrong(mode="sea", goods=["people"]) == {"goods"} == await wrong(mode="sea", goods=[]) == await wrong(mode="storage", goods=[])
    assert await wrong(mode="air", to_place=None) == {"to_place"}
    assert (await p.post(make, advert(mode="air", goods=["people"], frequency="on_request")))["live"] is False
    t = await p.post(make, advert(mode="sea", title="Containers to Mombasa", to_place="Mombasa", to_country="KE", through=["MZ", "TZ"], goods=["containers"]))
    await send(p, org, "za_ship", "za_crew", "za_sea_reports", "za_injury")
    await confirm(reviewer, org)
    assert (await anon.get(f"/transport/{t['id']}"))["through"] == ["MZ", "TZ"]


async def test_work_at_one_place_keeps_that_place_and_says_which_countries_it_serves(anon, reviewer):
    p, org = await hauler("Gateway Forwarders")
    make = f"/organisations/{org}/transport/services"
    here = {"from_place": "Durban harbour", "to_place": None, "to_country": None, "both_ways": True, "goods": []}
    assert (await p.call("POST", make, advert(mode="clearing", **here | {"from_country": "ZM"}))).json()["error"]["fields"].keys() == {"from_country"}
    ids = {m: (await p.post(make, advert(mode=m, **here | kw)))["id"] for m, kw in {"clearing": {}, "forwarding": {"through": ["CN", "ZM"]}, "storage": {"goods": ["general"]}, "port": {}, "airport": {}, "repair": {}}.items()}
    rows = {x["mode"]: x for x in (await p.get(f"/organisations/{org}/transport"))["services"]}
    assert {m: set(x["missing"]) - {"za_injury"} for m, x in rows.items()} == {"clearing": {"za_clearing"}, "forwarding": {"za_forwarding", "za_forwarding_clearing"}, "storage": {"za_storage"}, "port": {"za_port", "za_port_labour"},
                                                                              "airport": {"za_airport", "za_airport_cargo", "za_airport_labour"}, "repair": {"za_repair"}}
    assert all(x["to_place"] == "Durban harbour" and not x["both_ways"] for x in rows.values())
    for code in ("za_clearing", "za_port", "za_repair"):  # nobody may say that these do not apply
        assert (await p.call("PUT", f"/organisations/{org}/transport/papers/{code}", {"details": "Not for us", "applies": False})).status_code == 422
    await send(p, org, "za_injury", "za_clearing", "za_forwarding", "za_forwarding_clearing")
    await confirm(reviewer, org)
    assert [x["id"] for x in (await anon.get("/transport?mode=forwarding&country=ZM"))["items"]] == [ids["forwarding"]]
    assert {x["mode"] for x in (await anon.get("/transport?from=durban%20harb"))["items"]} == {"clearing", "forwarding"}


async def test_every_kind_of_work_has_a_list_of_papers(anon):
    from typing import get_args

    from app.routers.transport import Mode
    always = {x["mode"] for x in (await anon.get("/transport/rules"))["papers"] if x["applies"] == "always"}
    assert set(get_args(Mode)) <= always


async def test_a_carrier_may_name_guarded_goods_but_never_sell_them():
    p, org = await hauler("Careful Haulage")
    make = f"/organisations/{org}/transport/services"
    for text in ("We move explosives with a permit, and detonators on a second truck.", "Gold ore concentrate from the mine to the smelter.", "Rough diamonds under guard. We never sell or buy what we carry.", "Uranium ore in sealed containers, for buyers with a licence."):
        assert (await p.call("POST", make, advert(description=text))).status_code == 201, text
    for text in ("Gold bars for sale, collected from our depot.", "We sell dynamite and deliver it.", "Rough diamonds, priced per carat.", "Diesel allocation ready at the Rotterdam tank farm."):
        r = await p.call("POST", make, advert(description=text))
        assert r.status_code == 422 and "description" in r.text, text
    t = (await p.post(make, advert()))["id"]
    assert (await p.call("PUT", f"{make}/{t}", advert(title="Gold bars for sale"))).status_code == 422
