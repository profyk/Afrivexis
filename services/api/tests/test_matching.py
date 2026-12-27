"""Needs, matches and the way to a deal, as people use them. The worker itself is tested in services/match."""
from datetime import UTC, date, datetime, timedelta

import pytest

from app import match_notices
from app.jobs import JOBS

from .conftest import member, organisation, sign_up, sql
from .test_business import published
from .test_international import open_seller

NEED = {"title": "Fertiliser for maize", "country_code": "NG", "amount": 20, "unit": "tonne", "budget": 900000, "currency": "ZAR"}
REASONS = '[{"what": "item", "fits": "yes", "text": "Offers NPK.", "label": "said", "side": "both"}, {"what": "price", "fits": "yes", "text": "The starting price fits your budget.", "label": "estimate", "side": "buyer"}]'
MORNING = datetime(2027, 1, 5, 6, tzinfo=UTC)  # a Tuesday


async def pair(level: int = 2, **need):
    """A farmer in Nigeria, a factory in South Africa and the match that the worker would make."""
    farmer, factory = await sign_up("Farmer"), await sign_up("Factory")
    buyer, seller = await organisation(farmer, country_code="NG"), await published(factory)
    await sql("update organisations set verification_level = %(l)s where id = any(%(o)s::uuid[]) returning id", l=level, o=[buyer, seller])
    offer = (await factory.post(f"/organisations/{seller}/offerings", {"name": "NPK fertiliser", "delivers_to": ["NG"], "lawful": True}))["id"]
    n = (await farmer.post(f"/organisations/{buyer}/needs", NEED | need))["id"]
    m = (await sql("""insert into business_matches (need_id, buyer_org, seller_org, offer_kind, offer_id, points, closeness, reasons, rules_version, need_version)
        values (%(n)s, %(b)s, %(s)s, 'product', %(f)s, 80, 'close', %(r)s::jsonb, 1, 1) returning id""", n=n, b=buyer, s=seller, f=offer, r=REASONS))[0]["id"]
    return farmer, buyer, factory, seller, str(m), n


async def test_needs_and_goals():
    owner, stranger = await sign_up(), await sign_up()
    org = await organisation(owner)
    n = (await owner.post(f"/organisations/{org}/needs", NEED))["id"]
    await owner.put(f"/organisations/{org}/goals", {"goals": [{"goal": "export", "countries": ["NG", "KE"]}, {"goal": "find_buyers"}]})
    page = await owner.get(f"/organisations/{org}/needs")
    assert page["needs"][0]["budget"] == 900000 and page["needs"][0]["state"] == "open" and page["how_often"] == "daily"
    assert [g["goal"] for g in page["goals"]] == ["export", "find_buyers"]
    assert (await sql("select version from business_needs where id = %(n)s", n=n))[0]["version"] == 1
    await owner.put(f"/organisations/{org}/needs/{n}", NEED | {"amount": 30})
    await owner.put(f"/organisations/{org}/needs/{n}", NEED | {"country_code": "KE"})
    assert (await sql("select version from business_needs where id = %(n)s", n=n))[0]["version"] == 2
    await owner.post(f"/organisations/{org}/needs/{n}/state", {"state": "met"})
    assert (await owner.get(f"/organisations/{org}/needs"))["needs"][0]["state"] == "met"
    await stranger.get(f"/organisations/{org}/needs", ok=404)
    assert (await stranger.call("PUT", f"/organisations/{org}/needs/{n}", NEED)).status_code == 404
    assert (await stranger.call("DELETE", f"/organisations/{org}/needs/{n}")).status_code == 404


@pytest.mark.parametrize("change,field", [({"unit": None}, "unit"), ({"currency": None}, "currency"), ({"kind": "transport"}, "from_country"), ({"needed_by": "2020-01-01"}, "needed_by"), ({"title": "Gold bars for sale"}, "title"), ({"country_code": "XX"}, "country_code")])
async def test_a_need_must_make_sense(change, field):
    owner = await sign_up()
    r = await owner.call("POST", f"/organisations/{await organisation(owner)}/needs", NEED | change)
    assert r.status_code == 422 and field in r.text


async def test_who_may_change_what():
    owner = await sign_up()
    org = await organisation(owner)
    buyer, reader = await member(owner, org, "procurement"), await member(owner, org, "readonly")
    await buyer.post(f"/organisations/{org}/needs", NEED, ok=201)
    assert (await buyer.call("PUT", f"/organisations/{org}/goals", {"goals": []})).status_code == 403
    assert (await reader.call("POST", f"/organisations/{org}/needs", NEED)).status_code == 403
    await reader.get(f"/organisations/{org}/needs")


async def test_the_public_page_shows_only_public_needs_and_never_the_budget(anon):
    owner = await sign_up()
    org = await published(owner)
    slug = (await owner.get(f"/organisations/{org}/company"))["slug"]
    await owner.post(f"/organisations/{org}/needs", NEED | {"visibility": "public"})
    await owner.post(f"/organisations/{org}/needs", NEED | {"title": "Only for matches"})
    [n] = (await anon.get(f"/companies/{slug}"))["needs"]
    assert n["title"] == NEED["title"] and "budget" not in n


async def test_each_side_sees_the_match_and_only_what_it_may():
    farmer, buyer, factory, seller, m, _ = await pair()
    [mine] = (await farmer.get(f"/organisations/{buyer}/matches"))["items"]
    [theirs] = (await factory.get(f"/organisations/{seller}/matches?side=seller"))["items"]
    assert [r["what"] for r in mine["reasons"]] == ["item", "price"] and [r["what"] for r in theirs["reasons"]] == ["item"]
    assert "900000" not in str(theirs) and "budget" not in str(theirs) and "@example.com" not in str(theirs) + str(mine)
    assert mine["other"]["id"] == seller and theirs["other"]["id"] == buyer and theirs["other"]["slug"] is None
    stranger = await sign_up()
    org = await organisation(stranger)
    assert (await stranger.get(f"/organisations/{org}/matches"))["items"] == []
    for path, body in (("state", {"state": "saved"}), ("connect", {"message": "Hello"})):
        assert (await stranger.call("POST", f"/matches/{m}/{path}", body | {"organisation_id": org})).status_code == 404
        assert (await stranger.call("POST", f"/matches/{m}/{path}", body | {"organisation_id": buyer})).status_code == 404


async def test_dismiss_save_and_feedback_belong_to_one_side():
    farmer, buyer, factory, seller, m, _ = await pair()
    await farmer.post(f"/matches/{m}/state", {"organisation_id": buyer, "state": "dismissed"})
    await farmer.post(f"/matches/{m}/state", {"organisation_id": buyer, "state": "seen"})  # opening it later changes nothing
    assert (await farmer.get(f"/organisations/{buyer}/matches"))["items"] == [] and len((await farmer.get(f"/organisations/{buyer}/matches?view=dismissed"))["items"]) == 1
    assert len((await factory.get(f"/organisations/{seller}/matches?side=seller"))["items"]) == 1
    await farmer.put(f"/matches/{m}/feedback", {"organisation_id": buyer, "helpful": False, "reason": "wrong_product"})
    assert (await sql("select points, reason from match_feedback where match_id = %(m)s", m=m)) == [{"points": 80, "reason": "wrong_product"}]


async def test_the_page_opens_on_the_side_where_something_waits():
    farmer, buyer, factory, seller, m, _ = await pair()
    await sql("update organisations set supplies = true, buys = false where id = %(o)s returning id", o=buyer)  # a farm sells, and it still needs fertiliser
    seen = await farmer.get(f"/organisations/{buyer}/matches?side=auto")
    assert seen["side"] == "buyer" and [x["id"] for x in seen["items"]] == [m]
    assert (await factory.get(f"/organisations/{seller}/matches?side=auto"))["side"] == "seller"
    await farmer.post(f"/matches/{m}/state", {"organisation_id": buyer, "state": "dismissed"})
    assert (await farmer.get(f"/organisations/{buyer}/matches?side=auto"))["side"] == "seller"  # nothing waits, so its own kind decides


async def from_abroad(n, buyer) -> tuple[str, str]:
    """A seller in India whose product fits the same need, as the worker would write it."""
    _, org, pid = await open_seller()
    [m] = await sql("""insert into business_matches (need_id, buyer_org, seller_org, offer_kind, offer_id, points, closeness, reasons, rules_version, need_version, near)
        values (%(n)s, %(b)s, %(s)s, 'product', %(f)s, 95, 'close', %(r)s::jsonb, 1, 1, 'abroad') returning id""", n=n, b=buyer, s=org, f=pid, r=REASONS)
    return str(m["id"]), org


async def test_africa_comes_first_and_sellers_abroad_wait_behind_a_good_match():
    farmer, buyer, *_, m, n = await pair()
    away, _ = await from_abroad(n, buyer)
    at = f"/organisations/{buyer}/matches"
    ids = lambda page: [x["id"] for x in page["items"]]  # noqa: E731
    page = await farmer.get(at)
    assert ids(page) == [m] and page["more_abroad"] == 1 and (await farmer.get(f"/organisations/{buyer}/needs"))["needs"][0]["matches"] == 1
    page = await farmer.get(at + "?abroad=true")
    assert ids(page) == [m, away] and page["items"][1]["near"] == "abroad"  # more points, and still second
    await farmer.post(f"/matches/{away}/state", {"organisation_id": buyer, "state": "saved"})
    assert ids(await farmer.get(at + "?view=saved")) == [away]  # what somebody saved does not disappear
    await farmer.post(f"/matches/{away}/state", {"organisation_id": buyer, "state": "seen"})
    await farmer.post(f"/matches/{m}/state", {"organisation_id": buyer, "state": "dismissed"})
    page = await farmer.get(at)
    assert ids(page) == [away] and page["more_abroad"] == 0  # nobody in Africa is left


async def test_the_message_counts_a_seller_abroad_only_when_nobody_in_africa_fits():
    farmer, buyer, *_, m, n = await pair()
    away, _ = await from_abroad(n, buyer)
    told = lambda: sql("select title from notifications where user_id = %(u)s and category = 'business_matches' order by created_at", u=farmer.id)  # noqa: E731
    await match_notices.tell(MORNING)
    assert [r["title"] for r in await told()] == ["1 business offers what you need"]
    assert (await sql("select buyer_told_at from business_matches where id = %(m)s", m=away))[0]["buyer_told_at"] is None
    await sql("update business_matches set state = 'gone' where id = %(m)s returning id", m=m)
    await match_notices.tell(MORNING + timedelta(days=1))
    assert len(await told()) == 2


async def test_how_far_to_look_is_kept_with_the_need():
    owner = await sign_up()
    org = await organisation(owner)
    n = (await owner.post(f"/organisations/{org}/needs", NEED))["id"]
    look = lambda: owner.get(f"/organisations/{org}/needs")  # noqa: E731
    assert (await look())["needs"][0]["look"] == "abroad"
    await owner.put(f"/organisations/{org}/needs/{n}", NEED | {"look": "country"})
    assert (await look())["needs"][0]["look"] == "country"
    assert (await owner.call("POST", f"/organisations/{org}/needs", NEED | {"look": "moon"})).status_code == 422


async def test_a_match_that_may_no_longer_be_seen_is_gone_at_once():
    farmer, buyer, factory, seller, _, n = await pair()
    await factory.post(f"/organisations/{seller}/company/publish", {"published": False})
    assert (await farmer.get(f"/organisations/{buyer}/matches"))["items"] == []
    await factory.post(f"/organisations/{seller}/company/publish", {"published": True})
    await farmer.put(f"/organisations/{buyer}/needs/{n}", NEED | {"visibility": "private"})
    assert (await factory.get(f"/organisations/{seller}/matches?side=seller"))["items"] == []


async def test_from_a_match_to_a_deal():
    farmer, buyer, factory, seller, m, _ = await pair()
    c = (await farmer.post(f"/matches/{m}/connect", {"organisation_id": buyer, "message": "We need 20 tonnes by March."}, ok=201))["id"]
    [d] = await farmer.get(f"/organisations/{buyer}/deals")
    assert d["stage"] == "contacted" and str(d["match_id"]) == m
    assert (await farmer.call("PUT", f"/organisations/{buyer}/deals/{c}", {"stage": "won"})).status_code == 409
    assert (await factory.get(f"/organisations/{seller}/matches?side=seller"))["items"][0]["connection"] == {"id": c, "status": "pending", "incoming": True, "purpose": "We need 20 tonnes by March."}
    await factory.post(f"/connections/{c}/answer", {"answer": "accepted"})
    await farmer.put(f"/organisations/{buyer}/deals/{c}", {"stage": "negotiating", "note": "They want half first"})
    [other] = await factory.get(f"/organisations/{seller}/deals")
    assert other["stage"] == "contacted" and other["note"] == ""  # each side keeps its own steps
    assert (await farmer.call("POST", f"/matches/{m}/connect", {"organisation_id": buyer, "message": "Again"})).status_code == 409


async def test_writing_first_to_another_country_needs_a_check():
    farmer, buyer, factory, seller, m, _ = await pair(level=1)
    assert (await farmer.call("POST", f"/matches/{m}/connect", {"organisation_id": buyer, "message": "Hello"})).status_code == 403
    await sql("update organisations set verification_level = 2 where id = %(o)s returning id", o=seller)
    assert (await farmer.call("POST", "/connections", {"from_org": buyer, "to_org": seller, "purpose": "Hello"})).status_code == 403  # the same from a company page
    c = (await factory.post(f"/matches/{m}/connect", {"organisation_id": seller, "message": "We can deliver."}, ok=201))["id"]
    await farmer.post(f"/connections/{c}/answer", {"answer": "accepted"})  # answering is always open


async def test_blocking_a_business_ends_everything_between_them():
    farmer, buyer, factory, seller, m, _ = await pair()
    c = (await farmer.post(f"/matches/{m}/connect", {"organisation_id": buyer, "message": "Hello there"}, ok=201))["id"]
    await factory.put(f"/organisations/{seller}/blocks/{buyer}")
    assert (await sql("select status from connections where id = %(c)s", c=c))[0]["status"] == "declined"
    assert (await farmer.get(f"/organisations/{buyer}/matches"))["items"] == []
    assert (await farmer.call("POST", "/connections", {"from_org": buyer, "to_org": seller, "purpose": "Please"})).status_code == 409
    assert [b["id"] for b in await factory.get(f"/organisations/{seller}/blocks")] == [buyer]
    await factory.delete(f"/organisations/{seller}/blocks/{buyer}")
    assert len((await farmer.get(f"/organisations/{buyer}/matches"))["items"]) == 1


async def test_one_message_a_day_for_both_sides():
    farmer, buyer, factory, seller, m, _ = await pair()
    assert await match_notices.tell(MORNING.replace(hour=3)) == 0
    await match_notices.tell(MORNING)
    await match_notices.tell(MORNING)
    for p, title in ((farmer, "1 business offers what you need"), (factory, "1 business needs what you offer")):
        assert [r["title"] for r in await sql("select title from notifications where user_id = %(u)s and category = 'business_matches'", u=p.id)] == [title]
    await sql("update business_matches set buyer_told_at = null where id = %(m)s returning id", m=m)
    await match_notices.tell(MORNING + timedelta(hours=5))
    assert len(await sql("select 1 from notifications where user_id = %(u)s and category = 'business_matches'", u=farmer.id)) == 1
    await match_notices.tell(MORNING + timedelta(days=1))
    assert len(await sql("select 1 from notifications where user_id = %(u)s and category = 'business_matches'", u=farmer.id)) == 2


async def test_weekly_and_off_are_kept():
    farmer, buyer, factory, seller, *_ = await pair()
    await farmer.put(f"/organisations/{buyer}/match-settings", {"how_often": "weekly"})
    await factory.put(f"/organisations/{seller}/match-settings", {"how_often": "off"})
    count = lambda p: sql("select 1 from notifications where user_id = %(u)s and category = 'business_matches'", u=p.id)  # noqa: E731
    await match_notices.tell(MORNING)
    assert not await count(farmer)
    await match_notices.tell(MORNING - timedelta(days=1))  # Monday
    assert len(await count(farmer)) == 1 and not await count(factory)


async def test_an_old_need_asks_once_whether_it_is_still_true():
    owner = await sign_up()
    org = await organisation(owner)
    n = (await owner.post(f"/organisations/{org}/needs", NEED))["id"]
    await sql("update business_needs set expires_on = %(d)s where id = %(n)s returning id", d=(MORNING + timedelta(days=3)).date(), n=n)
    await match_notices.tell(MORNING)
    await match_notices.tell(MORNING + timedelta(days=1))
    assert [r["title"] for r in await sql("select title from notifications where user_id = %(u)s and category = 'business_matches'", u=owner.id)] == ["Do you still need this?"]
    await owner.post(f"/organisations/{org}/needs/{n}/state", {"state": "open"})
    assert (await owner.get(f"/organisations/{org}/needs"))["needs"][0]["expires_on"] >= str(date.today() + timedelta(days=89))


async def test_switched_off_nobody_sees_it():
    owner = await sign_up()
    org = await organisation(owner)
    await sql("update feature_flags set enabled = false where key = 'business_matching' returning key")
    try:
        assert (await owner.call("GET", f"/organisations/{org}/matches")).status_code == 404
        assert (await owner.call("POST", f"/organisations/{org}/needs", NEED)).status_code == 404
        assert await match_notices.tell(MORNING) == 0
    finally:
        await sql("update feature_flags set enabled = true where key = 'business_matching' returning key")
    assert "business_matches" in JOBS
