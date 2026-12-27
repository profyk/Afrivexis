"""The news feed: everything new, mixed so that no kind and no merchant fills it, and nothing in it that the public may not see."""
import uuid
from collections import Counter
from datetime import UTC, date, datetime, timedelta

import pytest

from app import feed
from app.db import transaction

from .conftest import listing, organisation, sign_up, sql, staff
from .test_farming import farmer, harvest

NOW = datetime(2027, 1, 10, 12, tzinfo=UTC)
NEWS = {"title": "New rail link opens to the port", "source_name": "Example Daily", "url": "https://example.org/rail", "why": "Moving goods to the port may cost less.", "country_code": "ZA", "happened_on": str(date.today())}
OK = {"live": True, "read_it": True, "note": "Read the article, it says the same"}


@pytest.fixture(autouse=True)
async def clean():
    """Each test starts with an empty feed, apart from the lessons."""
    async with transaction() as db:
        await db.run("update opportunities set status = 'archived' where status in ('verified_active', 'unverified_lead', 'upcoming')")
        await db.run("update organisations set status = 'suspended' where status = 'active'")
        await db.run("delete from headlines")
        await db.run("delete from feed_offers")


async def story(org: str, by: str, title: str = "We opened a second shop", days: float = 0, **kw) -> str:
    async with transaction() as db:
        r = await db.insert("stories", organisation_id=org, slug=f"s-{uuid.uuid4().hex[:10]}", title=title, summary="A short summary of the news.", body="The whole story.", created_by=by, published_at=datetime.now(UTC) - timedelta(days=days), **{"kind": "update", "topic": "business", "status": "live", "reviewed_by": by, **kw})
    return str(r["id"])


async def keys(who, q: str = "", kinds: str = "") -> list[str]:
    return [i["key"] for i in (await who.get(f"/feed?{q}"))["items"] if i["kind"] != "lesson" or "lesson" in kinds]


def rows(n: int, every: float = 1, org=None, start: float = 0):
    return [{"id": uuid.uuid4(), "at": NOW - timedelta(hours=start + i * every), "org": org} for i in range(n)]


# ---------- The mix ----------
def test_a_flood_of_tenders_leaves_room_for_everything_else():
    groups = {"tenders": rows(60, 0.01), "funding": rows(3, 20), "work": rows(2, 30), "lessons": [{"id": uuid.uuid4(), "at": None, "org": None} for _ in range(9)]}
    out, used = feed.weave(groups, 20, NOW)
    kinds = Counter(next(n for n, g in groups.items() if any(r["id"] == c["id"] for r in g)) for c in out)
    assert len(out) == 20 and kinds["funding"] == 3 and kinds["work"] == 2 and kinds["lessons"] >= 2 and kinds["tenders"] >= 8
    assert used == dict(kinds) and out[0]["id"] == groups["tenders"][0]["id"]


def test_one_merchant_has_two_cards_a_page_and_the_rest_is_counted():
    a, b = uuid.uuid4(), uuid.uuid4()
    groups = {"stories": rows(8, org=a) + rows(1, org=b, start=9)}
    out, used = feed.weave(groups, 20, NOW)
    assert [c["org"] for c in out] == [a, a, b] and out[1]["more"] == 6 and used["stories"] == 9
    assert len(feed.weave(groups, 20, NOW, fold=False)[0]) == 9  # in "following" nothing is folded


@pytest.mark.parametrize("bad", ["x", "e30", "bnVsbA", "eyJkIjoiMjAyNy0wMS0wMSIsImciOnsiZHJvcCI6WyJ4IiwieSJdfX0", "W1tbW1tb"])
async def test_a_cursor_that_was_changed_is_refused(anon, bad):
    assert (await anon.call("GET", f"/feed?cursor={bad}")).status_code == 422


# ---------- What is in it ----------
async def test_everyone_sees_what_is_new_page_by_page_without_repeats(anon):
    research, review = await staff("researcher"), await staff("reviewer")
    made = [f"opportunity:{await listing(research, review)}" for _ in range(5)]
    p, org = await farmer()
    crop = await p.post(f"/organisations/{org}/farming/produce", harvest(price_from=12, currency="ZAR", price_unit="bunch"))
    assert f"produce:{crop['id']}" not in await keys(anon)  # until the job has seen it
    await feed.notice_offers()
    made += [f"produce:{crop['id']}", f"story:{await story(org, p.id)}"]
    await listing(research)  # nobody checked this one
    seen, cursor, pages = [], "", 0
    while pages < 40:
        r = await anon.get(f"/feed?size=4{cursor}")
        seen += [i["key"] for i in r["items"]]
        pages += 1
        if not r["next"]:
            break
        cursor = f"&cursor={r['next']}"
    assert len(seen) == len(set(seen)) and sorted(k for k in seen if not k.startswith("lesson")) == sorted(made)
    lessons = (await sql("select count(*) as n from articles where kind = 'lesson' and status = 'published' and access = 'public'"))[0]["n"]
    assert sum(k.startswith("lesson") for k in seen) == lessons > 10
    card = next(i for i in (await anon.get("/feed?show=offers"))["items"])
    assert card["title"] == "Spinach" and card["price_from"] == 12 and card["quantity"] == 400 and card["sells"] and card["merchant"]["name"] == "Green Hill Farm" and card["link"] == f"/farmers/{crop['id']}"
    assert (await anon.get("/feed"))["you"] is None and card["why"] == []


async def test_what_is_sold_hidden_or_suspended_leaves_at_once(anon):
    p, org = await farmer()
    crop = await p.post(f"/organisations/{org}/farming/produce", harvest())
    await feed.notice_offers()
    news = await story(org, p.id)
    assert set(await keys(anon)) == {f"produce:{crop['id']}", f"story:{news}"}
    await sql("update farm_produce set sold_out = true where id = %(i)s returning id", i=crop["id"])
    assert await keys(anon) == [f"story:{news}"]
    await sql("update organisations set status = 'suspended' where id = %(o)s returning id", o=org)
    assert await keys(anon) == []


async def test_changing_an_offer_never_lifts_it_to_the_top_again():
    p, org = await farmer()
    crop = await p.post(f"/organisations/{org}/farming/produce", harvest())
    await feed.notice_offers()
    await sql("update feed_offers set shown_at = now() - interval '9 days' where item_id = %(i)s returning item_id", i=crop["id"])
    await sql("update farm_produce set quantity = 5 where id = %(i)s returning id", i=crop["id"])
    await feed.notice_offers()
    assert (await sql("select shown_at < now() - interval '8 days' as old from feed_offers where item_id = %(i)s", i=crop["id"]))[0]["old"]


async def test_choices_above_the_feed(anon):
    research, review = await staff("researcher"), await staff("reviewer")
    here, there = await listing(research, review), await listing(research, review, country_code="KE")
    money = await listing(research, review, category="funding", type="grant")
    assert set(await keys(anon, "show=tenders")) == {f"opportunity:{here}", f"opportunity:{there}"}
    assert await keys(anon, "show=tenders&country=KE") == [f"opportunity:{there}"] and await keys(anon, "show=funding") == [f"opportunity:{money}"]
    assert all(i["kind"] == "lesson" for i in (await anon.get("/feed?show=learn"))["items"])
    assert (await anon.call("GET", "/feed?show=gossip")).status_code == 422 and (await anon.call("GET", "/feed?view=following")).status_code == 401


# ---------- Made for one person ----------
async def test_for_you_keeps_to_your_country_and_industries_and_whom_you_follow(anon):
    research, review = await staff("researcher"), await staff("reviewer")
    here, there = await listing(research, review), await listing(research, review, country_code="KE")
    seller, org = await farmer("Far Away Farm")
    await sql("update organisations set country_code = 'KE' where id = %(o)s returning id", o=org)
    far = await story(org, seller.id)
    me = await sign_up()
    await me.get("/me")
    await sql("update user_profiles set country_code = 'ZA' where user_id = %(u)s returning user_id", u=me.id)
    assert await keys(me, "view=for_you") == [f"opportunity:{here}"] and len(await keys(me)) == 3
    await me.put(f"/companies/{org}/follow")
    r = await me.get("/feed?view=for_you")
    followed = next(i for i in r["items"] if i["key"] == f"story:{far}")
    assert followed["why"] == ["You follow Far Away Farm"] and followed["merchant"]["following"] and r["you"] == {"country_code": "ZA", "sectors": False, "follows": 1, "personalise": True, "topics": False}
    assert next(i for i in r["items"] if i["key"] == f"opportunity:{here}")["why"] == ["In your country"]
    await sql("insert into user_sectors (user_id, sector_id) select %(u)s, id from sectors where code = 'mining' returning user_id", u=me.id)
    assert await keys(me, "view=for_you") == [f"story:{far}"]  # a tender for chairs is not mining
    assert await keys(me, "view=following") == [f"story:{far}"] and f"opportunity:{there}" in await keys(me)


async def test_saving_and_hiding(anon):
    p, org = await farmer()
    a, b = await story(org, p.id, "First news"), await story(org, p.id, "Second news")
    me, other = await sign_up(), await sign_up()
    mark = lambda i, m, k="story": me.put("/feed/marks", {"kind": k, "item_id": i, "mark": m})  # noqa: E731
    await mark(a, "saved")
    await mark(a, "saved")  # twice changes nothing
    await mark(b, "hidden")
    assert await keys(me) == [f"story:{a}"] and len(await keys(other)) == 2 and (await me.get("/feed"))["items"]
    assert next(i for i in (await me.get("/feed?show=news"))["items"])["saved"] and (await me.get("/feed/saved"))["gone"] == 0 and (await other.get("/feed/saved"))["items"] == []
    await mark(org, "hidden", "merchant")
    assert await keys(me) == [] and [x["name"] for x in (await me.get("/feed/merchants"))["hidden"]] == ["Green Hill Farm"] and (await me.get("/feed/merchants"))["hidden_posts"] == 1
    await me.delete(f"/feed/marks/hidden/merchant/{org}")
    await me.delete("/feed/hidden")
    assert len(await keys(me)) == 2
    await sql("update stories set status = 'hidden' where id = %(i)s returning id", i=a)
    assert (await me.get("/feed/saved")) == {"items": [], "gone": 1}
    assert (await me.call("PUT", "/feed/marks", {"kind": "story", "item_id": a, "mark": "saved"})).status_code == 404  # no longer public
    assert (await me.call("PUT", "/feed/marks", {"kind": "merchant", "item_id": org, "mark": "saved"})).status_code == 422
    assert (await anon.call("PUT", "/feed/marks", {"kind": "story", "item_id": b, "mark": "saved"})).status_code == 401
    assert "news_feed" in await me.post("/me/export")


async def test_a_merchant_learns_how_many_follow_but_not_who():
    p, org = await farmer()
    fan = await sign_up()
    await fan.put(f"/companies/{org}/follow")
    assert await p.get(f"/organisations/{org}/followers") == {"total": 1, "new_this_week": 1}
    assert (await fan.call("GET", f"/organisations/{org}/followers")).status_code in (403, 404)


async def test_followers_hear_once_a_day_and_only_about_new_posts():
    p, org = await farmer("Morning Farm")
    fan, quiet, stranger = await sign_up(), await sign_up(), await sign_up()
    for x in (fan, quiet):
        await x.put(f"/companies/{org}/follow")
    await stranger.get("/me")
    await quiet.put("/feed/marks", {"kind": "merchant", "item_id": org, "mark": "hidden"})
    # The next morning message after now. Before 05:00 that is today.
    morning = (datetime.now(UTC) + timedelta(hours=24 - feed.MORNING)).replace(hour=feed.MORNING, minute=30)
    await story(org, p.id)
    await story(org, p.id, "Old news", days=5)
    early = morning.replace(hour=3)
    assert await feed.tell_followers(early) == 0
    await feed.tell_followers(morning)
    await feed.tell_followers(morning)
    told = await sql("select user_id, title, body, link from notifications where category = 'following' and user_id = any(%(u)s::uuid[])", u=[fan.id, quiet.id, stranger.id])
    assert [(str(t["user_id"]), t["title"], t["body"], t["link"]) for t in told] == [(fan.id, "New from Morning Farm", "1 new post.", "/feed?view=following")]


# ---------- Our team ----------
async def test_a_headline_needs_a_second_person_who_read_it(anon):
    writer, publisher = await staff("content_editor"), await staff("content_editor", "super_admin")
    h = (await writer.post("/desk/feed/headlines", NEWS))["id"]
    assert await keys(anon) == [] and (await writer.call("POST", "/desk/feed/headlines", NEWS)).status_code == 409
    assert (await writer.call("POST", f"/desk/feed/headlines/{h}/status", OK)).status_code == 403
    assert (await publisher.call("POST", f"/desk/feed/headlines/{h}/status", {**OK, "read_it": False})).status_code == 409
    await publisher.post(f"/desk/feed/headlines/{h}/status", OK)
    card = (await anon.get("/feed?show=news"))["items"][0]
    assert card["link"] == NEWS["url"] and card["source"] == "Example Daily" and card["text"] == NEWS["why"] and card["merchant"] is None
    await writer.put(f"/desk/feed/headlines/{h}", {**NEWS, "title": "New rail link opens on Monday"})
    assert await keys(anon) == []  # a change is checked again
    for bad in ({"url": "http://example.org"}, {"url": "javascript:alert(1)"}, {"happened_on": "2020-01-01"}, {"why": ""}, {"country_code": "XX"}):
        assert (await writer.call("POST", "/desk/feed/headlines", {**NEWS, "url": "https://example.org/2", **bad})).status_code == 422, bad
    member = await sign_up()
    assert (await member.call("GET", "/desk/feed/headlines")).status_code == 404


async def test_our_team_takes_a_post_out_and_puts_it_back(anon):
    p, org = await farmer()
    s = await story(org, p.id)
    boss = await staff("super_admin")
    await boss.post("/desk/feed/removed", {"kind": "story", "item_id": s, "note": "Not news, only an advert"})
    assert await keys(anon) == [] and [r["title"] for r in await boss.get("/desk/feed/removed")][0] == "We opened a second shop"
    await boss.delete(f"/desk/feed/removed/story/{s}?note=Checked%20again")
    assert await keys(anon) == [f"story:{s}"]
    assert (await p.call("POST", "/desk/feed/removed", {"kind": "story", "item_id": s, "note": "Not mine to do"})).status_code == 404


async def test_a_sponsor_is_labelled_and_only_on_the_first_page(anon):
    p = await sign_up()
    org = await organisation(p, "Demo Sponsor")
    for _ in range(3):
        await story(org, p.id)
    async with transaction() as db:
        await db.insert("sponsored_placements", organisation_id=org, placement="feed", title="Open an account", body="For small shops.", url="https://example.org", status="approved", starts_on=date.today(), ends_on=date.today() + timedelta(days=3), approved_by=p.id)
        assert (await anon.get("/feed"))["sponsor"] is None  # adverts are off until Profy opens them
        await db.run("update feature_flags set enabled = true where key = 'sponsorship'")
    try:
        first = await anon.get("/feed?size=2")
        assert first["sponsor"]["sponsor"] == "Demo Sponsor" and (await anon.get(f"/feed?size=2&cursor={first['next']}"))["sponsor"] is None
    finally:
        await sql("update feature_flags set enabled = false where key = 'sponsorship' returning key")


async def test_switching_the_feed_off_closes_it(anon):
    await sql("update feature_flags set enabled = false where key = 'feed' returning key")
    try:
        assert (await anon.call("GET", "/feed")).status_code in (403, 404)
    finally:
        await sql("update feature_flags set enabled = true where key = 'feed' returning key")
