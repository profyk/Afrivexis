"""The whole worker on a real database: reading, learning, people like you, the list and the daily message."""
import uuid
from datetime import UTC, datetime, timedelta

from psycopg.types.json import Jsonb

from feed_worker import learn, lists, posts, worker
from feed_worker.daily import find_matches

from .conftest import merchant, notice, person, signal, sql


async def ready(uid) -> list[str]:
    """Asks for a list as the backend does, and gives the ids in it. Lessons are left out."""
    await sql("insert into feed_queue (user_id) values (%(u)s) on conflict do nothing", u=uid)
    while await lists.next_list():
        pass
    r = await sql("select picks from feed_ready where user_id = %(u)s", u=uid)
    return [p[1] for p in r[0]["picks"] if p[0] != "lessons"] if r else []


async def tastes(uid) -> dict[str, float]:
    return {r["tag"]: r["score"] for r in await sql("select tag, score from feed_tastes where user_id = %(u)s", u=uid)}


async def test_posts_are_read_once_again_when_they_change_and_forgotten_when_they_close(world):
    a, b = await notice("Borehole for a village"), await notice("Desks for an office")
    assert await posts.read_new() >= 2 and await posts.read_new() == 0
    row = lambda: sql("select tags, region_id from feed_index where item_id = %(i)s", i=a)  # noqa: E731
    assert "s:boreholes" in (await row())[0]["tags"]
    await sql("update opportunities set title = 'Software for a school', location = 'Tzaneen' where id = %(i)s", i=a)
    await posts.read_new()
    r = (await row())[0]
    assert "s:software" in r["tags"] and "s:boreholes" not in r["tags"] and r["region_id"]
    await sql("update opportunities set status = 'archived' where id = %(i)s", i=b)
    assert await posts.drop_closed() == 1
    assert await sql("select 1 from feed_index where item_id = %(i)s", i=b) == []


async def test_a_topic_our_team_changes_is_looked_for_in_every_post(world):
    a = await notice("Hives and honey jars")
    await posts.read_new()
    await sql("insert into feed_topics (code, name, area, words, updated_at) values ('test_bees', 'Bees', 'care', '{honey}', clock_timestamp())")
    try:
        await posts.read_new()
        assert "t:test_bees" in (await sql("select tags from feed_index where item_id = %(i)s", i=a))[0]["tags"]
    finally:
        await sql("delete from feed_topics where code = 'test_bees'")


async def test_two_people_get_two_different_feeds(world):
    farm = await notice("Maize seed for farmers", sectors=("farming",), hours=30)
    mine = await notice("Drilling at a mine", sectors=("mining",), hours=20)
    grant = await notice("Seed grant", category="funding", kind="grant", hours=90)
    kenya = await notice("Maize for a mill", sectors=("farming",), country="KE")
    await posts.read_new()
    farmer, miner, starter, kenyan = await person(sectors=("farming",)), await person(sectors=("mining",)), await person(topics=("funding",)), await person("KE", sectors=("farming",))
    assert [(await ready(p))[0] for p in (farmer, miner, starter, kenyan)] == [str(farm), str(mine), str(grant), str(kenya)]
    assert len(await ready(farmer)) == 4  # nothing is kept from anyone


async def test_the_feed_learns_and_the_same_action_counts_once(world):
    old = [await notice(f"Solar panels number {n}", hours=50 + n) for n in range(4)]
    new, other = await notice("Solar roof for a hall", hours=60), await notice("Catering for a meeting", hours=40)
    await posts.read_new()
    me = await person()
    before = await ready(me)
    assert before.index(str(other)) < before.index(str(new))
    for x in old:
        await signal(me, x, "opened")
        await signal(me, x, "opened")
        await signal(me, x, "saved")
    await learn.learn()
    t = await tastes(me)
    assert t["s:renewables"] == t["t:green"] == 16 and 4.7 < t["k:tenders"] < 4.9 and "t:tenders" not in t and await sql("select 1 from feed_signals") == []
    assert (await sql("select stale from feed_ready where user_id = %(u)s", u=me))[0]["stale"]
    after = await ready(me)
    assert after.index(str(new)) < after.index(str(other))
    why = [p[2] for p in (await sql("select picks from feed_ready where user_id = %(u)s", u=me))[0]["picks"] if p[1] == str(new)][0]
    assert why[0][0] == "learned"
    await signal(me, old[0], "unsaved")
    await learn.learn()
    assert 12.9 < (await tastes(me))["t:green"] < 13.1  # undoing takes the points back


async def test_hiding_pushes_down_and_old_interest_fades(world):
    a, b = await notice("Gravel road repairs"), await notice("Gravel road works", hours=2)
    await posts.read_new()
    me = await person()
    await signal(me, a, "hidden")
    await learn.learn()
    assert (await tastes(me))["s:civil_works"] == -4
    await sql("update feed_tastes set score = 8, at = now() - interval '30 days' where user_id = %(u)s and tag = 's:civil_works'", u=me)
    await signal(me, b, "opened")
    await learn.learn()
    assert 4.9 < (await tastes(me))["s:civil_works"] < 5.1


async def test_nothing_is_learned_about_health_or_from_who_switched_it_off(world):
    clinic, desk = await notice("Beds for a clinic"), await notice("Desks for an office")
    healthy = await merchant("health")
    await posts.read_new()
    me, off = await person(), await person()
    await sql("update user_profiles set personalise = false where user_id = %(u)s", u=off)
    await signal(me, clinic, "saved")
    await signal(me, healthy, "followed", "merchant")
    await signal(off, desk, "saved")
    await learn.learn()
    assert await tastes(me) == {} and await tastes(off) == {} and await sql("select 1 from feed_shown where user_id = %(u)s", u=off) == [] and await ready(off) == []


async def test_following_a_merchant_brings_its_posts(world):
    org = await merchant("farming")
    theirs = await notice("A small order", org=org, hours=150)
    for n in range(8):
        await notice(f"Notice number {n}", hours=n)
    await posts.read_new()
    me = await person()
    await sql("insert into follows (user_id, organisation_id) values (%(u)s, %(o)s)", u=me, o=org)
    await signal(me, org, "followed", "merchant")
    await learn.learn()
    assert (await ready(me))[0] == str(theirs) and (await tastes(me))[f"o:{org}"] == 4


async def test_farmers_in_one_place_help_each_other_find_a_grant(world):
    org = await merchant("farming", people=(owner := await person(region="LP", sectors=("farming",)),))
    grant, quiet = await notice("Fund for growers", category="funding", kind="grant", hours=100, org=org), await notice("Another fund", category="funding", kind="grant", hours=95)
    await posts.read_new()
    farmers = [await person(region="LP", sectors=("farming",)) for _ in range(4)]
    for p in (*farmers, owner):
        await signal(p, grant, "saved")
    await learn.learn()
    assert await learn.count_crowds() == 0  # four people, and the merchant's own does not count
    await signal(last := await person(region="LP", sectors=("farming",)), grant, "shared")
    await learn.learn()
    assert await learn.count_crowds() == 2  # farmers in Limpopo, and farmers in South Africa
    new = await person(region="LP", sectors=("farming",))
    order = await ready(new)
    assert order.index(str(grant)) < order.index(str(quiet))
    why = [p[2] for p in (await sql("select picks from feed_ready where user_id = %(u)s", u=new))[0]["picks"] if p[1] == str(grant)][0]
    assert ["crowd", "s:farming"] in why
    names = {r["column_name"] for r in await sql("select column_name from information_schema.columns where table_schema = 'app' and table_name = 'feed_crowds'")}
    assert last and names == {"kind", "item_id", "crowd", "people"}  # numbers only


async def test_hidden_removed_and_finished_posts_are_left_out(world):
    a, b, c = await notice("Paper one"), await notice("Paper two"), await notice("Paper three")
    org = await merchant()
    d = await notice("Paper four", org=org)
    lesson = (await sql("select id from articles where kind = 'lesson' and status = 'published' and access = 'public' limit 1"))[0]["id"]
    await posts.read_new()
    me = await person()
    await sql("insert into feed_marks (user_id, kind, item_id, mark) values (%(u)s, 'opportunity', %(a)s, 'hidden'), (%(u)s, 'merchant', %(o)s, 'hidden')", u=me, a=a, o=org)
    await sql("insert into feed_removed (kind, item_id, title, reason, removed_by) values ('opportunity', %(b)s, 'Two', 'A test', %(u)s)", b=b, u=me)
    await sql("insert into learning_progress (user_id, article_id) values (%(u)s, %(l)s)", u=me, l=lesson)
    assert await ready(me) == [str(c)] and d
    assert str(lesson) not in [p[1] for p in (await sql("select picks from feed_ready where user_id = %(u)s", u=me))[0]["picks"]]


async def test_a_region_can_have_its_own_rules(world):
    near, new = await notice("Paper", region="LP", hours=200), await notice("Paper", region="GP", hours=1)
    await posts.read_new()
    here, there = await person(region="LP"), await person(region="GP")
    assert (await ready(here))[0] == str(new)
    await sql("insert into feed_rules (country_code, region_id, weights) select 'ZA', id, '{\"region\": 90}' from country_regions where code = 'LP'")
    try:
        assert (await ready(here))[0] == str(near) and (await ready(there))[0] == str(new)
    finally:
        await sql("delete from feed_rules where country_code is not null")


async def test_a_preview_counts_out_every_point(world):
    a = await notice("Seed grant", category="funding", kind="grant")
    await posts.read_new()
    by = await person()
    t = (await sql("insert into feed_tries (person, weights, asked_by) values (%(p)s, %(w)s, %(u)s) returning id", p=Jsonb({"country_code": "ZA", "topics": ["funding"]}), w=Jsonb({"topic": 80}), u=by))[0]["id"]
    broken = (await sql("insert into feed_tries (person, asked_by) values (%(p)s, %(u)s) returning id", p=Jsonb({"region_id": "not a region"}), u=by))[0]["id"]
    while await lists.next_try():
        pass
    r = (await sql("select result from feed_tries where id = %(i)s", i=t))[0]["result"]
    assert r["picks"][0]["id"] == str(a) and ["topic", "funding", 80] in r["picks"][0]["parts"] and abs(sum(p[2] for p in r["picks"][0]["parts"]) - r["picks"][0]["points"]) < .5
    assert (await sql("select result from feed_tries where id = %(i)s", i=broken))[0]["result"] == {"error": "ValueError"}


async def test_only_a_strong_match_is_worth_a_message(world):
    now = datetime.now(UTC).replace(hour=12)
    before = (now - timedelta(hours=8) - datetime.now(UTC)).total_seconds() / -3600  # yesterday's window ends at five this morning
    fund = await notice("Fund for growers", "Seed and fertiliser for a farmer.", category="funding", kind="grant", sectors=("farming",), hours=before + 1)
    await notice("Clinic fund", category="funding", kind="grant", sectors=("health",), hours=before + 1)
    await notice("Kenyan fund", category="funding", kind="grant", sectors=("farming",), country="KE", hours=before + 1)
    await notice("Older fund", category="funding", kind="grant", sectors=("farming",), hours=before + 40)
    await posts.read_new()
    both, one, near, off, ill = await person(topics=("funding",), sectors=("farming",)), await person(topics=("funding",)), await person(sectors=("mining",)), await person(topics=("funding",), sectors=("farming",)), await person(topics=("funding",), sectors=("health",))
    await sql("update user_profiles set personalise = false where user_id = %(u)s", u=off)
    assert await find_matches(now.replace(hour=4)) == 0
    assert await find_matches(now) == 1 and await find_matches(now) == 0
    rows = await sql("select user_id, posts, item_id from feed_notices")
    assert [(r["user_id"], r["posts"], r["item_id"]) for r in rows] == [(both, 1, fund)] and one and near and ill


async def test_one_list_that_fails_does_not_hold_up_the_others(world, monkeypatch):
    await notice("Paper")
    await posts.read_new()
    bad, good = await person(), await person()
    real = lists.make

    async def make(db, uid):
        if uid == bad:
            raise RuntimeError("broken")
        return await real(db, uid)
    monkeypatch.setattr(lists, "make", make)
    await sql("insert into feed_queue (user_id, asked_at) values (%(a)s, now() - interval '1 minute'), (%(b)s, now())", a=bad, b=good)
    while await lists.next_list():
        pass
    assert [r["user_id"] for r in await sql("select user_id from feed_ready")] == [good] and await sql("select 1 from feed_queue") == []


async def test_a_job_that_fails_is_reported_and_the_next_run_still_works(world, monkeypatch):
    async def fail() -> int:
        raise ValueError(f"no {uuid.UUID(int=1)}")
    monkeypatch.setitem(worker.JOBS, "feed_worker_posts", (60, fail))
    await worker.run_job("feed_worker_posts")
    r = (await sql("select last_ok, last_error from job_runs where name = 'feed_worker_posts'"))[0]
    assert not r["last_ok"] and "ValueError" in r["last_error"]
    monkeypatch.setitem(worker.JOBS, "feed_worker_posts", (60, posts.read_new))
    await worker.run_job("feed_worker_posts")
    assert (await sql("select last_ok from job_runs where name = 'feed_worker_posts'"))[0]["last_ok"]


async def test_old_traces_are_removed(world):
    me = await person()
    await sql("insert into feed_shown (user_id, kind, item_id, times, last_at) values (%(u)s, 'story', gen_random_uuid(), 1, now() - interval '31 days'), (%(u)s, 'story', gen_random_uuid(), 1, now())", u=me)
    await sql("insert into feed_tastes (user_id, tag, score, at) values (%(u)s, 'w:old', 1, now() - interval '90 days')", u=me)
    await sql("insert into feed_tastes (user_id, tag, score) select %(u)s, 'w:x' || n, n from generate_series(1, 320) n", u=me)
    await learn.forget()
    assert len(await sql("select 1 from feed_shown")) == 1 and len(t := await tastes(me)) == 300 and "w:old" not in t and "w:x1" not in t
