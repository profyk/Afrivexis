"""The feed of one person. The worker is a program of its own with its own tests (services/feed), so here its lists are written by hand: what matters is what the backend does with them."""
from datetime import UTC, datetime, timedelta

import pytest
from psycopg.types.json import Jsonb

from app import feed, feed_personal
from app.db import transaction

from .conftest import listing, sign_up, sql, staff
from .test_farming import farmer, harvest
from .test_feed import clean, keys, story  # noqa: F401 - `clean` runs by itself

RULES = {"topic": 35, "follow": 30, "industry": 25, "learned": 25, "country": 20, "crowd": 15, "region": 12, "closing": 12, "fresh": 30, "variety": 12, "explore": 6}


async def give(p, *picks, made: datetime | None = None, stale: bool = False) -> None:
    """What the worker would leave: [group, id, [[reason, name], ...]]."""
    async with transaction() as db:
        await db.run("delete from feed_ready where user_id = %(u)s", u=p.id)
        await db.run("insert into feed_ready (user_id, made_at, stale, picks) values (%(u)s, %(m)s, %(s)s, %(p)s)", u=p.id, m=made or datetime.now(UTC), s=stale, p=Jsonb([[g, str(i), w] for g, i, w in picks]))


async def member_():
    p = await sign_up()
    await p.get("/me")
    return p


async def test_the_view_for_the_worker_shows_exactly_what_the_feed_shows():
    """Both name the public conditions. If one is changed and the other is not, someone sees too little or, worse, too much."""
    research, review = await staff("researcher"), await staff("reviewer")
    await listing(research, review)
    await listing(research)  # not checked yet
    await listing(research, review, category="funding", type="grant")
    p, org = await farmer()
    await p.post(f"/organisations/{org}/farming/produce", harvest())
    await p.post(f"/organisations/{org}/farming/produce", harvest(name="Butternut", unit="bag"))
    await sql("update farm_produce set sold_out = true where name = 'Butternut' returning id")
    await story(org, p.id)
    await feed.notice_offers()
    gone, other = await farmer("Closed Farm")
    await story(other, gone.id)
    await sql("update organisations set status = 'suspended' where id = %(o)s returning id", o=other)
    async with transaction() as db:
        seen = {(r["grp"], r["id"]) for r in await db.all("select grp, id from feed_posts where grp <> 'lessons'")}
        mine = {(n, r["id"]) for n, g in feed.GROUPS.items() for r in await db.all(f"select {g.id} as id from {g.source} where {g.where}")}
        lessons = await db.one("select (select count(*) from feed_posts where grp = 'lessons') as a, (select count(*) from articles where kind = 'lesson' and status = 'published' and access = 'public') as b")
        columns = [r["column_name"] for r in await db.all("select column_name from information_schema.columns where table_schema = 'app' and table_name = 'feed_posts'")]
    assert seen == mine and {g for g, _ in seen} == {"tenders", "funding", "produce", "stories"} and lessons["a"] == lessons["b"] > 10
    assert not {"contact_details", "email", "phone", "created_by"} & set(columns)


async def test_the_worker_can_not_read_names_addresses_or_messages():
    async with transaction() as db:
        for sql_ in ("select email from app.users", "select display_name from app.users", "select phone from app.user_profiles", "select body from app.messages", "select * from app.notifications", "select * from auth.users", "update app.user_profiles set personalise = true", "insert into app.feed_topics (code, name, area) values ('bad', 'Bad', 'find')", "update app.opportunities set title = 'x'"):
            allowed = True
            try:
                async with db.conn.transaction():
                    await db.run("set local role feed_worker")
                    await db.run(sql_)
            except Exception as e:  # noqa: BLE001
                allowed = "permission denied" not in str(e)
            assert not allowed, sql_


async def test_the_ready_list_decides_the_order_and_says_why():
    p, org = await farmer()
    a, b, c = await story(org, p.id, "First news", 3), await story(org, p.id, "Second news", 2), await story(org, p.id, "Third news", 1)
    me = await member_()
    await give(me, ("stories", a, [["topic", "funding"], ["industry", "farming"]]), ("stories", b, [["follow", ""], ["learned", "w:maize"], ["learned", "t:nothing_like_it"]]))
    r = await me.get("/feed?view=for_you")
    assert r["order"] == "personal" and [i["key"] for i in r["items"]][:2] == [f"story:{a}", f"story:{b}"]
    farming = (await sql("select name from sectors where code = 'farming'"))[0]["name"]
    assert r["items"][0]["why"] == ["You chose Grants and funding", f"You chose {farming}"]
    assert r["items"][1]["why"] == ["You follow Green Hill Farm", "You often look at “maize”"]
    assert f"story:{c}" in [i["key"] for i in r["items"]]  # after the list comes everything else, so nothing is ever out of reach
    assert (await me.get("/feed"))["order"] == "newest"


async def test_reading_on_never_repeats_and_ends_with_everything():
    p, org = await farmer()
    ids = [await story(org, p.id, f"News number {n}", n) for n in range(9)]
    me = await member_()
    await give(me, *(("stories", i, []) for i in reversed(ids[:6])))
    seen, cursor = [], ""
    for _ in range(60):
        r = await me.get(f"/feed?view=for_you&size=4{cursor}")
        seen += [i["key"] for i in r["items"]]
        if not r["next"]:
            break
        cursor = f"&cursor={r['next']}"
    stories = [k for k in seen if k.startswith("story")]
    assert len(seen) == len(set(seen)) and stories[:6] == [f"story:{i}" for i in reversed(ids[:6])] and len(stories) >= 8 and any(k.startswith("lesson") for k in seen)


async def test_a_new_list_while_reading_leaves_out_what_was_just_seen():
    p, org = await farmer()
    ids = [await story(org, p.id, f"News number {n}", n) for n in range(6)]
    me = await member_()
    await give(me, *(("stories", i, []) for i in ids))
    first = await me.get("/feed?view=for_you&size=2")
    await give(me, *(("stories", i, []) for i in reversed(ids)))
    second = await me.get(f"/feed?view=for_you&size=2&cursor={first['next']}")
    third = await me.get(f"/feed?view=for_you&size=2&cursor={second['next']}")
    got = [i["key"] for r in (first, second, third) for i in r["items"]]
    assert len(set(got)) == 6 and got[2] == f"story:{ids[5]}"


async def test_what_is_gone_hidden_or_removed_since_is_not_shown():
    p, org = await farmer()
    a, b, c, d = [await story(org, p.id, f"News {n} of the farm") for n in "abcd"]
    me, boss = await member_(), await staff("super_admin")
    await give(me, *(("stories", i, []) for i in (a, b, c, d)))
    await sql("update stories set status = 'hidden' where id = %(i)s returning id", i=a)
    await me.put("/feed/marks", {"kind": "story", "item_id": b, "mark": "hidden"})
    await boss.post("/desk/feed/removed", {"kind": "story", "item_id": c, "note": "Not news, only an advert"})
    await sql("update feed_ready set stale = false where user_id = %(u)s returning user_id", u=me.id)
    assert await keys(me, "view=for_you") == [f"story:{d}"]
    await me.put("/feed/marks", {"kind": "merchant", "item_id": org, "mark": "hidden"})
    assert await keys(me, "view=for_you") == []


async def test_without_the_worker_the_newest_come_first():
    research, review = await staff("researcher"), await staff("reviewer")
    old, new = await listing(research, review), await listing(research, review)
    me = await member_()
    r = await me.get("/feed?view=for_you")
    assert r["order"] == "newest" and [i["key"] for i in r["items"] if i["kind"] != "lesson"] == [f"opportunity:{new}", f"opportunity:{old}"]
    assert len(await sql("select 1 from feed_queue where user_id = %(u)s", u=me.id)) == 1  # it is asked for, so it is there when the worker is back
    await give(me, ("tenders", old, []), made=datetime.now(UTC) - timedelta(hours=1))
    assert (await me.get("/feed?view=for_you"))["items"][0]["key"] == f"opportunity:{old}"  # an hour old is still better than nothing
    await give(me, ("tenders", old, []), made=datetime.now(UTC) - timedelta(hours=9))
    assert (await me.get("/feed?view=for_you"))["order"] == "newest"


async def test_a_worker_that_answers_is_waited_for_and_one_that_hangs_is_not(monkeypatch):
    p, org = await farmer()
    s = await story(org, p.id)
    me = await member_()
    await sql("insert into job_runs values ('feed_worker', now(), true, null, 0) on conflict (name) do update set last_run_at = now() returning name")
    try:
        began = datetime.now(UTC)
        assert (await me.get("/feed?view=for_you"))["order"] == "newest" and datetime.now(UTC) - began < timedelta(seconds=3)
        real = feed_personal.asyncio.sleep

        async def works(seconds: float) -> None:
            await real(seconds)
            await give(me, ("stories", s, [["country", "ZA"]]))
        monkeypatch.setattr(feed_personal.asyncio, "sleep", works)
        r = await me.get("/feed?view=for_you")
        assert r["order"] == "personal" and r["items"][0]["why"] == ["In your country"]
    finally:
        await sql("delete from job_runs where name = 'feed_worker' returning name")


@pytest.mark.parametrize("bad", ["eyJsaXN0IjoieCIsIm4iOjF9", "eyJsaXN0IjoiMjAyNi0xMi0yNFQxMDowMDowMFoiLCJuIjotMX0", "eyJsaXN0IjoiMjAyNi0xMi0yNFQxMDowMDowMCIsIm4iOjF9"])
async def test_a_changed_place_in_the_list_is_refused(bad):
    me = await member_()
    assert (await me.call("GET", f"/feed?view=for_you&cursor={bad}")).status_code == 422


# ---------- What people do ----------
async def test_what_someone_does_is_told_to_the_worker():
    p, org = await farmer()
    s = await story(org, p.id)
    research, review = await staff("researcher"), await staff("reviewer")
    o = await listing(research, review)
    me = await member_()
    await me.post("/feed/signals", {"kind": "story", "item_id": s, "what": "opened"})
    await me.put("/feed/marks", {"kind": "story", "item_id": s, "mark": "saved"})
    await me.delete(f"/feed/marks/saved/story/{s}")
    await me.delete(f"/feed/marks/saved/story/{s}")  # nothing to undo any more
    await me.put(f"/companies/{org}/follow")
    await me.put(f"/companies/{org}/follow")
    await me.delete(f"/companies/{org}/follow")
    await me.put(f"/opportunities/{o}/save", {})
    await me.put("/feed/marks", {"kind": "merchant", "item_id": org, "mark": "hidden"})
    got = [(r["kind"], r["what"]) for r in await sql("select kind, what from feed_signals where user_id = %(u)s order by id", u=me.id)]
    assert got == [("story", "opened"), ("story", "saved"), ("story", "unsaved"), ("merchant", "followed"), ("merchant", "unfollowed"), ("opportunity", "saved"), ("merchant", "hidden")]
    assert (await me.call("POST", "/feed/signals", {"kind": "story", "item_id": s, "what": "saved"})).status_code == 422


async def test_topics_are_chosen_and_changed(anon):
    me = await member_()
    s = await me.get("/feed/settings")
    assert s["personalise"] and s["available"] and len(s["topics"]) > 15 and not any(t["chosen"] for t in s["topics"])
    farming = (await sql("select id from sectors where code = 'farming'"))[0]["id"]
    s = await me.put("/feed/settings", {"topics": ["funding", "youth", "no_such_topic"], "sectors": [str(farming)]})
    assert {t["code"] for t in s["topics"] if t["chosen"]} == {"funding", "youth"} and s["sectors"] == [str(farming)] and (await me.get("/me"))["sectors"] == [str(farming)]
    await give(me)
    s = await me.put("/feed/settings", {"topics": ["events"]})
    assert {t["code"] for t in s["topics"] if t["chosen"]} == {"events"} and s["sectors"] == [str(farming)]
    assert (await sql("select stale from feed_ready where user_id = %(u)s", u=me.id))[0]["stale"]
    assert (await anon.call("GET", "/feed/settings")).status_code == 401


async def test_people_see_erase_and_switch_off_what_was_learned():
    p, org = await farmer()
    s = await story(org, p.id)
    me, other = await member_(), await member_()
    for x in (me, other):
        await sql("insert into feed_tastes (user_id, tag, score) values (%(u)s, 't:funding', 9), (%(u)s, 'w:maize', 2), (%(u)s, %(o)s, -4), (%(u)s, 's:mining', 0.3) returning tag", u=x.id, o=f"o:{org}")
    learned = (await me.get("/feed/settings"))["learned"]
    assert [(x["name"], x["likes"], x["strength"]) for x in learned] == [("Grants and funding", True, 3), ("Green Hill Farm", False, 2), ("“maize”", True, 1)]
    assert len((await me.delete("/feed/learned?tag=w:maize"))["learned"]) == 2
    assert (await me.delete("/feed/learned"))["learned"] == [] and len((await other.get("/feed/settings"))["learned"]) == 3
    await give(other, ("stories", s, []))
    assert not (await other.put("/feed/settings", {"personalise": False}))["personalise"]
    for t in ("feed_tastes", "feed_signals", "feed_shown", "feed_ready", "feed_queue"):
        assert await sql(f"select 1 from {t} where user_id = %(u)s", u=other.id) == [], t
    await other.post("/feed/signals", {"kind": "story", "item_id": s, "what": "opened"})
    r = await other.get("/feed?view=for_you")
    assert r["order"] == "newest" and r["items"] and await sql("select 1 from feed_signals where user_id = %(u)s union all select 1 from feed_shown where user_id = %(u)s", u=other.id) == []
    assert "feed_learned" in await me.post("/me/export")


async def test_what_was_on_the_page_is_counted_once_an_hour():
    p, org = await farmer()
    s = await story(org, p.id)
    me = await member_()
    await give(me, ("stories", s, []))
    for _ in range(3):
        await me.get("/feed?view=for_you")
    row = lambda: sql("select times from feed_shown where user_id = %(u)s and item_id = %(i)s", u=me.id, i=s)  # noqa: E731
    assert (await row())[0]["times"] == 1
    await sql("update feed_shown set last_at = now() - interval '2 hours' where user_id = %(u)s returning user_id", u=me.id)
    await me.get("/feed?view=for_you")
    assert (await row())[0]["times"] == 2


async def test_one_message_a_day_and_never_about_a_post_that_is_gone():
    p, org = await farmer()
    a, b = await story(org, p.id, "A fund for growers"), await story(org, p.id, "Gone by the morning")
    me, late, off = await member_(), await member_(), await member_()
    today = datetime.now(UTC).date()
    for x, i in ((me, a), (late, b), (off, a)):
        await sql("insert into feed_notices (user_id, day, posts, kind, item_id) values (%(u)s, %(d)s, 3, 'story', %(i)s) returning user_id", u=x.id, d=today, i=i)
    await sql("update stories set status = 'hidden' where id = %(i)s returning id", i=b)
    await sql("update user_profiles set personalise = false where user_id = %(u)s returning user_id", u=off.id)
    await feed_personal.tell_matches()
    await feed_personal.tell_matches()
    told = await sql("select user_id, title, body, link from notifications where category = 'for_you'")
    assert [(str(t["user_id"]), t["title"], t["body"], t["link"]) for t in told] == [(me.id, "3 new posts fit you well", "A fund for growers", "/feed?view=for_you")]
    assert await sql("select 1 from email_outbox where category = 'for_you'") == []  # by email only for who ticks it
    prefs = {c["category"]: c for c in (await me.get("/me/preferences"))["categories"]}
    assert prefs["for_you"]["email"] is False and prefs["for_you"]["push"] is True and prefs["following"]["email"] is True


# ---------- Our team ----------
async def test_our_team_sets_the_rules_and_every_change_is_written_down():
    boss, writer = await staff("super_admin"), await staff("content_editor")
    region = (await sql("select id from country_regions where code = 'LP'"))[0]["id"]
    assert (await writer.call("GET", "/desk/feed/rules")).status_code == 403
    new = {"weights": {**RULES, "topic": 50}, "note": "Chosen topics must count more"}
    assert (await boss.call("PUT", "/desk/feed/rules", {**new, "weights": {"topic": 50}})).status_code == 422
    assert (await boss.call("PUT", "/desk/feed/rules", {**new, "weights": {**RULES, "paid": 5}})).status_code == 422
    assert (await boss.call("PUT", "/desk/feed/rules", {**new, "weights": {**RULES, "topic": 500}})).status_code == 422
    me = await member_()
    await give(me)
    await boss.put("/desk/feed/rules", new)
    assert (await sql("select stale from feed_ready where user_id = %(u)s", u=me.id))[0]["stale"]
    assert (await boss.call("PUT", "/desk/feed/rules", {"country_code": "KE", "region_id": str(region), "weights": {"region": 30}, "note": "Wrong country"})).status_code == 422
    for _ in range(2):
        await boss.put("/desk/feed/rules", {"country_code": "ZA", "region_id": str(region), "weights": {"region": 30}, "note": "Limpopo is large"})
    rows = (await boss.get("/desk/feed/rules"))["rules"]
    assert [(r["country_code"], r["region"]) for r in rows] == [(None, None), ("ZA", "Limpopo")] and rows[0]["weights"]["topic"] == 50
    assert (await boss.call("DELETE", f"/desk/feed/rules/{rows[0]['id']}?note=No%20rules")).status_code == 404  # the general rules stay
    bad = await boss.call("PUT", "/desk/feed/rules", {"country_code": "KE", "weights": {"learned": 60}, "note": "More from use"})
    assert bad.status_code == 422 and "topics count more" in bad.text  # a promise to people, also in one country
    await boss.delete(f"/desk/feed/rules/{rows[1]['id']}?note=Not%20needed")
    await boss.put("/desk/feed/rules", {"weights": RULES, "note": "Back to the start"})
    log = (await sql("select reason, changes from audit_logs where action = 'feed.rules_changed' order by id"))
    assert log[0]["reason"] == "Chosen topics must count more" and log[0]["changes"]["before"]["topic"] == 35


async def test_our_team_adds_a_topic_and_switches_it_off():
    boss, me = await staff("super_admin"), await member_()
    t = {"name": "Beekeeping", "area": "care", "words": ["Honey", "honey", "beehive"], "note": "Asked for by farmers"}
    assert (await boss.call("PUT", "/desk/feed/topics/bees", {**t, "words": []})).status_code == 422
    await boss.put("/desk/feed/topics/bees", t)
    assert next(x for x in (await boss.get("/desk/feed/rules"))["topics"] if x["code"] == "bees")["words"] == ["honey", "beehive"]
    assert any(x["code"] == "bees" and x["chosen"] for x in (await me.put("/feed/settings", {"topics": ["bees"]}))["topics"])
    await boss.put("/desk/feed/topics/bees", {**t, "active": False})
    assert not any(x["code"] == "bees" for x in (await me.get("/feed/settings"))["topics"])
    await sql("delete from feed_topics where code = 'bees' returning code")


async def test_a_preview_says_so_when_the_worker_is_away():
    boss = await staff("super_admin")
    r = await boss.call("POST", "/desk/feed/tries", {"country_code": "ZA", "topics": ["funding"]})
    assert r.status_code == 503 and r.json()["error"]["code"] == "feed_worker_away"
