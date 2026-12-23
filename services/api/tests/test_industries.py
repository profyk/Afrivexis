"""Industry pages: one structure for every industry, sourced facts that expire, links both ways, and a person who looks at health and money offers first."""
from datetime import date, timedelta
from uuid import uuid4

import pytest

from app.errors import ApiError
from app.medicine import refuse_medicine

from .conftest import listing, organisation, sign_up, sql, staff
from .test_international import approve, sector

LATER = str(date.today() + timedelta(days=90))


async def shop(name, code, more=()):
    owner = await sign_up(name)
    org = await organisation(owner, name)
    await owner.patch(f"/organisations/{org}/company", {"tagline": "We supply", "description": "We supply good things.", "sectors": [await sector(c) for c in (code, *more)]})
    await owner.post(f"/organisations/{org}/company/publish", {"published": True})
    return owner, org


async def offer(owner, org, code=None, **kw):
    return (await owner.post(f"/organisations/{org}/offerings", {"kind": "product", "name": "Hospital bed", "description": "Steel frame with wheels.", "condition": "new", "sector_id": await sector(code) if code else None, **kw}))["id"]


async def test_every_industry_opens_and_belongs_to_a_group(anon):
    all_ = (await anon.get("/meta"))["sectors"]
    assert {"aviation", "maritime", "water", "sanitation", "fishing", "forestry", "waste", "vehicles", "media", "personal"} <= {s["code"] for s in all_}
    parents = {s["id"]: s for s in all_ if not s["parent_id"]}
    for s in all_:
        page = await anon.get(f"/sectors/{s['code']}")
        assert page["name"] == s["name"] and page["area"], s["code"]
        assert not s["parent_id"] or s["area"] == parents[s["parent_id"]]["area"], s["code"]
        assert all(f["source_url"].startswith("https://") and f["source_name"] and f["checked_on"] for f in page["facts"]), s["code"]
    assert all([(await anon.get(f"/sectors/{s['code']}"))["intro"] for s in parents.values()])


async def test_an_industry_shows_its_companies_products_work_and_money(anon):
    owner, org = await shop("Blue Pump Works", "boreholes")
    pid = await offer(owner, org, "boreholes", name="Solar borehole pump")
    water = await sector("water")
    desk = await staff("researcher"), await staff("reviewer")
    work, money = await listing(*desk, title="Drill three boreholes"), await listing(*desk, title="Grant for clean water", category="funding", type="grant")
    for o in (work, money):
        await sql("insert into opportunity_sectors (opportunity_id, sector_id) values (%(o)s, %(s)s) returning 1", o=o, s=water)
    page = await anon.get("/sectors/water")
    assert "Blue Pump Works" in [c["name"] for c in page["companies"]["items"]] and pid in [p["id"] for p in page["products"]["items"]]
    assert str(work) in [o["id"] for o in page["opportunities"]["items"]] and str(money) not in [o["id"] for o in page["opportunities"]["items"]]
    assert [o["id"] for o in page["funding"]["items"]] == [str(money)]
    assert "agriculture" in [x["code"] for x in page["needed_by"]] and "energy" in [x["code"] for x in page["needs"]]
    assert (await anon.call("GET", "/sectors/nothing_here")).status_code == 404


async def test_a_fact_disappears_when_nobody_read_it_again(anon):
    officer = await staff("super_admin")
    body = {"sector_id": await sector("water"), "kind": "law", "country_code": "ZA", "title": "A made-up rule for the test", "body": "It only exists in this test.", "source_name": "Test office", "source_url": "https://example.org/rule", "check_again_on": LATER, "note": "Read today"}
    fid = (await officer.post("/admin/industry-facts", body))["id"]

    async def shown(code="water"):
        return body["title"] in [f["title"] for f in (await anon.get(f"/sectors/{code}"))["facts"]]
    assert await shown() and await shown("sanitation") and not await shown("mining")
    assert body["title"] not in [f["title"] for f in (await anon.get("/sectors/water?country=KE"))["facts"]]
    await officer.put(f"/admin/industry-facts/{fid}", {**body, "active": False})
    assert not await shown()
    await officer.put(f"/admin/industry-facts/{fid}", body)
    await sql("update sector_facts set checked_on = current_date - 90, check_again_on = current_date - 1 where id = %(f)s returning 1", f=fid)
    assert not await shown()
    assert next(f for f in (await officer.get("/admin/industries"))["facts"] if f["id"] == fid)["late"]
    for bad in ({"source_url": "http://example.org"}, {"check_again_on": str(date.today())}, {"check_again_on": str(date.today() + timedelta(days=800))}, {"country_code": "FR"}):
        assert (await officer.call("POST", "/admin/industry-facts", {**body, **bad})).status_code == 422, bad
    for other in (await sign_up(), await staff("moderator")):
        assert (await other.call("POST", "/admin/industry-facts", body)).status_code in (403, 404)


async def test_staff_add_an_industry_without_code(anon):
    boss, code = await staff("super_admin"), f"space_{uuid4().hex[:6]}"
    sid = (await boss.post("/admin/sectors", {"code": code, "name": "Space", "keywords": [], "status": "active", "parent_id": await sector("ict")}))["id"]
    assert (await anon.get(f"/sectors/{code}"))["area"] == "services"
    assert (await boss.call("POST", "/admin/sectors", {"code": code + "x", "name": "Too deep", "keywords": [], "status": "active", "parent_id": sid})).status_code == 422
    assert (await boss.call("POST", "/admin/sectors", {"code": "Not A Code", "name": "x", "keywords": [], "status": "active"})).status_code == 422
    energy = await sector("energy")
    await boss.put(f"/admin/sectors/{sid}/needs/{energy}", {"why": "Ground stations need power."})
    assert [x["code"] for x in (await anon.get(f"/sectors/{code}"))["needs"]] == ["energy"] and code in [x["code"] for x in (await anon.get("/sectors/energy"))["needed_by"]]
    door = {"label": "Learn", "text": "Short lessons", "path": "/learn"}
    d = (await boss.post(f"/admin/sectors/{sid}/doors", door))["id"]
    assert (await boss.call("POST", f"/admin/sectors/{sid}/doors", door)).status_code == 409
    for bad in ("https://example.org", "//example.org", "/a b", "learn"):
        assert (await boss.call("POST", f"/admin/sectors/{sid}/doors", {**door, "path": bad})).status_code == 422, bad
    await boss.put(f"/admin/sectors/{sid}/doors/{d}", {**door, "path": "/guides"})
    assert "/guides" in [x["path"] for x in (await anon.get(f"/sectors/{code}"))["tools"]]
    await boss.delete(f"/admin/sectors/{sid}/doors/{d}")
    await boss.delete(f"/admin/sectors/{sid}/needs/{energy}")
    assert (await anon.get(f"/sectors/{code}"))["needs"] == []
    p = await sign_up()
    assert (await p.call("PUT", f"/admin/sectors/{sid}/needs/{energy}", {"why": "I want this."})).status_code == 404
    await sql("delete from sectors where id = %(s)s returning 1", s=sid)


async def test_a_door_closes_with_its_feature(anon):
    paths = [x["path"] for x in (await anon.get("/sectors/logistics"))["tools"]]
    assert "/transport" in paths
    doors = [x["path"] for x in (await anon.get("/sectors/aviation"))["tools"]]
    assert len(doors) == len(set(doors)) and doors[0] == "/transport?mode=air" and "/transport" in doors
    try:
        await sql("update feature_flags set enabled = false where key in ('transport', 'industry_guides') returning 1")
        page = await anon.get("/sectors/logistics")
        assert "/transport" not in [x["path"] for x in page["tools"]] and page["facts"] == [] == page["needs"]
    finally:
        await sql("update feature_flags set enabled = true where key in ('transport', 'industry_guides') returning 1")


async def test_health_and_money_offers_wait_for_a_person(anon):
    owner, org = await shop("Care Beds", "health")
    pid = await offer(owner, org, "health")
    trick = await offer(owner, org, "furniture", name="Bed sold as furniture")   # another industry does not skip the check
    service = await offer(owner, org, kind="service", name="Bed repairs", condition=None)
    assert (await anon.get("/companies/care-beds"))["offerings"] == []
    assert (await anon.call("GET", f"/products/{pid}")).status_code == 404 == (await anon.call("GET", f"/products/{trick}")).status_code
    editor = await staff("reviewer")
    rows = {x["id"]: x for x in await editor.get("/desk/products?origin=africa")}
    assert {pid, trick, service} <= set(rows) and rows[pid]["look_for"] and rows[pid]["open"] and pid not in [x["id"] for x in await editor.get("/desk/products?origin=international")]
    await approve(pid, editor)
    await approve(service, editor)
    page = await anon.get(f"/products/{pid}")
    assert page["sector_caution"].startswith("Medicine is never sold") and page["looked_at"]
    co = await anon.get("/companies/care-beds")
    assert {x["id"] for x in co["offerings"]} == {pid, service} and co["sector_cautions"][0]["name"] == "Health and medicine"
    told = (await owner.get("/me/notifications"))["items"][0]
    assert told["link"].endswith("/company") and "Buyers can see it now" in told["body"]
    await owner.put(f"/organisations/{org}/offerings/{pid}", {"kind": "product", "name": "Another thing", "description": "Changed.", "condition": "new", "sector_id": await sector("health")})
    assert (await anon.call("GET", f"/products/{pid}")).status_code == 404
    row = next(x for x in await editor.get("/desk/products") if x["id"] == trick)
    await editor.post(f"/desk/products/{trick}", {"approve": False, "note": "Choose the right industry", "version": row["updated_at"]})
    mine = {x["id"]: x for x in (await owner.get(f"/organisations/{org}/company"))["offerings"]}
    assert mine[trick]["review_status"] == "refused" and mine[trick]["review_note"] == "Choose the right industry"


async def test_public_offers_are_held_when_a_look_becomes_needed(anon):
    owner, org = await shop("Busy Desks", "furniture")
    pid = await offer(owner, org, "furniture", name="Office desk")
    await anon.get(f"/products/{pid}")
    await owner.patch(f"/organisations/{org}/company", {"sectors": [await sector("furniture"), await sector("banking") if await sql("select 1 from sectors where code = 'banking'") else await sector("finance_services")]})
    assert (await anon.call("GET", f"/products/{pid}")).status_code == 404
    boss, (other, org2) = await staff("super_admin"), await shop("Fast Tyres", "vehicle_repair")
    tyre, sid = await offer(other, org2, "vehicle_repair", name="Truck tyre"), await sector("vehicles")
    page = {"intro": "Vehicles.", "featured": False, "area": "move"}
    try:
        assert (await boss.call("PUT", f"/admin/sectors/{sid}/page", {**page, "check_first": True})).status_code == 422
        assert (await boss.put(f"/admin/sectors/{sid}/page", {**page, "check_first": True, "check_guide": "Refuse worn tyres."}))["held"] >= 1
        assert (await anon.call("GET", f"/products/{tyre}")).status_code == 404
    finally:
        await boss.put(f"/admin/sectors/{sid}/page", {**page, "intro": "Find vehicles, parts, tyres and workshops for your business."})
    editor = await staff("content_editor")
    r = await editor.call("PUT", f"/admin/sectors/{await sector('health')}/page", {"intro": "x", "featured": True, "area": "people"})
    assert r.status_code in (403, 404)   # wording is theirs, taking a warning away is not
    assert (await anon.get("/sectors/health"))["caution"]


async def test_a_register_needs_a_name_and_an_address():
    boss = await staff("super_admin")
    q = {"sector_id": await sector("tourism"), "key": f"licence_{uuid4().hex[:8]}", "label": "Licence", "kind": "text"}
    assert (await boss.call("POST", "/admin/sector-fields", {**q, "register_name": "The register"})).status_code == 422
    assert (await boss.post("/admin/sector-fields", {**q, "active": False, "register_name": "The register", "register_url": "https://example.org"}))["id"]


@pytest.mark.parametrize(("name", "about", "ok"), [("Ozempic pens", "", False), ("Slimming tablets", "", False), ("Herbal tea", "Cures cancer in two weeks", False), ("Insulin, 10 ml", "", False), ("Penicillin", None, False),
                                                    ("Vaccine fridge", "Keeps vaccines and insulin cold.", True), ("Pill bottles", "", True), ("Medicine trolley", "", True), ("Clinic bed", "For clinics", True), ("Vaccine transport", "", True)])
def test_medicine_is_refused_and_equipment_is_not(name, about, ok):
    if ok:
        return refuse_medicine(name, about)
    with pytest.raises(ApiError):
        refuse_medicine(name, about)


async def test_medicine_cannot_hide_in_another_industry():
    owner, org = await shop("Corner Shop", "retail")
    r = await owner.call("POST", f"/organisations/{org}/offerings", {"kind": "product", "name": "Tramadol", "condition": "new", "sector_id": await sector("retail")})
    assert r.status_code == 422 and "licensed pharmacy" in r.text


@pytest.mark.parametrize("table", ["sector_facts", "sector_links", "sector_tools"])
async def test_nobody_writes_facts_past_the_backend(table):
    assert (await sql(f"select has_table_privilege('app_user', 'app.{table}', 'insert') as w, has_table_privilege('app_user', 'app.{table}', 'select') as r"))[0] == {"w": False, "r": True}  # noqa: S608
