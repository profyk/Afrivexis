"""One project, everything it needs. The job may be won anywhere: nobody asks where."""
import json
from pathlib import Path

from app.forbidden import found
from app.medicine import MEDICINE
from app.supply_lists import LISTS, best

from .conftest import organisation, sign_up, sql
from .test_matching import REASONS, pair

ROAD = {"project": "Highway to Zaria", "country_code": "NG", "place": "Kano", "items": [{"title": "Cement", "amount": 200, "unit": "tonne", "sector": "building_materials"}, {"title": "Excavator hire", "kind": "service", "sector": "hire"}, {"title": "Gravel"}]}


def test_the_words_of_a_person_find_the_right_list():
    for text, code in {"I won a tender to build a new road, a highway. I need help with all equipment and supplies": "road", "We must build 3 classrooms for a school": "building", "Drill a borehole for our village": "water",
                       "Kujenga barabara mpya": "road", "Construction d'une école": "building", "Open a poultry farm with 5000 broilers": "poultry"}.items():
        assert best(text) == code, text
    assert best("Something nobody has heard of") is None


async def test_every_list_is_allowed_and_every_industry_exists():
    items = [i for x in LISTS for i in x["items"]]
    assert not [i["title"] for i in items if found(i["title"]) or MEDICINE.search(i["title"])]
    known = {r["code"] for r in await sql("select code from sectors")}
    assert {i["sector"] for i in items} | {"hire"} <= known
    assert len(json.loads((Path(__file__).parents[1] / "app" / "supply_lists.json").read_text("utf-8"))) == len(LISTS)


async def test_from_a_sentence_to_a_project(anon):
    owner, stranger = await sign_up(), await sign_up()
    org = await organisation(owner, country_code="NG")
    d = await anon.get("/supply-lists", params={"q": "I won a tender to build a road"})
    assert d["best"] == "road" and {"Cement", "Gravel", "Excavator"} <= {i["title"] for x in d["lists"] if x["code"] == "road" for i in x["items"]}
    assert (await owner.post(f"/organisations/{org}/supply", ROAD, ok=201))["added"] == 3
    assert (await owner.post(f"/organisations/{org}/supply", ROAD, ok=201))["added"] == 0  # pressed twice
    [p] = await owner.get(f"/organisations/{org}/supply")
    assert (p["project"], p["items"], p["met"]) == ("Highway to Zaria", 3, 0)
    page = await owner.get(f"/organisations/{org}/supply/project", params={"name": ROAD["project"]})
    assert {i["title"] for i in page["items"]} == {"Cement", "Excavator hire", "Gravel"} and next(i for i in page["items"] if i["title"] == "Cement")["sector_id"]
    for path in (f"/organisations/{org}/supply", f"/organisations/{org}/supply/project?name=Highway to Zaria"):
        assert (await stranger.call("GET", path)).status_code == 404
    assert (await stranger.call("POST", f"/organisations/{org}/supply", ROAD)).status_code in (403, 404)


async def test_a_wrong_line_is_named_and_nothing_is_saved():
    owner = await sign_up()
    org = await organisation(owner)
    r = await owner.call("POST", f"/organisations/{org}/supply", ROAD | {"items": [{"title": "Cement"}, {"title": "Dynamite"}]})
    assert r.status_code == 422 and "items.1" in r.text and "Dynamite" in r.text
    assert await owner.get(f"/organisations/{org}/supply") == []


async def test_the_project_shows_who_fits_each_thing_and_never_tells_them_its_name():
    farmer, buyer, factory, seller, m, n = await pair()
    await sql("update business_needs set project = 'Secret farm plan', place = 'Kano' where id = %(n)s returning id", n=n)
    page = await farmer.get(f"/organisations/{buyer}/supply/project", params={"name": "Secret farm plan"})
    assert [x["id"] for x in page["items"][0]["matches"]] == [m]
    assert "Secret" not in str(await factory.get(f"/organisations/{seller}/matches?side=seller"))


async def test_a_company_in_the_same_town_comes_first():
    farmer, buyer, _, _, m, n = await pair()
    offers = []
    for city in ("Lagos", "Kano"):
        maker = await sign_up(city)
        org = await organisation(maker, country_code="NG")
        await maker.patch(f"/organisations/{org}/company", {"tagline": "Fertiliser", "description": "We make it.", "city": city})
        await maker.post(f"/organisations/{org}/company/publish", {"published": True})
        offer = (await maker.post(f"/organisations/{org}/offerings", {"name": "NPK fertiliser", "delivers_to": ["NG"], "lawful": True}))["id"]
        [row] = await sql("""insert into business_matches (need_id, buyer_org, seller_org, offer_kind, offer_id, points, closeness, reasons, rules_version, need_version, near)
            values (%(n)s, %(b)s, %(s)s, 'product', %(f)s, 80, 'close', %(r)s::jsonb, 1, 1, 'country') returning id""", n=n, b=buyer, s=org, f=offer, r=REASONS)
        offers.append(str(row["id"]))
    await sql("update business_needs set place = 'Kano, near the airport' where id = %(n)s returning id", n=n)
    items = (await farmer.get(f"/organisations/{buyer}/matches"))["items"]
    assert [x["id"] for x in items] == [offers[1], offers[0], m] and [x["same_town"] for x in items] == [True, False, False]
