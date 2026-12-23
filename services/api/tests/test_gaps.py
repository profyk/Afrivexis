"""Gaps to fill: every figure has a source and an end date, nothing old is shown, and only the right staff change them."""
from datetime import date, timedelta

import pytest

from app.db import transaction
from app.jobs import reminders

from .conftest import sign_up, sql, staff

SOURCE = "https://unstats.un.org/unsd/trade"


def again(days=90):
    return str(date.today() + timedelta(days=days))


@pytest.fixture(autouse=True)
async def current():
    """The figures are read on the day the tests run, however old this file is."""
    async with transaction() as db:
        await db.run("update gap_facts set checked_on = current_date, check_again_on = current_date + 90")
        await db.run("update gaps set status = 'published' where slug not like 'test-%%'")


async def sector(code):
    return str((await sql("select id from sectors where code = %(c)s", c=code))[0]["id"])


async def draft(slug, **kw):
    return {"slug": slug, "sector_id": await sector("textiles"), "country_code": "ZA", "kind": "import", "title": "Make hats", "summary": "People buy hats from far away all year.", "make": ["Sun hats"], "jobs": ["Hat makers"],
            "steps": ["Make one hat and show it to ten people."], "watch_out": "Hats go out of fashion, so make few at first.", **kw}


FIGURE = {"kind": "figure", "side": "buys", "label": "Hats bought from other countries", "amount": 1500000, "unit": "usd", "year": 2025, "source_name": "United Nations trade data", "source_url": SOURCE, "check_again_on": again(), "note": "Read from the table"}


async def test_every_published_gap_is_complete(anon):
    rows = await anon.get("/gaps")
    assert len(rows) == 14
    for r in rows:
        g = await anon.get(f"/gaps/{r['slug']}")
        assert g["figures"] and g["make"] and g["jobs"] and len(g["steps"]) >= 3 and g["watch_out"]
        assert all(f["source_url"].startswith("https://") and f["source_name"] for f in g["figures"] + g["rules"] + g["helps"])
        if g["kind"] == "import":  # it would not be a gap if the country already sold more than it buys
            sides = {s: [f["amount"] for f in g["figures"] if f["side"] == s] for s in ("buys", "sells")}
            assert sides["buys"] and all(b > s for b, s in zip(sides["buys"], sides["sells"], strict=True))


async def test_an_industry_shows_the_gaps_of_its_parts(anon):
    slugs = lambda rows: {r["slug"] for r in rows}  # noqa: E731
    assert slugs(await anon.get("/gaps", params={"sector": "textiles"})) == {"clothing", "shoes-and-bags", "wool"}
    assert {"clothing", "furniture"} <= slugs(await anon.get("/gaps", params={"sector": "manufacturing"}))
    assert slugs(await anon.get("/gaps", params={"country": "KE"})) == {"recycling", "homes"}  # figures about South Africa stay with South Africa


async def test_nothing_out_of_date_is_shown(anon):
    async with transaction() as db:
        await db.run("update gap_facts f set checked_on = current_date - 100, check_again_on = current_date - 1 from gaps g where g.id = f.gap_id and g.slug = 'wool' and f.side = 'raw'")
        await db.run("update gap_facts f set checked_on = current_date - 100, check_again_on = current_date - 1 from gaps g where g.id = f.gap_id and g.slug = 'homes' and f.kind = 'figure'")
    assert "raw" not in {f["side"] for f in (await anon.get("/gaps/wool"))["figures"]}
    assert (await anon.call("GET", "/gaps/homes")).status_code == 404  # its only figure ended
    assert "homes" not in {r["slug"] for r in await anon.get("/gaps")}


async def test_a_gap_becomes_an_idea_once(anon):
    p, other = await sign_up(), await sign_up()
    assert (await anon.call("POST", "/gaps/clothing/idea")).status_code == 401
    first = (await p.post("/gaps/clothing/idea"))["id"]
    assert (await p.post("/gaps/clothing/idea"))["id"] == first
    assert [i["name"] for i in await p.get("/impact/ideas")] == ["Make the clothes we wear"] and await other.get("/impact/ideas") == []
    assert (await p.call("POST", "/gaps/no-such-gap/idea")).status_code == 404


async def test_a_new_gap_needs_a_figure_before_it_goes_live(anon):
    writer, publisher = await staff("researcher"), await staff("chief_executive")
    gid = (await writer.post("/desk/gaps", await draft("test-hats")))["id"]
    assert (await anon.call("GET", "/gaps/test-hats")).status_code == 404
    assert (await publisher.call("PUT", f"/desk/gaps/{gid}/status", {"status": "published"})).json()["error"]["code"] == "figure_missing"
    fid = (await writer.post(f"/desk/gaps/{gid}/facts", FIGURE))["id"]
    assert (await writer.call("PUT", f"/desk/gaps/{gid}/status", {"status": "published"})).status_code == 403
    await publisher.put(f"/desk/gaps/{gid}/status", {"status": "published"})
    assert (await anon.get("/gaps/test-hats"))["figures"][0]["amount"] == 1500000
    # The person who writes may keep the figures current, but not rewrite what is already on the website.
    await writer.put(f"/desk/gaps/facts/{fid}", {**FIGURE, "amount": 1600000})
    assert (await writer.call("PUT", f"/desk/gaps/{gid}", await draft("test-hats", title="Make caps"))).status_code == 403
    await publisher.put(f"/desk/gaps/{gid}", await draft("test-hats", title="Make caps"))
    g = await anon.get("/gaps/test-hats")
    assert g["title"] == "Make caps" and g["figures"][0]["amount"] == 1600000
    await writer.call("DELETE", f"/desk/gaps/facts/{fid}?note=Wrong+table", ok=200)
    assert (await anon.call("GET", "/gaps/test-hats")).status_code == 404


@pytest.mark.parametrize("wrong", [{"source_url": "http://example.com"}, {"check_again_on": again(900)}, {"check_again_on": again(-1)}, {"amount": None}, {"unit": None}, {"unit": "percent"}, {"year": 2100}, {"note": ""}, {"kind": "rule", "detail": None}])
async def test_a_fact_without_a_proper_source_is_refused(wrong):
    writer = await staff("content_editor")
    gid = (await sql("select id from gaps where slug = 'clothing'"))[0]["id"]
    assert (await writer.call("POST", f"/desk/gaps/{gid}/facts", {**FIGURE, **wrong})).status_code == 422


async def test_members_cannot_reach_the_desk_or_the_tables():
    member = await sign_up()
    gid = (await sql("select id from gaps where slug = 'clothing'"))[0]["id"]
    assert (await member.call("POST", "/desk/gaps", await draft("test-no"))).status_code in (403, 404)
    assert (await member.call("PUT", f"/desk/gaps/{gid}/status", {"status": "archived"})).status_code in (403, 404)
    async with transaction() as db:
        await db.run("set local role app_user")
        with pytest.raises(Exception, match="permission denied"):
            await db.run("update gap_facts set amount = 1")


async def test_keepers_are_reminded_once():
    keeper, other = await staff("researcher"), await staff("support")
    async with transaction() as db:
        await db.run("update gap_facts f set check_again_on = current_date + 10 from gaps g where g.id = f.gap_id and g.slug = 'wool'")
    await reminders()
    await reminders()
    got = await sql("select user_id from notifications where dedupe_key like 'gap:%%' and user_id = any(%(u)s::uuid[])", u=[keeper.id, other.id])
    assert [str(r["user_id"]) for r in got] == [str(keeper.id)]


async def test_the_switch_hides_the_gaps(anon):
    async with transaction() as db:
        await db.run("update feature_flags set enabled = false where key = 'gaps'")
    try:
        assert (await anon.call("GET", "/gaps")).status_code == 404
    finally:
        async with transaction() as db:
            await db.run("update feature_flags set enabled = true where key = 'gaps'")


async def test_money_lessons_are_there_with_sources(anon):
    rows = {a["slug"]: a for a in (await anon.get("/content", params={"kind": "lesson", "size": 100}))["items"]}
    assert {"set-a-price", "borrow-with-care", "how-investing-works", "spot-a-money-scam", "keep-your-savings-safe"} <= set(rows)
    for slug in ("borrow-with-care", "how-investing-works", "keep-your-savings-safe", "spot-a-money-scam"):
        assert (await anon.get(f"/content/lesson/{slug}"))["sources"], slug
