"""Every African country can be chosen, for a person and for a business. Rules that hold for one country stay where they are."""
import pytest

from app.africa import AFRICA, REGION_OF
from app.importers import country_figures

from .conftest import organisation, sign_up, sql, staff

CODES = sorted(c for r in AFRICA.values() for c in r)


async def province(name="Gauteng"):
    return str((await sql("select id from country_regions where name = %(n)s", n=name))[0]["id"])


async def test_the_list_is_complete_and_has_regions(anon):
    listed = (await anon.get("/meta"))["countries"]
    assert sorted(c["code"] for c in listed) == CODES and len(listed) == 55
    assert all(c["region"] == REGION_OF[c["code"]] and c["name"] and len(c["currency"]) == 3 for c in listed)
    # The database and the code give each country the same name and money.
    assert {c["code"]: (c["name"], c["currency"]) for c in listed} == {c: AFRICA[REGION_OF[c]][c][:2] for c in CODES}


async def test_people_and_businesses_join_from_any_country(anon):
    p = await sign_up()
    owner = p
    await p.patch("/me", {"country_code": "RW"})
    assert (await p.get("/me"))["profile"]["country_code"] == "RW"
    for i, code in enumerate(CODES):
        owner = await sign_up() if i % 5 == 0 else owner  # one person opens at most five a day
        org = await organisation(owner, country_code=code, city="Main Town")
        o, c = await owner.get(f"/organisations/{org}"), await owner.get(f"/organisations/{org}/company")
        assert o["country_code"] == code and not o["international"] and c["city"] == "Main Town" and c["operating_countries"] == [code]


async def test_staff_can_close_a_country_and_existing_accounts_stay():
    boss, early, late = await staff("super_admin"), await sign_up(), await sign_up()
    org = await organisation(early, country_code="TG")
    try:
        await boss.put("/admin/countries/TG", {"status": "paused"})
        r = await late.call("POST", "/organisations", {"name": "Late", "kind": "registered", "country_code": "TG"})
        assert r.status_code == 422 and "country_code" in r.json()["error"]["fields"]
        assert (await early.get(f"/organisations/{org}"))["status"] == "active"
    finally:
        await boss.put("/admin/countries/TG", {"status": "planned"})
    await organisation(late, country_code="TG")


@pytest.mark.parametrize("code", ["XX", "za", "", "FR0"])
async def test_an_unknown_country_is_refused(code):
    p = await sign_up()
    assert (await p.call("POST", "/organisations", {"name": "Nowhere", "kind": "registered", "country_code": code})).status_code == 422
    if code:
        assert (await p.call("PATCH", "/me", {"country_code": code})).status_code == 422


async def test_a_province_belongs_to_its_country():
    p, gauteng = await sign_up(), await province()
    r = await p.call("POST", "/organisations", {"name": "Mixed", "kind": "registered", "country_code": "KE", "region_id": gauteng})
    assert r.status_code == 422 and "region_id" in r.json()["error"]["fields"]
    here, there = await organisation(p, region_id=gauteng, city="Soweto"), await organisation(p, country_code="KE")
    assert (await p.get(f"/organisations/{here}/company"))["region_id"] == gauteng
    assert (await p.call("PATCH", f"/organisations/{there}/company", {"region_id": gauteng})).status_code == 422
    await p.patch("/me", {"country_code": "ZA", "region_id": gauteng})
    assert (await p.call("PATCH", "/me", {"country_code": "KE", "region_id": gauteng})).status_code == 422
    await p.patch("/me", {"country_code": "KE"})  # moving away leaves the province behind
    assert (await p.get("/me"))["profile"]["region_id"] is None


async def test_rules_of_one_country_do_not_open_in_another():
    p = await sign_up()
    org = await organisation(p, country_code="KE", company_types=["logistics"])
    assert (await p.get(f"/organisations/{org}/transport"))["needs"] == []
    start = (await p.get(f"/organisations/{org}/sales/details"))["start"]
    assert start["currency"] == "KES" and start["vat_rate"] is None  # never South Africa's VAT


async def test_the_world_bank_is_asked_for_every_country_and_ours_are_kept(monkeypatch):
    asked = []

    class Answer:
        def raise_for_status(self): ...
        def json(self): return [{}, [{"country": {"id": c}, "indicator": {"id": "SP.POP.TOTL"}, "date": "2025", "value": 5} for c in ("KE", "TD", "FR", "1W")]]

    async def get(client, url, params):
        asked.append(url)
        return Answer()

    monkeypatch.setattr(country_figures, "get", get)
    await sql("update feature_flags set enabled = true where key = 'country_figures' returning key")
    await sql("delete from country_indicators returning code")
    await country_figures.update()
    assert all("/country/all/" in u for u in asked)  # a long list of codes is refused
    assert {r["country_code"] for r in await sql("select distinct country_code from country_indicators")} == {"KE", "TD"}
